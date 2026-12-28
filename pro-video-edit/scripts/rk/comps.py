"""Overlay components. Each one is built once (sprites) and drawn per frame with draw(frame, t, left):
t = seconds since it came in, left = seconds until it goes. Sizes are for a 1080 x 1920 frame."""
import math
import os

import cv2
import numpy as np

from . import ease as E
from . import text as T
from .comp import blend, mul_rows, IMG

REG = {}


def comp(name):
    def f(cls):
        REG[name] = cls; cls.kind = name
        return cls
    return f


class Base:
    behind = False

    def __init__(self, s, ctx):
        self.s, self.ctx = s, ctx
        self.build(s)

    def build(self, s): ...
    def draw(self, f, t, left): ...


def load_rgba(path, w=None, h=None):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None:
        raise FileNotFoundError(path)
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    if w or h:
        k = (w / im.shape[1]) if w else (h / im.shape[0])
        im = cv2.resize(im, (max(1, round(im.shape[1] * k)), max(1, round(im.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    if im.shape[2] == 3:
        return np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    a = im[:, :, 3]; m = cv2.merge([a] * 3)
    return np.dstack([cv2.multiply(im[:, :, :3], m, scale=1 / 255.0), a])


def rounded(sp, r):
    """Round the corners of an opaque sprite."""
    h, w = sp.shape[:2]
    s, c = T.surface(w, h); T.rrect(c, 0, 0, w, h, r); c.set_source_rgba(1, 1, 1, 1); c.fill()
    m = T.to_sprite(s)[:, :, 3]
    return cv2.multiply(sp, cv2.merge([m] * 4), scale=1 / 255.0)


def with_drop(sp, blur=24, alpha=0.35, dy=10):
    m = int(blur * 2 + dy)
    a = cv2.copyMakeBorder(sp[:, :, 3], m, m, m, m, cv2.BORDER_CONSTANT, value=0)
    q = cv2.resize(a, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA); k = max(3, int(blur / 2) | 1)
    q = cv2.GaussianBlur(q, (k, k), blur / 8.0); q = cv2.resize(q, (a.shape[1], a.shape[0]))
    q = cv2.warpAffine(q, np.float32([[1, 0, 0], [0, 1, dy]]), (a.shape[1], a.shape[0]))
    return T.over(T.colorize(q, T.rgba('#000000', alpha)), sp, m, m)


def pop_in(f, sp, x, y, t, left, angle=0.0, out=0.0):
    """Measured card pop: spring to 111 % at 0.13 s and back, zoom-blurred while it is fast."""
    s = E.pop(t)
    v = abs(E.pop(t + 1 / 60) - E.pop(t - 1 / 60)) * 30
    b = int(min(14, v * 1.1)) if t < 0.12 else 0
    al = min(1.0, t / 0.05)
    if out and left < out:
        k = E.in3(1 - left / out); s *= 1 - 0.25 * k; al *= 1 - k
    return blend(f, sp, x, y, s, angle, al, (b, b))


@comp('arrow')
class Arrow(Base):
    """Dashed arrow that draws itself on in 0.44 s with the head riding the tip."""

    def build(self, s):
        self.w = s.get('width', 11); self.col = s.get('color', '#FFFFFF'); self.d = s.get('draw', 0.44)
        x0, y0 = s['from']; x1, y1 = s['to']; b = s.get('bend', 0.35)
        L = math.hypot(x1 - x0, y1 - y0); mx, my = (x0 + x1) / 2 - (y1 - y0) * b, (y0 + y1) / 2 + (x1 - x0) * b
        u = np.linspace(0, 1, 160)
        self.P = np.stack([(1 - u) ** 2 * x0 + 2 * u * (1 - u) * mx + u * u * x1, (1 - u) ** 2 * y0 + 2 * u * (1 - u) * my + u * u * y1], 1)
        self.S = np.r_[0, np.cumsum(np.hypot(*np.diff(self.P, axis=0).T))]
        self.o = self.P.min(0) - 60; self.sz = self.P.max(0) - self.P.min(0) + 120

    def draw(self, f, t, left):
        p = E.soft(t / self.d); tot = self.S[-1]; head = self.s.get('head', 50)
        L = max(1.0, p * tot); ex = np.interp(L, self.S, self.P[:, 0]); ey = np.interp(L, self.S, self.P[:, 1])
        bx = np.interp(max(0, L - head), self.S, self.P[:, 0]); by = np.interp(max(0, L - head), self.S, self.P[:, 1])
        s, c = T.surface(*self.sz); c.translate(-self.o[0], -self.o[1]); T.setc(c, self.col)
        body = max(0.0, L - head * 0.8)
        c.set_line_width(self.w); c.set_dash([self.w * 1.55, self.w * 1.05]); c.set_line_join(1)
        k = np.searchsorted(self.S, body); c.move_to(*self.P[0])
        for q in self.P[1:max(1, k)]:
            c.line_to(*q)
        if body > 2:
            c.line_to(np.interp(body, self.S, self.P[:, 0]), np.interp(body, self.S, self.P[:, 1]))
        c.stroke(); c.set_dash([])
        a = math.atan2(ey - by, ex - bx) if p > 0.02 else math.atan2(self.P[4, 1] - self.P[0, 1], self.P[4, 0] - self.P[0, 0])
        c.save(); c.translate(ex, ey); c.rotate(a); c.move_to(0, 0); c.line_to(-head, -head * 0.42); c.line_to(-head * 0.78, 0); c.line_to(-head, head * 0.42); c.close_path(); c.fill(); c.restore()
        sp = T.to_sprite(s)
        al = min(1.0, t / 0.05) * min(1.0, left / 0.08 if left < 0.08 else 1)
        return blend(f, sp, self.o[0], self.o[1], 1, 0, al, anchor=(0, 0))


@comp('ring')
class Ring(Base):
    """White circle that draws round a detail; optional fat arrow pushing towards it."""

    def draw(self, f, t, left):
        s = self.s; x, y = s['at']; r = s.get('r', 145); w = s.get('width', 14); p = E.out3(t / s.get('draw', 0.3))
        m = r + w + 4; su, c = T.surface(2 * m, 2 * m); T.setc(c, s.get('color', '#FFFFFF')); c.set_line_width(w); c.set_line_cap(1)
        c.arc(m, m, r, -math.pi * 0.75, -math.pi * 0.75 + 2 * math.pi * p); c.stroke()
        blend(f, T.to_sprite(su), x, y)
        if 'arrow_from' in s and t > 0.12:
            a = math.radians(s['arrow_from']); L = s.get('arrow_len', 165); q = E.pop(t - 0.12)
            su, c = T.surface(L + 8, 120); T.setc(c, s.get('color', '#FFFFFF')); h = 60
            c.move_to(4, h - 22); c.line_to(L - 78, h - 22); c.line_to(L - 78, h - 50); c.line_to(L, h); c.line_to(L - 78, h + 50); c.line_to(L - 78, h + 22); c.line_to(4, h + 22); c.close_path(); c.fill()
            d = r + 14 + 26 * (1 - q)
            blend(f, T.to_sprite(su), x + math.cos(a) * d, y + math.sin(a) * d, max(0.02, q), math.degrees(a) + 180, 1, anchor=(1, 0.5))
        return f


@comp('card')
class UiCard(Base):
    """White app card with rows, as in 'Recorded jhatkas': 544 px wide, radius 17, 97 px rows."""

    def build(self, s):
        rows = s.get('rows', []); w = s.get('w', 544); head = 58 if s.get('title') else 14; rh = s.get('row_h', 97)
        h = head + rh * len(rows) + 10
        sp, m = T.box(w, h, s.get('r', 17), s.get('fill', '#FFFFFF'), drop=(26, 0.38, 12)); ink = s.get('ink', '#1B1B1F'); sub = s.get('sub', '#8A8A93')
        if s.get('title'):
            T.put_text(sp, s['title'], m + 24, m + 40, 'ui', 26, ink)
        for i, r in enumerate(rows):
            y = m + head + i * rh
            if i:
                cv2.rectangle(sp, (m + 24, int(y)), (m + w - 24, int(y)), (238, 236, 236, 255), 1)
            x = m + 24
            if r.get('icon', 'warn'):
                su, c = T.surface(34, 32); T.setc(c, r.get('tint', '#D1303F')); c.set_line_join(1); c.set_line_width(4); c.move_to(17, 4); c.line_to(30, 28); c.line_to(4, 28); c.close_path(); c.fill_preserve(); c.stroke()
                T.setc(c, '#FFFFFF'); c.rectangle(15.6, 11, 2.9, 9); c.fill(); c.arc(17, 24, 1.8, 0, 7); c.fill(); T.over(sp, T.to_sprite(su), int(x), int(y + rh / 2 - 18)); x += 58
            T.put_text(sp, r['title'], x, y + rh * 0.46, 'uibold', 24, ink, wght=600)
            if r.get('sub'):
                T.put_text(sp, r['sub'], x, y + rh * 0.74, 'ui', 18, sub, wght=400)
            if r.get('value'):
                T.put_text(sp, r['value'], m + w - 24, y + rh * 0.56, 'uibold', 24, ink, wght=600, anchor='rs')
        self.sp = sp; self.w, self.h = w, h
        self.fan = [load_rgba(p, w=s.get('fan_w', 170)) for p in s.get('fan', [])]

    def draw(self, f, t, left):
        x, y = self.s['at']
        for i, sp in enumerate(self.fan):  # notes fan out from behind the corner between 0.13 and 0.40 s
            p = E.out3((t - 0.13 - 0.02 * i) / 0.27)
            if p > 0:
                blend(f, sp, x + self.w * 0.30, y - self.h / 2 + 34, 1, (-46 + 92 * i / max(1, len(self.fan) - 1)) * p + 18, min(1, p * 3), anchor=(0.5, 1.0))
        return pop_in(f, self.sp, x, y, t, left, self.s.get('angle', 0), self.s.get('out', 0))


@comp('image')
class Image_(Base):
    """A cut-out or screenshot. enter: pop | cut | slide (from a side, with motion blur) | rise."""

    def build(self, s):
        sp = load_rgba(s['src'], w=s.get('w'), h=s.get('h'))
        if s.get('r'):
            sp = rounded(sp, s['r'])
        if s.get('drop', True):
            sp = with_drop(sp, *s.get('drop_spec', (24, 0.35, 10)))
        self.sp = sp; self.behind = s.get('behind', False)

    def draw(self, f, t, left):
        s = self.s; x, y = s['at']; an = s.get('angle', 0); e = s.get('enter', 'pop')
        z = 1 + s.get('drift', 0.0) * t
        if e == 'pop':
            return pop_in(f, self.sp, x, y, t, left, an, s.get('out', 0))
        if e == 'slide':
            T_ = s.get('dur', 0.27); p = E.out5(t / T_); v = abs(E.out5((t + 1 / 60) / T_) - E.out5((t - 1 / 60) / T_)); dx, dy = s.get('from', (420, 160))
            return blend(f, self.sp, x + dx * (1 - p), y + dy * (1 - p), z, an, min(1, t / 0.06), (int(min(60, abs(dx) * v / 2)), int(min(60, abs(dy) * v / 2))))
        if e == 'rise':
            p = E.out5(t / s.get('dur', 0.5)); return blend(f, self.sp, x, y + 60 * (1 - p), z, an, min(1, t / 0.18))
        return blend(f, self.sp, x, y, z, an)


@comp('mark')
class Mark(Base):
    """Highlighter on real text in the picture. lines = [[x, y, w, h], ...] in frame pixels.
    yellow: multiplied, so the ink stays dark. invert: the 'selected text' look used on articles."""

    def build(self, s):
        self.L = s['lines']; tot = sum(l[2] for l in self.L); d = s.get('dur', 0.66 * max(1, len(self.L)) if s.get('mode', 'yellow') == 'yellow' else tot / 760.0)
        self.t = []; a = 0
        for l in self.L:
            b = a + d * l[2] / tot; self.t.append((a, b)); a = b

    def draw(self, f, t, left):
        mode = self.s.get('mode', 'yellow'); an = self.s.get('angle', 0)
        for (x, y, w, h), (a, b) in zip(self.L, self.t):
            p = E.wipe(t - a, b - a + 0.09) if mode == 'yellow' else E.lin((t - a) / max(1e-3, b - a))
            if p <= 0:
                continue
            m = np.zeros(f.shape[:2], np.uint8) if an else None
            if an:
                ca, sa = math.cos(math.radians(an)), math.sin(math.radians(an))
                q = np.array([[0, 0], [w * p, 0], [w * p, h], [0, h]], np.float64); q = np.stack([x + q[:, 0] * ca - q[:, 1] * sa, y + q[:, 0] * sa + q[:, 1] * ca], 1)
                cv2.fillPoly(m, [np.round(q * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
                x0, y0 = np.maximum(0, np.floor(q.min(0)).astype(int)); x1, y1 = np.minimum([f.shape[1], f.shape[0]], np.ceil(q.max(0)).astype(int) + 1)
            else:
                x0, y0, x1, y1 = max(0, int(x)), max(0, int(y)), min(f.shape[1], int(round(x + w * p))), min(f.shape[0], int(y + h))
            if x1 <= x0 or y1 <= y0:
                continue
            r = f[y0:y1, x0:x1]
            if mode == 'yellow':
                c = T.rgba(self.s.get('color', '#FFF02B')); g = np.empty_like(r); g[:] = (c[2], c[1], c[0]); g = cv2.multiply(r, g, scale=1 / 255.0)
            else:
                g = 255 - r
            if an:
                mm = cv2.merge([m[y0:y1, x0:x1]] * 3); r[:] = cv2.add(cv2.multiply(g, mm, scale=1 / 255.0), cv2.multiply(r, 255 - mm, scale=1 / 255.0))
            else:
                r[:] = g
        return f


@comp('chapter')
class Chapter(Base):
    """'#01' marker: digits 186 px tall in lime, '#' in warm grey, black-on-white label above. Comes in under the light leak."""

    def build(self, s):
        size = s.get('size', 266); n = str(s['n']); n = n if n.startswith('#') else '#%02d' % int(n)
        a, ai, ab = T.line(n[0], 'heavy', size, s.get('hash', '#C8C4C1'), -0.03, shade=(10, 0.18, 4))
        b, bi, bb = T.line(n[1:], 'heavy', size, s.get('color', '#C9FF0D'), -0.045, shade=(10, 0.18, 4))
        gap = -4; W = (ai[2] - ai[0]) + gap + (bi[2] - bi[0]); H = max(ab, bb) + 40
        sp = np.zeros((int(H + 30), int(W + 60), 4), np.uint8)
        T.over(sp, a, 30 - ai[0], int(H - ab)); T.over(sp, b, int(30 + ai[2] - ai[0] + gap - bi[0]), int(H - bb)); self.num = sp; self.base = H
        lab = s.get('label', '').upper(); fs = 41
        w = T.width(lab, 'uibold', fs, -0.01); k = min(1, 780 / max(1, w)); fs *= k; w *= k
        q, m = T.box(w + 30, 57, 3, '#EFEFEF'); T.put_text(q, lab, m + 15, m + 28.5, 'uibold', fs, '#101010', -0.01, anchor='lm'); self.lab = q

    def draw(self, f, t, left):
        x, y = self.s.get('at', (540, 1318))
        s = E.spring(t + 0.045, 420, 26); s = 0.45 + 0.55 * s if t < 0.5 else 1.0
        blend(f, self.num, x, y, s, 0, min(1, t / 0.07), (int(max(0, 10 - t * 80)), 0), anchor=(0.5, self.base / self.num.shape[0]))
        p = E.out3((t - 0.03) / 0.2)
        if t > 0.03:
            blend(f, self.lab, x, y - 257, (1.7 - 0.7 * p, 1.0), 0, min(1, (t - 0.03) / 0.06), (int(46 * (1 - p)), 0))
        return f


@comp('follow')
class Follow(Base):
    """Follow chip: 527 x 125 at y 1246, glass green-grey, photo, handle, a button that a cursor presses."""

    def build(self, s):
        if not s.get('handle'):
            raise ValueError("follow needs the creator's real handle; never make one up")
        w, h = 527, 125; sp, m = T.box(w, h, 30, s.get('fill', '#4E5A52E8'), '#8E9A92', 2, drop=(18, 0.3, 8))
        if s.get('photo'):
            av = rounded(load_rgba(s['photo'], w=84)[:84], 20); T.over(sp, av, m + 30, m + 20)
        T.put_text(sp, s['handle'], m + 130, m + h / 2, 'heavy', 28, '#FFFFFF', -0.01, 700, 'lm')
        self.m = m; self.sp = sp
        self.btn = []
        for txt, fill, ink in (('Follow', '#00000000', '#DDE3DF'), ('Following', '#FFFFFF', '#1A1F1C')):
            b, bm = T.box(140, 40, 20, fill, '#B7C0BA', 2); T.put_text(b, txt, bm + 70, bm + 20, 'caption2', 24, ink, anchor='mm'); self.btn.append(b)
        su, c = T.surface(40, 46); c.move_to(4, 3); c.line_to(4, 34); c.line_to(12, 27); c.line_to(18, 41); c.line_to(24, 38); c.line_to(18, 25); c.line_to(29, 25); c.close_path(); T.setc(c, '#FFFFFF'); c.fill_preserve(); T.setc(c, '#111111'); c.set_line_width(2); c.stroke(); self.cur = T.to_sprite(su)

    def draw(self, f, t, left):
        x, y = self.s.get('at', (533, 1308)); hit = self.s.get('press', 0.75)
        pop_in(f, self.sp, x, y, t, left)
        if t > 0.16:
            q = 1 - 0.1 * math.exp(-((t - hit) / 0.05) ** 2); blend(f, self.btn[t >= hit], x + 170, y, q)
            p = E.smooth((t - 0.2) / (hit - 0.25)); blend(f, self.cur, x + 330 - 140 * p, y + 210 - 188 * p, q, 0, min(1, (t - 0.16) / 0.1), anchor=(0.1, 0.05))
        return f


@comp('detect')
class Detect(Base):
    """Computer-vision box: corner brackets, ellipse, label plate. For showing what a camera or model sees."""

    def draw(self, f, t, left):
        s = self.s; x, y, w, h = s['box']; col = s.get('color', '#41D873'); p = E.out3(t / 0.18); g = 26 * (1 - p)
        X, Y, W, H = x - g, y - g, w + 2 * g, h + 2 * g; m = 90; su, c = T.surface(W + 2 * m, H + 2 * m); c.translate(m, m); T.setc(c, col); c.set_line_width(5); L = s.get('corner', 72)
        for (cx, cy, dx, dy) in ((0, 0, 1, 1), (W, 0, -1, 1), (W, H, -1, -1), (0, H, 1, -1)):
            c.move_to(cx + dx * L, cy); c.line_to(cx, cy); c.line_to(cx, cy + dy * L * 0.8)
        c.stroke()
        if s.get('ellipse', True):
            c.save(); c.translate(W / 2, H / 2); c.scale(W / 2 - 6, H / 2 - 6); c.arc(0, 0, 1, 0, 2 * math.pi * min(1, t / 0.3)); c.restore(); c.set_line_width(4); c.stroke()
        blend(f, T.to_sprite(su), X - m, Y - m, 1, 0, min(1, t / 0.05), anchor=(0, 0))
        if not hasattr(self, 'plate'):
            a, b = s.get('label', ['#1 OBJECT', 'conf 92%']); pw = max(T.width(a, 'mono', 27), T.width(b, 'mono', 24)) + 34
            sp, mm = T.box(pw, 74, 3, '#0E1512D8', col, 2); T.put_text(sp, a, mm + 16, mm + 31, 'mono', 27, col); T.put_text(sp, b, mm + 16, mm + 60, 'mono', 24, '#E8F2EC'); self.plate = sp
        if int(t * 30) not in (3, 4):  # one flicker, as in the reel
            blend(f, self.plate, x, y - 8, 1, 0, 1.0 if t > 0.06 else 0, anchor=(0, 1))
        return f


@comp('nametag')
class NameTag(Base):
    """NAME, ROLE in condensed caps on the lower-left corner of a clip card."""

    def build(self, s):
        self.sp, self.ink, _ = T.line(s['text'].upper(), 'cond', s.get('size', 62), s.get('color', '#FFFFFF'), 0.0, shade=(8, 0.6, 2))

    def draw(self, f, t, left):
        x, y = self.s['at']; return blend(f, self.sp, x - self.ink[0], y, 1, 0, min(1, t / 0.1), anchor=(0, 1))


@comp('title3')
class Title3(Base):
    """Hook title: handwritten lead (Caveat), heavy white word, heavy yellow word. Letters fade on left to right, 0.35 s in all.
    Put behind the heads when a matte is there."""

    def build(self, s):
        self.behind = s.get('behind', True); self.L = []; y = s.get('y', 377); cx = s.get('x', 790)
        rows = [('hand', s.get('lead', ''), s.get('lead_size', 78), '#FFFFFF', 0, -170, 58), ('heavy', s.get('a', ''), s.get('size', 155), '#FFFFFF', -0.03, 0, 196), ('heavy', s.get('b', ''), s.get('size', 155), s.get('accent', '#FCFF0A'), -0.03, 0, 328)]
        n = sum(len(r[1]) for r in rows); k = 0
        for role, txt, size, col, tr, dx, dy in rows:
            if not txt:
                continue
            m, b, base = T.text_mask(txt, role, size, tr); f = T.font(role, size, txt); runs, w = T.advances(txt, f, tr * size); x0 = cx + dx - w / 2
            if role == 'hand':
                self.L.append((T.line(txt, role, size, col, tr, shade=(8, 0.25, 2)), x0, y + dy, 0.0, 0.18))
                continue
            for x, ch in runs:
                if ch != ' ':
                    self.L.append((T.line(ch, role, size, col, 0, shade=(8, 0.25, 3)), x0 + x + size * 0.03, y + dy, 0.13 + 0.026 * k, 0.12))
                k += 1

    def draw(self, f, t, left):
        for (sp, ink, base), x, y, t0, d in self.L:
            p = E.lin((t - t0) / d)
            if p > 0:
                blend(f, sp, x - ink[0], y, 1, 0, p, (int(10 * (1 - p)), 0), anchor=(0, base / sp.shape[0]))
        return f


@comp('quote')
class Quote(Base):
    """Source strip: white rounded bar with the exact sentence; the key words get the inverted highlight."""

    def build(self, s):
        w = s.get('w', 918); size = s.get('size', 26); lh = size * 1.62; n = len(T.wrap(s['text'], 'ui', size, w - 60, wght=450)); h = lh * n + 34
        self.sp, m = T.box(w, h, 32, '#FFFFFF', drop=(22, 0.3, 8)); _, L = T.flow(self.sp, s['text'], m + 28, m + 17 + lh * 0.70, w - 56, 'ui', size, '#1C1C1E', lh, s.get('hot', ''), wght=450); self.h, self.w = h, w; self.marks = [(x - m, y - m, a, b) for x, y, a, b in L]

    def draw(self, f, t, left):
        x, y = self.s['at']; pop_in(f, self.sp, x, y, t, left)
        if t > 0.36:
            Mark({'lines': [[x - self.w / 2 + a, y - self.h / 2 + b, c, d] for a, b, c, d in self.marks], 'mode': 'invert', 'dur': self.s.get('dur', 0.9)}, self.ctx).draw(f, t - 0.36, left) if self.marks else None
        return f


@comp('label')
class Label(Base):
    """Plain line of type anywhere. enter: cut | fade | rise | type."""

    def build(self, s):
        self.sp, self.ink, self.base = T.line(s['text'], s.get('role', 'uibold'), s.get('size', 54), s.get('color', '#FFFFFF'), s.get('track', -0.02), s.get('wght'), tuple(s['shade']) if s.get('shade') else None)
        self.behind = s.get('behind', False)

    def draw(self, f, t, left):
        s = self.s; x, y = s['at']; e = s.get('enter', 'cut'); al = dy = 0
        ax = {'l': self.ink[0] / self.sp.shape[1], 'm': 0.5, 'r': self.ink[2] / self.sp.shape[1]}[str(s.get('align', 'm'))[0].replace('c', 'm')]
        al = 1.0 if e == 'cut' else min(1.0, t / 0.2); dy = 34 * (1 - E.out5(t / 0.5)) if e == 'rise' else 0
        if s.get('fade_out') and left < s['fade_out']:
            al *= left / s['fade_out']
        return blend(f, self.sp, x, y + dy, 1, 0, al, anchor=(ax, self.base / self.sp.shape[0]))
