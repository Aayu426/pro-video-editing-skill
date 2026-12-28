#!/usr/bin/env python3
"""reel.py: turn an edit file into a finished video.

  python reel.py edit.json -o out.mp4                 whole video, picture and sound
  python reel.py edit.json --stills 0.5,2.1,7 -o s/   single frames to look at before rendering
  python reel.py edit.json --from 12 --to 18 -o a.mp4 one stretch
  python reel.py edit.json --plan                     print the shot table and what the sound kit will do

The edit file is described in references/12-edit-file.md. Every default below was read off the reference reels.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk import ads  # noqa: F401  (registers the product-film scenes)
from rk import audio as A
from rk import captions as C
from rk import comps as K
from rk import ease as E
from rk import events  # noqa: F401  (registers the event scenes)
from rk import scenes as S
from rk import text as T
from rk import trans as X
from rk.comp import IMG, Clip, Writer, blend, mul_rows, paste_mask, probe, zoomed

HERE = os.path.dirname(os.path.abspath(__file__))
YUNET = os.path.join(HERE, '..', 'assets', 'models', 'face_detection_yunet_2023mar.onnx')


# ---------- the presenter ----------
def find_faces(src, step=0.5):
    """Face box every half second: [[t, x, y, w, h], ...] in source pixels."""
    i = probe(src); W, H = i['w'], i['h']
    det = cv2.FaceDetectorYN.create(YUNET, '', (W, H), 0.7) if max(W, H) <= 1000 else None
    k = 1.0 if det else 960.0 / max(W, H); w, h = int(W * k / 2) * 2, int(H * k / 2) * 2
    det = det or cv2.FaceDetectorYN.create(YUNET, '', (w, h), 0.7); out = []; n = 0
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', src, '-vf', f'fps={1 / step},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        r = det.detect(np.frombuffer(b, np.uint8).reshape(h, w, 3))[1]
        if r is not None:
            out.append([round(n * step, 2)] + [round(float(v), 1) for v in max(r, key=lambda z: z[2] * z[3])[:4] / k])
        n += 1
    p.wait(); return out


def face_between(track, a, b):
    """Median face while a shot runs, so each cut is framed on where the speaker really is."""
    q = [r[1:] for r in track if a - 0.3 <= r[0] <= b + 0.3] or [r[1:] for r in track]
    return [float(v) for v in np.median(np.array(q), 0)] if q else None


def frame_face(info, face, bw, bh, head, top, z=1.0, cx=0.5):
    """Crop of the source that puts hair-to-chin at `head` px and the hair `top` px under the box's upper edge.
    Falls back to the closest crop that still covers the box."""
    W, H = info['w'], info['h']
    if not face:
        s = max(bw / W, bh / H) * z; cw, ch = bw / s, bh / s
        return [int((W - cw) / 2), int((H - ch) * 0.35), int(cw) // 2 * 2, int(ch) // 2 * 2]
    x, y, w, h = face; hair, chin = y - 0.30 * h, y + 1.02 * h
    s = max(head * z / (chin - hair), bw / W, bh / H); cw, ch = min(W, bw / s), min(H, bh / s)
    X0 = x + w / 2 - cw * cx; Y0 = hair - top / s
    return [int(min(max(0, X0), W - cw)), int(min(max(0, Y0), H - ch)), int(cw) // 2 * 2, int(ch) // 2 * 2]


HARD = np.clip((np.arange(256) - 22) * 1.18, 0, 255).astype(np.uint8)  # a cut-out over graphics needs a solid inside and no grey veil
GRADES = {  # small, safe looks; heavier colour work belongs in 04-colour-consistency
    'none': '', 'warm': 'colorbalance=rm=.04:bm=-.05:rh=.03:bh=-.03,eq=contrast=1.05:saturation=1.06',
    'mono-dim': 'hue=s=0,eq=contrast=1.12:brightness=-0.08', 'dim': 'eq=brightness=-0.10:saturation=.85',
    'punch': 'eq=contrast=1.08:saturation=1.12', 'sunny': 'colorbalance=rm=.03:gm=.01:bm=-.03:rh=.02:bh=-.02,eq=brightness=.03:contrast=1.06:saturation=1.16:gamma=1.04', 'cool': 'colorbalance=bm=.05:rm=-.03,eq=contrast=1.05',
}


# ---------- one shot ----------
class Shot:
    def __init__(self, ed, s, t0, t1, start):
        """start = first time this process will ask for (clips are opened there)."""
        self.ed, self.s, self.t0, self.t1 = ed, s, t0, t1; W, H = ed.W, ed.H; self.lay = s.get('layout', 'split'); L = ed.L
        self.off = max(0.0, start - t0); self.seam = int(round(s.get('seam', L.get('seam', 1048)) / 2)) * 2; self.edge = s.get('edge', L.get('edge', 'hard')); self.parts = {}
        if self.lay == 'split':
            self.parts['top'] = self.source(s.get('top', {'color': '#101014'}), W, self.seam); self.parts['bot'] = self.pres(W, H - self.seam, 430, 60, s.get('z', 1.0)) if ed.P else None
        elif self.lay == 'full':
            self.parts['full'] = self.source(s['src'] if isinstance(s.get('src'), dict) else {'src': s['src']}, W, H) if s.get('src') else self.pres(W, H, L.get('head', 440), s.get('head_top', 500), s.get('z', 1.0), True)
        elif self.lay in ('square', 'strip', 'card'):
            w, h = {'square': (W, 1072), 'strip': (W, int(W * 9 / 16) // 2 * 2), 'card': (966, 1020)}[self.lay]; w, h = s.get('box', [w, h]); self.bw, self.bh = w, h
            q = s.get('src'); self.parts['pic'] = self.source(q if isinstance(q, dict) else {'src': q}, w, h) if q else self.pres(w, h, s.get('head', 420), 130, s.get('z', 1.0))
            self.y = s.get('y', (H - h) // 2 if self.lay != 'card' else 425); self.pip = self.pres(294, 308, 205, 34, 1.0)[1] if s.get('pip') and q else None
        elif self.lay in ('scene', 'color'):
            self.parts['full'] = self.source(s.get('top') or {k: v for k, v in s.items() if k not in ('t', 'layout', 'trans')}, W, H)
        shade = s.get('shade', 0.72 if self.lay == 'full' and not s.get('src') else 0); self.ramp = None
        if shade:  # lower half goes dark so white type reads; reference shots fall to about a quarter at the bottom
            u = np.clip((np.arange(H) - H * 0.50) / (H * 0.50), 0, 1); self.ramp = np.round(255 * (1 - shade * u ** 1.25)).astype(np.uint8)

    def pres(self, w, h, head, top, z, matte=False):
        P = self.ed.P; u = P.get('in', 0); face = P['face'] if P.get('face') else face_between(P['track'], u + self.t0, u + self.t1); crop = frame_face(P['info'], face, w, h, head, top, z, self.s.get('cx', 0.5)); t = u + self.t0 + self.off; room = 1.06 if self.s.get('drift') else 1.0
        c = Clip(P['src'], w, h, t, self.ed.fps, crop=crop, vf=GRADES.get(P.get('grade', 'none'), P.get('grade', '')), room=room, loop=False)
        m = Clip(P['matte'], w, h, t, self.ed.fps, crop=self.ed.on_matte(crop), gray=True, room=room, loop=False) if matte and P.get('matte') and self.ed.needs_matte(self.t0, self.t1) else None
        return ('clip', c, {'matte': m, 'w': w, 'h': h, 'drift': self.s.get('drift', 0)})

    def source(self, q, w, h):
        if isinstance(q, str):
            q = {'src': q}
        if 'need' in q and not q.get('src') and not q.get('scene') and not q.get('color'):
            return ('scene', S.REG['need'](w, h, q), {})
        if 'scene' in q:
            q = {**({'accent': self.ed.L['accent']} if 'accent' in self.ed.L else {}), **q}
            for k in ('src', 'photo', 'logo'):
                if q.get(k): q[k] = self.ed.path(q[k])
            for k in ('srcs', 'cutouts'):
                if q.get(k): q[k] = [self.ed.path(v) for v in q[k]]
            if q['scene'] not in S.REG: raise SystemExit(f"unknown scene '{q['scene']}'; there are: {', '.join(sorted(S.REG))}")
            return ('scene', S.REG[q['scene']](w, h, q), {})
        if 'color' in q:
            f = np.zeros((h, w, 3), np.uint8); f[:] = S.bgr(q['color']); return ('flat', f, {})
        z = q.get('zoom'); room = max(1.0, *(z or [1.0]))
        c = Clip(self.ed.path(q['src']), w, h, q.get('in', 0) + self.off * q.get('speed', 1.0), self.ed.fps, q.get('focus', (0.5, 0.5)), q.get('crop'), min(1.6, room), q.get('speed', 1.0), GRADES.get(q.get('grade', 'none'), q.get('grade', '')))
        return ('clip', c, {'zoom': z, 'fx': q.get('fx', 0.5), 'fy': q.get('fy', 0.5), 'w': w, 'h': h, 'pull': q.get('pull')})

    def pic(self, key, t):
        """Picture of one part at t seconds into the shot."""
        kind, o, k = self.parts[key]
        if kind == 'flat':
            return o.copy()
        if kind == 'scene':
            return o.frame(t)
        f = o.frame(int(round((t - self.off) * self.ed.fps)))
        w, h = k['w'], k['h']
        z = 1.0
        if k.get('zoom'):
            a, b = k['zoom']; z = a + (b - a) * E.lin(t / max(0.1, self.t1 - self.t0))
        if k.get('drift'):
            z = 1 + k['drift'] * t
        if k.get('pull') and t < k['pull'].get('dur', 0.55):
            p = k['pull']; z *= p.get('z', 3.0) ** (1 - E.push(t / p.get('dur', 0.55)))
        return zoomed(f, z, w, h, k.get('fx', 0.5), k.get('fy', 0.38)) if z != 1 or f.shape[:2] != (h, w) else f.copy()

    def base(self, t, behind=()):
        ed = self.ed; W, H = ed.W, ed.H
        if self.lay == 'split':
            f = np.zeros((H, W, 3), np.uint8); top = self.pic('top', t); f[:self.seam] = top
            if self.parts['bot']:
                f[self.seam:] = self.pic('bot', t)
            if self.edge == 'fade':  # measured: picture falls to black over 145 px, presenter rises out of black over 200
                mul_rows(f, np.linspace(255, 0, 145).astype(np.uint8), self.seam - 145); mul_rows(f, np.linspace(0, 255, 200).astype(np.uint8), self.seam)
        elif self.lay in ('full', 'scene', 'color'):
            f = self.pic('full', t)
            if behind:
                k = self.parts['full'][2]; m = k.get('matte')
                src = f.copy() if m else None
                for o, a, b in behind:
                    o.draw(f, a, b)
                if m:
                    mm = m.frame(int(round((t - self.off) * ed.fps))); z = 1 + (k.get('drift') or 0) * t
                    mm = zoomed(mm, z, W, H, 0.5, 0.38) if z != 1 or mm.shape[:2] != (H, W) else mm; mm = cv2.LUT(mm, HARD)
                    paste_mask(f, src, mm)
            if self.ramp is not None:
                mul_rows(f, self.ramp)
        else:
            f = np.zeros((H, W, 3), np.uint8); p = self.pic('pic', t); y = int(self.y)
            if self.lay == 'card':
                if not hasattr(self, 'cm'):
                    s, c = T.surface(self.bw, self.bh); T.rrect(c, 0, 0, self.bw, self.bh, self.s.get('r', 44)); c.set_source_rgba(1, 1, 1, 1); c.fill(); self.cm = cv2.merge([T.to_sprite(s)[:, :, 3]] * 3)
                p = cv2.multiply(p, self.cm, scale=1 / 255.0)
            x = (W - self.bw) // 2
            if self.pip is not None:  # measured: 294 x 308 px, square corners, flush with the lower right corner of the picture
                q = self.pip.frame(int(round((t - self.off) * ed.fps))); p[self.bh - q.shape[0]:, self.bw - q.shape[1]:] = q
            f[y:y + self.bh, x:x + self.bw] = p
        return f

    def close(self):
        for p in self.parts.values():
            if p and p[0] == 'clip':
                p[1].close(); m = p[2].get('matte'); m and m.close()
        if getattr(self, 'pip', None) is not None: self.pip.close()


# ---------- the whole edit ----------
class Edit:
    def __init__(self, path):
        self.dir = os.path.dirname(os.path.abspath(path)); d = self.d = json.load(open(path)); self.W, self.H = d.get('size', [1080, 1920]); self.fps = d.get('fps', 30); self.L = d.get('look', {}); self.P = None
        if d.get('presenter'):
            p = dict(d['presenter']); p['src'] = self.path(p['src']); p['info'] = probe(p['src'])
            if p.get('matte'):
                p['matte'] = self.path(p['matte'])
            if not p.get('face'):
                cache = p['src'] + '.faces.json'
                if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(p['src']):
                    p['track'] = json.load(open(cache))
                else:
                    p['track'] = find_faces(p['src']); json.dump(p['track'], open(cache, 'w'))
            self.P = p
        self.shots = sorted(d['shots'], key=lambda s: s['t']); self.dur = d.get('dur') or (self.P['info']['dur'] - self.P.get('in', 0) if self.P else self.shots[-1]['t'] + 3); self.n = int(round(self.dur * self.fps))
        self.ov = [dict(o) for o in d.get('overlays', [])]
        for o in self.ov:
            o.setdefault('end', self.shot_end(o['t']))
            for k in ('src', 'photo'):
                if o.get(k): o[k] = self.path(o[k])
            if o.get('fan'): o['fan'] = [self.path(p) for p in o['fan']]
            if o['type'] not in K.REG:
                raise SystemExit(f"unknown overlay '{o['type']}'; there are: {', '.join(sorted(K.REG))}")
        for o in self.ov:
            if o['type'] == 'chapter' and 'at' not in o:
                ch = self.chin(self.shot_at(o['t'] + 0.05)) or 0; o['at'] = [self.W / 2, max(1318, min(1580, ch + 312))]
            if o['type'] == 'follow' and 'at' not in o:
                ch = self.chin(self.shot_at(o['t'] + 0.05)) or 0; o['at'] = [533, max(1308, min(1520, ch + 330))]
        self.caps = self.captions()

    def path(self, p):
        return p if os.path.isabs(p) else os.path.join(self.dir, p)

    def shot_at(self, t):
        i = 0
        for k, s in enumerate(self.shots):
            if s['t'] <= t + 1e-6: i = k
        return i

    def shot_end(self, t):
        i = self.shot_at(t); return self.shots[i + 1]['t'] if i + 1 < len(self.shots) else self.dur

    def on_matte(self, crop):
        """The matte is usually smaller than the clip: same crop, its own pixels."""
        P = self.P; P.setdefault('minfo', probe(P['matte'])); k = P['minfo']['w'] / P['info']['w']; x, y, w, h = crop; W, H = P['minfo']['w'], P['minfo']['h']; w, h = min(W, max(2, round(w * k / 2) * 2)), min(H, max(2, round(h * k / 2) * 2)); return [min(round(x * k), W - w), min(round(y * k), H - h), w, h]

    def holes(self):
        """Times of shots whose picture has not been supplied yet."""
        return [s['t'] for s in self.shots if isinstance(s.get('top'), dict) and 'need' in s['top'] and not any(s['top'].get(k) for k in ('src', 'scene', 'color'))]

    def chin(self, i):
        """y of the speaker's chin in the output frame for shot i, or None. Type is kept below it."""
        s = self.shots[i]
        if s.get('layout', 'split') != 'full' or s.get('src') or not self.P: return None
        if not hasattr(self, '_ch'): self._ch = {}
        if i not in self._ch:
            u = self.P.get('in', 0); b = self.shots[i + 1]['t'] if i + 1 < len(self.shots) else self.dur; face = self.P.get('face') or face_between(self.P['track'], u + s['t'], u + b)
            if face:
                x, y, w, h = frame_face(self.P['info'], face, self.W, self.H, self.L.get('head', 440), s.get('head_top', 500), s.get('z', 1.0), s.get('cx', 0.5)); self._ch[i] = (face[1] + 1.02 * face[3] - y) * self.H / h
            else: self._ch[i] = None
        return self._ch[i]

    def cap_y(self, c, t):
        """Centre line of a caption. Seam captions sit on the seam, two-line captions just above it (split) or below the chin (full)."""
        i = self.shot_at(t); s = self.shots[i]; seam = s.get('seam', self.L.get('seam', 1048))
        if 'y' in c: return c['y']
        if c['mode'] == 'seam': return seam if s.get('layout', 'split') == 'split' else max(seam, min(1430, (self.chin(i) or 0) + 70))
        if c['mode'] == 'two':
            if 'two_y' in self.L: return self.L['two_y']
            return seam - 84 if s.get('layout', 'split') != 'full' else max(seam + 22, min(1430, (self.chin(i) or 0) + 100))
        return seam

    def needs_matte(self, a, b):
        return any(o.get('behind', K.REG[o['type']].behind or o['type'] == 'title3') and o['t'] < b and o['end'] > a for o in self.ov)

    # captions: 'auto' chunks the spoken words by layout, a list is drawn as written
    def captions(self):
        c = self.d.get('captions'); out = []
        if not c:
            return out
        if isinstance(c, list):
            return [dict(x) for x in c]
        words = json.load(open(self.path(c['words']))); words = words.get('words', words) if isinstance(words, dict) else words; hook = c.get('hook_end', 0.0); mode = c.get('mode', 'auto'); off = [tuple(x) for x in c.get('off', [])] + [(o['t'] - 0.45, o['end']) for o in self.ov if o['type'] == 'chapter']; run = []; spans = []
        for w in words:
            k = self.shot_at(w['t0'] + 0.02); s = self.shots[k]; lay = s.get('layout', 'split'); m = s.get('caption') or ('two' if (lay == 'full' or w['t0'] < hook) else 'none' if lay in ('square', 'strip', 'card', 'scene', 'color') else 'seam') if mode == 'auto' else mode
            if any(a <= w['t0'] < b for a, b in off): m = 'none'
            brk = (m, k if m == 'two' and lay == 'full' else -1)
            if spans and spans[-1][0] == brk: spans[-1][1].append(w)
            else: spans.append((brk, [w]))
        for (m, _), ws in spans:
            if m == 'none': continue
            if m == 'two':
                for q in C.chunk(ws, 34, 8, 2.6):
                    lead, punch = C.split_two(ws[q['i']:q['j']]); out.append({'mode': 'two', 't': q['t0'], 'end': q['t1'], 'lead': ' '.join(w['w'] for w in lead), 'punch': ' '.join(w['w'] for w in punch), 'at2': punch[0]['t0']})
            else:
                out += [{'mode': 'seam', 't': q['t0'], 'end': q['t1'], 'text': q['text']} for q in C.chunk(ws)]
        for a, b in zip(out, out[1:]):
            a['end'] = min(a['end'], b['t'])
        return out

    def hook_shade(self, f, seam):
        """Under a two-line caption the foot of the top panel sinks to black over 250 px, so white type reads on any clip."""
        if not hasattr(self, '_hs'): u = np.linspace(0, 1, 250); self._hs = np.round(255 * (1 - 0.96 * u ** 1.3)).astype(np.uint8)
        mul_rows(f[:seam], self._hs, seam - 250)

    def draw_caption(self, f, c, t, cache):
        s = self.shots[self.shot_at(t)]; seam = s.get('seam', self.L.get('seam', 1048)); st = self.d.get('captions') if isinstance(self.d.get('captions'), dict) else {}
        key = id(c)
        if c['mode'] == 'seam':
            if key not in cache: cache[key] = C.boxed(c['text'], c.get('style', st.get('style', self.L.get('caption', 'seam-charcoal'))))
            blend(f, cache[key], self.W / 2, self.cap_y(c, t))
        elif c['mode'] == 'two':
            if key not in cache: cache[key] = C.two_tier(c.get('lead', ''), c['punch'])
            y = self.cap_y(c, t)
            for name, sp, ink, base, dy in cache[key]:
                if name == 'lead' or t >= c.get('at2', c['t']) - 0.01:
                    blend(f, sp, self.W / 2, round(y + dy), anchor=((ink[0] + ink[2]) / 2 / sp.shape[1], base / sp.shape[0]))
        elif c['mode'] == 'power':  # podcast clips: {"mode":"power","before":"From this","word":"incredible","after":"technology","color":"guest"}
            if key not in cache: cache[key] = C.power(c.get('before', ''), c['word'], c.get('after', ''), c.get('color', 'guest'))
            i = self.shot_at(c['t'] + 0.02); H = cache[key][0][1].shape[0]; y = c.get('y') or max(1290, min(1570, (self.chin(i) or 0) + 100 + H)); at = c.get('at2', c['t'])  # the word starts below the chin
            for name, sp, dx, dy in cache[key]:
                u = 1.0 if name == 'before' else E.lin((t - at) / 0.4) if name == 'word' else E.lin((t - c.get('at3', at + 0.4)) / 0.2)
                blend(f, sp, round(self.W / 2 + dx), round(y + dy), 1, 0, u, anchor=(0, 0))
        elif c['mode'] == 'key':  # Nishant's keyword: cut on, 65-69 % of the width, near the foot of the picture
            if key not in cache:
                kf = c.get('font', st.get('key_font', self.L.get('key_font', 'caps'))); role, tr, w, hi, col, wg = {'caps': ('uibold', -0.035, 720, 117, '#FFFFFF', 700), 'light': ('ui', -0.065, 560, 92, '#E6E6E6', 400), 'slab': ('heavy', -0.03, 520, 130, '#FFFFFF', 800)}[kf]; txt = c['text'].upper() if kf == 'caps' else c['text'].lower()
                cache[key] = T.line(txt, role, T.fit_size(txt, role, c.get('w', w), 60, hi, tr, wg), c.get('color', col), tr, wg, shade=(12, 0.28, 3))
                if kf == 'slab': sp, ink, base = cache[key]; k = 0.19; cache[key] = cv2.warpAffine(sp, np.float32([[1, -k, k * base], [0, 1, 0]]), (sp.shape[1] + int(k * base) + 2, sp.shape[0]), flags=cv2.INTER_LINEAR), (ink[0], ink[1], ink[2] + k * (base - ink[1]), ink[3]), base  # leaning, as on the clipping reel
            sp, ink, base = cache[key]; blend(f, sp, self.W / 2, c.get('y', 1302), anchor=((ink[0] + ink[2]) / 2 / sp.shape[1], base / sp.shape[0]))
        return f

    # ---------- frames ----------
    def frames(self, a, b):
        """Yield frames a..b-1."""
        t = a / self.fps; k = self.shot_at(t); live = {}; objs = {}; cache = {}
        def get(i, start):
            if i not in live: live[i] = Shot(self, self.shots[i], self.shots[i]['t'], self.shots[i + 1]['t'] if i + 1 < len(self.shots) else self.dur, start)
            return live[i]
        for n in range(a, b):
            t = n / self.fps; i = self.shot_at(t); sh = get(i, t); lt = t - sh.t0; tr = self.shots[i].get('trans', 'cut')
            for j in [j for j in live if j < i - 1 or (j == i - 1 and lt > 0.6)]: live.pop(j).close()
            act = []
            for q, o in enumerate(self.ov):
                if o['t'] <= t + 1e-6 < o['end']:
                    if q not in objs: objs[q] = K.REG[o['type']](o, self)
                    act.append((objs[q], t - o['t'], o['end'] - t))
            beh = [x for x in act if x[0].behind and sh.lay == 'full']; fro = [x for x in act if x not in beh]
            f = sh.base(lt, beh)
            if sh.lay == 'split' and any(c['mode'] == 'two' and c['t'] - 0.4 <= t < c['end'] + 0.4 for c in self.caps): self.hook_shade(f, sh.seam)
            if tr == 'push' and lt < E.PUSH_T and i and sh.lay == 'split':  # only the top panel travels
                pr = get(i - 1, t); p = E.push(lt / E.PUSH_T); y = int(round(sh.seam * p)); old = pr.pic('top', t - pr.t0) if pr.lay == 'split' else pr.base(t - pr.t0)[:sh.seam]; new = f[:sh.seam].copy(); v = int(abs(E.push(min(1, (lt + 1 / 60) / E.PUSH_T)) - E.push(max(0, (lt - 1 / 60) / E.PUSH_T))) * sh.seam * 0.45)
                f[:sh.seam - y] = old[y:sh.seam]; f[sh.seam - y:sh.seam] = new[:y]
                if v > 1: f[:sh.seam] = cv2.blur(f[:sh.seam], (1, min(121, v * 2 + 1)))
            if tr == 'leak' and lt < 0.2: f = X.mirror_in(f, lt)
            if tr == 'flash' and lt < 0.12: f = cv2.addWeighted(f, 1, np.full_like(f, 255), 0.85 * (1 - lt / 0.12), 0)
            for o, u, l in fro: o.draw(f, u, l)
            for j in (i, i + 1):  # a leak begins before the cut it covers
                if j < len(self.shots) and self.shots[j].get('trans') == 'leak': f = X.leak(f, t - self.shots[j]['t'] + X.LEAK_CUT, j)
            if self.L.get('hook_fx') and n < 5 and i == 0: f = hook_fx(f, n)
            for c in self.caps:
                if c['t'] <= t + 1e-6 < c['end']: self.draw_caption(f, c, t, cache)
            tg = self.L.get('tag')
            if tg and sh.lay in ('square', 'card') and t < tg.get('until', 1e9):  # measured: mono caps, 33 px cap height, 16 px above the picture
                if 'tag' not in cache: cache['tag'] = T.line(tg['text'].upper(), 'mono', 45, '#FFFFFF', 0.0, 400)
                sp, ink, base = cache['tag']; blend(f, sp, self.W / 2, round(sh.y - 17), anchor=((ink[0] + ink[2]) / 2 / sp.shape[1], base / sp.shape[0]))
            g = self.L.get('grain', 0)
            if g: f = grain(f, n, g)
            yield f
        for s in live.values(): s.close()

    # ---------- sound ----------
    def sfx(self):
        a = self.d.get('audio', {}); ev = [dict(e) for e in a.get('sfx_list', [])]
        if a.get('sfx', 'auto') != 'auto':
            return ev
        for i, s in enumerate(self.shots):
            tr = s.get('trans', 'cut')
            if tr == 'leak': ev.append({'t': s['t'], 'name': 'swell'})
            if tr == 'push': ev.append({'t': s['t'] + 0.17, 'name': 'whoosh', 'args': {'d': 0.36}, 'gain': -2})
            if tr == 'flash': ev.append({'t': s['t'], 'name': 'shutter'})
            top = s.get('top') if isinstance(s.get('top'), dict) else s
            if top.get('pull'): ev.append({'t': s['t'] + 0.27, 'name': 'whoosh', 'args': {'d': 0.6, 'up': False}})
            if top.get('scene') == 'counter':
                d = top.get('dur', 1.0); ev += [{'t': s['t'] + d * q / 12, 'name': 'tick', 'gain': -5 + q * 0.3} for q in range(13)]
            if top.get('scene') == 'article' and top.get('hot'): ev.append({'t': s['t'] + top.get('mark_at', 0.45), 'name': 'marker', 'gain': -2})
        for o in self.ov:
            t, k = o['t'], o['type']
            if k in ('card', 'quote', 'follow') or (k == 'image' and o.get('enter', 'pop') == 'pop'): ev.append({'t': t + 0.05, 'name': 'pop'})
            if k == 'image' and o.get('enter') == 'slide': ev.append({'t': t + 0.12, 'name': 'whoosh', 'args': {'d': 0.3}, 'gain': -4})
            if k == 'arrow': ev.append({'t': t + 0.16, 'name': 'whoosh', 'args': {'d': 0.34}, 'gain': -8})
            if k == 'mark': ev.append({'t': t, 'name': 'marker'})
            if k == 'ring': ev.append({'t': t + 0.12, 'name': 'pop', 'gain': -3})
            if k == 'chapter': ev.append({'t': t + 0.06, 'name': 'hit', 'gain': -4})
            if k == 'detect': ev += [{'t': t + 0.02, 'name': 'tick'}, {'t': t + 0.12, 'name': 'tick', 'gain': -3}]
            if k == 'follow': ev.append({'t': t + o.get('press', 0.75), 'name': 'click'})
            if k == 'title3': ev.append({'t': t + 0.1, 'name': 'typing', 'args': {'n': 9, 'gap': 0.035}, 'gain': -2})
        ev.sort(key=lambda e: e['t']); out = []
        for e in ev:  # two effects closer than 60 ms turn to mud: keep the louder idea
            if out and e['t'] - out[-1]['t'] < 0.06 and e['name'] != 'tick' and out[-1]['name'] != 'tick': continue
            out.append(e)
        return out

    def sound(self, dst):
        a = self.d.get('audio', {}); v = a.get('voice', 'presenter' if self.P else None); vo = A.read(self.P['src'], self.dur, self.P.get('in', 0)) if v == 'presenter' and self.P else A.read(self.path(v), self.dur) if v else None
        m = a.get('music'); mu = A.bed(self.dur, **(a.get('bed') or {})) if m == 'synth' else A.read(self.path(m), self.dur + 1, a.get('music_in', 0)) if m else None
        x = A.mix(vo if vo is not None and len(vo) else None, mu, A.lay_sfx(self.sfx(), self.dur), self.dur, a.get('music_db', -21 if vo is not None else -14), a.get('duck_db', -8)); pk = np.abs(x).max(); x = x / max(1.0, pk / 0.97)
        raw = dst + '.raw.wav'; A.write(raw, x); A.master(raw, dst, a.get('target', -14.0)); os.remove(raw)
        if a.get('sfx_only'):  # second export for a trending track added in the app
            A.write(self.path(a['sfx_only']), A.lay_sfx(self.sfx(), self.dur))


