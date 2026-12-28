"""Scenes for fests, workshops, club nights: grainy gradients, slang words, newspaper cut-outs, the info card.
Rules behind them came from a real college promo: nothing held long, no face twice, local words readable at a glance."""
import math

import cv2
import numpy as np

from . import ease as E
from . import text as T
from .comp import blend, zoomed
from .comps import Mark, load_rgba, pop_in, rounded, with_drop
from .scenes import Scene, bgr, scene

# word colour, ground colour, shadow colour: every pair is above 7:1 so a word reads in a third of a second
PAIRS = {'sun': ('#FFE600', '#1A0B3D', '#E4002B'), 'milk-red': ('#FFFFFF', '#B8001F', '#3A0010'), 'ink-pink': ('#1A0420', '#FF9EDB', '#FFFFFF'), 'ink-lime': ('#0B1A05', '#C8FF2E', '#FFFFFF'), 'milk-teal': ('#FFFFFF', '#00534C', '#00211E'), 'ink-mango': ('#1B0E00', '#FFB01F', '#FFFFFF'), 'milk-indigo': ('#FFFFFF', '#2A1B8F', '#0E0838')}


def ratio(a, b):
    """WCAG contrast of two hex colours."""
    f = lambda c: sum(k * ((v / 255 / 12.92) if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), T.rgba(c)[:3])); x, y = sorted((f(a), f(b)), reverse=True); return (x + .05) / (y + .05)


_noise = {}