def hook_fx(f, n):
    """Nishant's first six frames: three treated looks, two frames each, then the clean picture."""
    if n < 2: return cv2.applyColorMap(cv2.cvtColor(cv2.resize(cv2.resize(f, None, fx=0.03, fy=0.03, interpolation=cv2.INTER_AREA), (f.shape[1], f.shape[0]), interpolation=cv2.INTER_NEAREST), cv2.COLOR_BGR2GRAY), cv2.COLORMAP_JET)
    if n < 4: return 255 - f
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); return cv2.cvtColor(cv2.convertScaleAbs(cv2.filter2D(g, cv2.CV_16S, np.array([[-2, -1, 0], [-1, 0, 1], [0, 1, 2]])), alpha=0.5, beta=128), cv2.COLOR_GRAY2BGR)


_gr = []


def grain(f, n, a):
    if not _gr:
        r = np.random.default_rng(1); _gr.extend(cv2.GaussianBlur(r.normal(128, 26, (f.shape[0] + 64, f.shape[1] + 64)).clip(0, 255).astype(np.uint8), (3, 3), 0.7) for _ in range(3))
    g = _gr[n % 3]; ox, oy = (n * 17) % 64, (n * 29) % 64; g = g[oy:oy + f.shape[0], ox:ox + f.shape[1]]; g3 = cv2.merge([g] * 3)
    return cv2.addWeighted(f, 1.0, g3, a, -128 * a)