def grainy(w, h, stops, t, seed=1, grain=15, speed=1.0):
    """Mesh gradient that drifts, with grain coarse enough to survive Instagram's compression."""
    H, W = h // 20 + 1, w // 20 + 1; y, x = np.mgrid[0:H, 0:W].astype(np.float32); x /= W; y /= H; r = np.random.default_rng(seed); C = [np.array(bgr(s), np.float32) for s in stops]; acc = np.zeros((H, W, 3), np.float32) + C[0] * 0.55; ws = np.full((H, W), 0.55, np.float32)
    for i, c in enumerate(C):
        a, b, p, q = r.uniform(0.05, 0.95), r.uniform(0.05, 0.95), r.uniform(0, 6.28), r.uniform(0.18, 0.34); cx = a + 0.20 * math.sin(t * speed * 0.9 + p); cy = b + 0.16 * math.cos(t * speed * 0.7 + p * 1.7); g = np.exp(-(((x - cx) / (q + .12)) ** 2 + ((y - cy) / q) ** 2)) * 1.6; acc += g[..., None] * c; ws += g
    im = cv2.resize(np.clip(acc / ws[..., None], 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
    if (w, h) not in _noise:
        n = np.random.default_rng(7).normal(128, 42, ((h + 80) // 2, (w + 80) // 2)).clip(0, 255).astype(np.uint8); _noise[(w, h)] = cv2.merge([cv2.resize(n, (w + 80, h + 80), interpolation=cv2.INTER_LINEAR)] * 3)
    k = int(t * 12) * 37; ox, oy = k % 80, (k * 3) % 80; return cv2.addWeighted(im, 1.0, _noise[(w, h)][oy:oy + h, ox:ox + w], grain / 42.0, -128 * grain / 42.0)


def word_sprite(txt, size, ink, off_col, role='heavy', off=0.055):
    """Word with a solid offset shadow (not a blur), which is what keeps slang readable on a busy ground."""
    m, b, base = T.text_mask(txt, role, size, -0.02 if not T.INDIC.search(txt) else 0, 800, pad=20); d = int(size * off); h, w = m.shape; o = np.zeros((h + d, w + d, 4), np.uint8); sh = T.colorize(m, off_col)
    for k in range(d, 0, -1): T.over(o, sh, k, k)
    T.over(o, T.colorize(m, ink), 0, 0); return o[max(0, b[1] - 4):b[3] + d + 4, max(0, b[0] - 4):b[2] + d + 4]


class Ground:
    """What is behind the words: gradient, colour, or a photo that keeps moving."""

    def ground(self, t):
        s = self.s
        if s.get('photo'):
            if not hasattr(self, 'ph'):
                im = cv2.imread(s['photo']); k = max(self.w / im.shape[1], self.h / im.shape[0]) * 1.12; self.ph = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            f = zoomed(self.ph, 1.0 + 0.05 * t, self.w, self.h, *s.get('focus', (0.5, 0.42))); return cv2.convertScaleAbs(f, alpha=s.get('dim', 0.72))
        return grainy(self.w, self.h, s.get('stops', ['#7A0BC0', '#FF2E63', '#FFB01F', '#1A0B3D']), t + s.get('phase', 0), s.get('seed', 1), s.get('grain', 15), s.get('speed', 1.4))


@scene('grad')
class Grad(Ground, Scene):
    def frame(self, t): return self.ground(t)


@scene('slang')
class Slang(Ground, Scene):
    """One local word, huge, on the beat. The colour pair is checked; a weak pair stops the build."""

    def build(self, s):
        ink, gr, off = PAIRS[s['pair']] if s.get('pair') else (s['ink'], s['on'], s.get('shadow', '#000000'))
        if ratio(ink, gr) < 4.5: raise SystemExit(f"slang '{s['text']}': {ink} on {gr} is only {ratio(ink, gr):.1f}:1, needs 4.5:1")
        L = s['text'].split('\n'); role = s.get('role', 'heavy'); size = min(min(s.get('size', 440), 100 * self.w * 0.86 / max(1, T.width(l, role, 100, 0, 800))) for l in L); self.sp = [word_sprite(l, size, ink, off, role) for l in L]; self.size = size
        if not s.get('photo') and not s.get('stops'): s['stops'] = [gr, gr, '#%02X%02X%02X' % tuple(min(255, int(v * 1.35 + 14)) for v in T.rgba(gr)[:3]), '#%02X%02X%02X' % tuple(int(v * 0.72) for v in T.rgba(gr)[:3])]
        self.under = T.box(self.w * 0.92, sum(p.shape[0] for p in self.sp) + 90, 0, T.rgba(gr, 0.86)) if s.get('photo') else None

    def frame(self, t):
        s = self.s; f = self.ground(t); y = s.get('y', self.h * 0.48) - sum(p.shape[0] for p in self.sp) / 2; an = s.get('angle', -4); z = E.spring(t + 0.03, 900, 30) * (1 + 0.015 * t)
        for i, p in enumerate(self.sp): blend(f, p, self.w / 2 + (-1) ** i * 8 * math.sin(t * 5), y + p.shape[0] / 2, max(0.05, z), an, min(1, t / 0.05)); y += p.shape[0] + 10
        return f


@scene('poster')
class Poster(Ground, Scene):
    """Event name on the first big beat; people cut out in front of the type when you pass cut-out PNGs."""

    def build(self, s):
        L = s['title'].split('\n'); role = s.get('role', 'cond'); self.sp = []
        for l in L:
            size = min(s.get('size', 460), 100 * self.w * 0.90 / max(1, T.width(l, role, 100, -0.01))); self.sp.append(word_sprite(l, size, s.get('ink', '#FFF4D6'), s.get('shadow', '#16051F'), role, 0.035))
        self.cut = [load_rgba(p, h=int(self.h * s.get('ph', 0.52))) for p in s.get('cutouts', [])]

    def frame(self, t):
        s = self.s; f = self.ground(t); y = s.get('y', self.h * 0.20)
        if s.get('kicker'): self.text(f, s['kicker'], self.w / 2, y - 40, 'heavy', 40, s.get('ink', '#FFF4D6'), min(1, t / 0.15), 0.04, 700, 'ms')
        for i, p in enumerate(self.sp):
            q = E.out5((t - 0.07 * i) / 0.42); blend(f, p, self.w / 2, y + p.shape[0] / 2 + (1 - q) * 90, 1 + 0.02 * t, 0, min(1, (t - 0.07 * i) / 0.08), (0, int(26 * (1 - q)))); y += p.shape[0] + 14
        n = len(self.cut)
        for i, c in enumerate(self.cut):
            q = E.out5((t - 0.18 - 0.08 * i) / 0.5); blend(f, c, self.w * (i + 1) / (n + 1) + (i - (n - 1) / 2) * 40, self.h + (1 - q) * 500, 1 + 0.012 * t, 0, 1 if t > 0.18 + 0.08 * i else 0, anchor=(0.5, 1))
        if s.get('sub'): self.text(f, s['sub'], self.w / 2, y + 60, 'heavy', T.fit_size(s['sub'], 'heavy', self.w * 0.74, 34, 58, -0.01, 600), s.get('ink', '#FFF4D6'), E.lin((t - 0.35) / 0.2), -0.01, 600, 'ms')
        return f


@scene('paper')
class Paper(Scene):
    """Newspaper scene: paper ground, a print with tape, a headline with one marked phrase, a stamp."""

    def build(self, s):
        r = np.random.default_rng(s.get('seed', 5)); W, H = self.w, self.h; n = cv2.GaussianBlur(r.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (0, 0), 1.2); n = cv2.resize(n / n.std(), (W, H)); b = np.array(bgr(s.get('paper', '#EFE6D2')), np.float32); v = cv2.resize(cv2.GaussianBlur(r.normal(0, 1, (24, 14)).astype(np.float32), (0, 0), 2), (W, H), interpolation=cv2.INTER_CUBIC); self.bg = np.clip(b + n[..., None] * 3.2 + v[..., None] * 16, 0, 255).astype(np.uint8)
        im = load_rgba(s['src'], w=s.get('pw', int(W * 0.72))); im = im[:int(im.shape[1] * s.get('ratio', 1.12))]
        if s.get('mono', True): g = cv2.cvtColor(im[:, :, :3], cv2.COLOR_BGR2GRAY); g = cv2.convertScaleAbs(g, alpha=1.18, beta=-12); im = np.dstack([g, g, g, im[:, :, 3]])
        p = np.zeros((im.shape[0] + 74, im.shape[1] + 36, 4), np.uint8); p[:] = (246, 250, 252, 255); p[18:18 + im.shape[0], 18:18 + im.shape[1]] = im; self.p = with_drop(p, 20, 0.34, 10); tape, _ = T.box(190, 54, 2, '#E9D98BC8'); self.tape = tape; size = s.get('size', 94); self.size = size; self.kick = s.get('kicker', '')
        base = np.dstack([self.bg, np.full((H, W), 255, np.uint8)]); _, self.marks = T.flow(base, s.get('head', ''), W * 0.08, s.get('head_y', H * 0.68), W * 0.84, 'serif_up', size, '#17120C', size * 1.10, s.get('hot', ''))
        self.bg = base[:, :, :3].copy()

    def frame(self, t):
        s = self.s; z = 1.03 - 0.012 * t; f = self.bg.copy(); q = E.out5(t / 0.34); an = s.get('angle', -4)
        if self.marks and t > 0.35: Mark({'lines': self.marks, 'color': s.get('marker', '#FFE23A'), 'dur': 0.5}, None).draw(f, t - 0.35, 9)
        blend(f, self.p, self.w * 0.5, s.get('py', self.h * 0.33), 1.25 - 0.25 * q + 0.01 * t, an * q + 10 * (1 - q), min(1, t / 0.05)); blend(f, self.tape, self.w * 0.5, s.get('py', self.h * 0.33) - self.p.shape[0] * 0.5 + 62, 1, an - 5, min(1, max(0, t - 0.16) / 0.05))
        if self.kick: self.text(f, self.kick.upper(), self.w * 0.08, s.get('head_y', self.h * 0.68) - self.size * 1.15, 'mono', 30, '#8A1C1C', min(1, t / 0.15), 0.05, 600)
        if s.get('stamp') and t > 0.75:
            if not hasattr(self, 'st'):
                m = 14; w = T.width(s['stamp'].upper(), 'cond', 92, 0.03); su, c = T.surface(w + 80, 150); T.rrect(c, m, m, w + 80 - 2 * m, 150 - 2 * m, 8); T.setc(c, '#B3161B'); c.set_line_width(8); c.stroke(); self.st = T.to_sprite(su); T.put_text(self.st, s['stamp'].upper(), (w + 80) / 2, 76, 'cond', 92, '#B3161B', 0.03, anchor='mm')
            k = E.out3((t - 0.75) / 0.12); blend(f, self.st, self.w * 0.70, self.h * 0.56, 1.9 - 0.9 * k, 12, 0.92 * k)
        return zoomed(f, z, self.w, self.h, 0.5, 0.45)


ICON = {'date': 'cal', 'time': 'clock', 'venue': 'pin', 'link': 'link', 'price': 'tag'}


@scene('info')
class Info(Ground, Scene):
    """Date, time, place, link. Held at least 1.8 s. Facts come from the edit file; a missing one prints as [DATE] and is reported."""

    def build(self, s):
        self.rows = [(k, s[k]) for k in ('date', 'time', 'venue', 'price', 'link') if k in s]; w = self.w - 120; rh = 138; h = rh * len(self.rows) + 60; self.card, self.m = T.box(w, h, 44, s.get('card', '#FFF7E6'), drop=(34, 0.4, 16)); ink = s.get('ink', '#1B0B22'); ac = s.get('accent', '#C2143C'); self.ch = h
        for i, (k, v) in enumerate(self.rows):
            y = self.m + 30 + rh * (i + 0.5); su, c = T.surface(72, 72); T.setc(c, ac); c.set_line_width(6); c.set_line_cap(1); c.set_line_join(1); q = ICON[k]
            if q == 'cal': T.rrect(c, 10, 16, 52, 48, 8); c.stroke(); c.move_to(10, 32); c.line_to(62, 32); c.move_to(24, 8); c.line_to(24, 20); c.move_to(48, 8); c.line_to(48, 20); c.stroke()
            elif q == 'clock': c.arc(36, 36, 27, 0, 7); c.stroke(); c.move_to(36, 20); c.line_to(36, 37); c.line_to(48, 44); c.stroke()
            elif q == 'pin': c.arc(36, 28, 19, math.pi * 0.85, math.pi * 2.15); c.line_to(36, 66); c.close_path(); c.stroke(); c.arc(36, 28, 6, 0, 7); c.fill()
            elif q == 'tag': c.move_to(10, 34); c.line_to(34, 10); c.line_to(62, 10); c.line_to(62, 38); c.line_to(38, 62); c.close_path(); c.stroke(); c.arc(50, 22, 4, 0, 7); c.fill()
            else: T.rrect(c, 8, 26, 32, 22, 11); c.stroke(); T.rrect(c, 32, 26, 32, 22, 11); c.stroke()
            T.over(self.card, T.to_sprite(su), int(self.m + 44), int(y - 36)); v = str(v or '[%s]' % k.upper()); sz = T.fit_size(v, 'heavy', w - 210, 30, 58, -0.02, 700); T.put_text(self.card, v, self.m + 146, y, 'heavy', sz, ink if not v.startswith('[') else '#C2143C', -0.02, 700, 'lm')
            if i: cv2.line(self.card, (int(self.m + 44), int(y - rh / 2)), (int(self.m + w - 44), int(y - rh / 2)), (205, 222, 232, 255), 2)
        self.title = word_sprite(s['title'], min(230, 100 * self.w * 0.86 / max(1, T.width(s['title'], 'cond', 100))), s.get('title_ink', '#FFE600'), '#16051F', 'cond', 0.05) if s.get('title') else None

    def frame(self, t):
        f = self.ground(t); y = self.h * 0.52; q = E.out5(t / 0.4)
        if self.title is not None: blend(f, self.title, self.w / 2, y - self.ch / 2 - self.title.shape[0] / 2 - 50, 0.7 + 0.3 * E.pop(t), 0, min(1, t / 0.06))
        blend(f, self.card, self.w / 2, y + (1 - q) * 160, 1, 0, min(1, t / 0.1))
        if self.s.get('foot'): self.text(f, self.s['foot'], self.w / 2, y + self.ch / 2 + 110, 'heavy', T.fit_size(self.s['foot'], 'heavy', self.w * 0.8, 30, 44, -0.01, 700), '#FFFFFF', E.lin((t - 0.3) / 0.2), -0.01, 700, 'ms')
        return f