def render(ed, a, b, out, crf, preset):
    w = Writer(out, ed.W, ed.H, ed.fps, crf, preset)
    for f in ed.frames(a, b): w.write(f)
    w.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('edit'); p.add_argument('-o', '--out', default='out.mp4'); p.add_argument('--stills'); p.add_argument('--from', dest='a', type=float); p.add_argument('--to', dest='b', type=float); p.add_argument('--jobs', type=int, default=os.cpu_count() or 1); p.add_argument('--crf', type=int, default=17); p.add_argument('--preset', default='veryfast'); p.add_argument('--plan', action='store_true'); p.add_argument('--mute', action='store_true'); p.add_argument('--draft', action='store_true', help='allow empty picture slots'); p.add_argument('--part', nargs=3, help=argparse.SUPPRESS)
    o = p.parse_args(); ed = Edit(o.edit)
    if o.part:
        return render(ed, int(o.part[0]), int(o.part[1]), o.part[2], o.crf, o.preset)
    if o.plan:
        for i, s in enumerate(ed.shots):
            e = ed.shots[i + 1]['t'] if i + 1 < len(ed.shots) else ed.dur; q = s.get('top') or s.get('src') or ({'scene': s['scene']} if s.get('scene') else ''); print('%6.2f %5.2fs %-7s %-6s %s' % (s['t'], e - s['t'], s.get('layout', 'split'), s.get('trans', 'cut'), (('NEEDED: ' + q['need'] if q.get('need') and not (q.get('src') or q.get('scene')) else q.get('scene') or q.get('src') or q.get('color')) if isinstance(q, dict) else q) or 'presenter'))
        print('captions:', len(ed.caps)); [print('  %6.2f-%.2f %-5s %s' % (c['t'], c['end'], c['mode'], c.get('text') or c.get('lead', '') + ' / ' + c.get('punch', ''))) for c in ed.caps]; print('sound:', ' '.join('%s@%.2f' % (e['name'], e['t']) for e in ed.sfx())); return
    if o.stills:
        os.makedirs(o.out, exist_ok=True)
        for t in [float(x) for x in o.stills.split(',')]:
            n = min(ed.n - 1, int(round(t * ed.fps))); f = next(ed.frames(n, n + 1)); q = os.path.join(o.out, '%07.3f.jpg' % t); cv2.imwrite(q, f, [cv2.IMWRITE_JPEG_QUALITY, 92]); print(q)
        return
    holes = ed.holes()
    if holes and not o.draft: raise SystemExit('pictures still missing at %s s. Fill them in, or add --draft to render with grey cards.' % ', '.join('%.2f' % h for h in holes))
    a = int(round((o.a or 0) * ed.fps)); b = min(ed.n, int(round(o.b * ed.fps))) if o.b else ed.n; t0 = time.time(); J = max(1, min(o.jobs, (b - a) // 45 or 1)); tmp = tempfile.mkdtemp(prefix='reel_'); cut = [a + (b - a) * i // J for i in range(J + 1)]; ps = []
    for i in range(J):
        ps.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), o.edit, '--crf', str(o.crf), '--preset', o.preset, '--part', str(cut[i]), str(cut[i + 1]), f'{tmp}/{i}.mp4']))
    if any(q.wait() for q in ps): raise SystemExit('a render job failed; see the message above')
    open(f'{tmp}/l.txt', 'w').write(''.join(f"file '{tmp}/{i}.mp4'\n" for i in range(J))); cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', f'{tmp}/l.txt']
    if not o.mute:
        ed.sound(f'{tmp}/a.wav'); cmd += ['-ss', '%.4f' % (a / ed.fps), '-i', f'{tmp}/a.wav', '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-t', '%.4f' % ((b - a) / ed.fps)]
    subprocess.run(cmd + ['-c:v', 'copy', '-movflags', '+faststart', o.out], check=True); subprocess.run(['rm', '-rf', tmp]); print('%s  %d frames in %.0f s' % (o.out, b - a, time.time() - t0))


if __name__ == '__main__':
    main()
