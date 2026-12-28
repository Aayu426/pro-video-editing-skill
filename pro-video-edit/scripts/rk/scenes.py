"""Generated pictures for the top panel or the full frame: the cards the reference reels build instead of using stock.
Every scene is a function (ctx-free) that returns an object with frame(t) -> BGR of the asked size."""
import math

import cv2
import numpy as np

from . import ease as E
from . import text as T
from .comp import blend, zoomed
from .comps import load_rgba, rounded, with_drop, Mark, pop_in

REG = {}


def scene(n):
    def f(c):
        REG[n] = c; return c
    return f


def bgr(c):
    r, g, b, _ = T.rgba(c); return (b, g, r)


def radial(w, h, cx, cy, rx, ry, color, a):
    """Soft glow as a float layer, computed small and enlarged."""
    y, x = np.mgrid[0:h // 8 + 1, 0:w // 8 + 1].astype(np.float32); x = x * 8 / w; y = y * 8 / h
    g = np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)) * a
    c = np.array(bgr(color), np.float32); return cv2.resize((g[..., None] * c), (w, h), interpolation=cv2.INTER_CUBIC)


def tech_bg(w, h, base='#0D0E13', glow='#5A2A16', grid=164, glow_at=(1.0, 0.0)):
    """Measured look: near-black with a 164 px hairline grid and one warm glow in a corner."""
    f = np.zeros((h, w, 3), np.float32); f[:] = bgr(base)
    f += radial(w, h, glow_at[0], glow_at[1], 0.55, 0.62, glow, 0.55)
    f = np.clip(f, 0, 255).astype(np.uint8)
    if grid:
        o = f.copy()
        for x in range(14, w, grid): cv2.line(o, (x, 0), (x, h), (46, 44, 42), 1)
        for y in range(20, h, grid): cv2.line(o, (0, y), (w, y), (46, 44, 42), 1)
        f = cv2.addWeighted(o, 0.55, f, 0.45, 0)
    return f


def look_bg(w, h, s):
    """The tech card ground; `base` and `glow` give it brighter colours (e.g. indigo with a pink glow) for happy or launch reels."""
    return tech_bg(w, h, s.get('base', '#0D0E13'), s.get('glow', '#5A2A16'))


class Scene:
    def __init__(self, w, h, s):
        self.w, self.h, self.s = w, h, s; self.build(s)

    def build(self, s): ...

    def text(self, f, txt, x, y, role, size, color, a=1.0, track=0.0, wght=None, anchor='ls'):
        k = (txt, role, round(size, 1), color, track, wght, anchor)
        if not hasattr(self, '_tc'): self._tc = {}
        if k not in self._tc: self._tc[k] = T.line(txt, role, size, color, track, wght)
        sp, ink, base = self._tc[k]; ax = {'l': 0, 'm': 0.5, 'r': 1}[anchor[0]]
        return blend(f, sp, round(x), round(y), 1, 0, a, anchor=(ax, base / sp.shape[0]))


@scene('counter')
class Counter(Scene):
    """Kicker, big number that counts, one line under it, live waveform. 80 px margins, number 210 px."""

    def build(self, s):
        self.bg = look_bg(self.w, self.h, s); r = np.random.default_rng(3); n = 120; self.wave = r.uniform(0.25, 1, n) * np.where(np.arange(n) % 2, 1, -1)

    def frame(self, t):
        s = self.s; f = self.bg.copy(); a, b = s.get('from', 0), s['to']; d = s.get('dur', 1.0); v = a + (b - a) * E.lin(t / d); y0 = s.get('y', self.h * 0.42)
        if s.get('kicker'): self.text(f, s['kicker'].upper(), 80, y0 - 250, 'ui', 25, s.get('accent', '#E0743C'), min(1, t / 0.15), 0.12, 600)
        q = f'{v:,.{s.get("dec", 0)}f}'; self.text(f, s.get('pre', '') + q + s.get('post', ''), 74, y0, 'uibold', s.get('size', 208), '#F7F8FC', 1, -0.045)
        if s.get('line') and t > 0.12: self.text(f, s['line'], 80, y0 + 66, 'uibold', 53, '#F2F3F6', min(1, (t - 0.12) / 0.12), -0.02, 600)
        if s.get('wave', True):
            y = y0 + 290; n = len(self.wave); xs = np.linspace(80, self.w - 80, n); k = int(min(n, max(2, n * t / 0.8))); amp = 16 + 26 * np.linspace(0, 1, n) ** 2; ys = y + self.wave * amp * (0.8 + 0.2 * np.sin(np.arange(n) * 0.5 + t * 20))
            cv2.polylines(f, [np.round(np.stack([xs[:k], ys[:k]], 1) * 16).astype(np.int32)], False, (245, 245, 245), 3, cv2.LINE_AA, 4)
            for i in range(3, k, 6): cv2.circle(f, (int(xs[i]), int(ys[i])), 4, bgr(s.get('accent', '#E0743C')), -1, cv2.LINE_AA)
        return f


@scene('article')
class Article(Scene):
    """A page re-set cleanly: site bar, headline, body, and the sentence that matters selected word by word."""

    def build(self, s):
        dark = s.get('dark', False); W, H = self.w, self.h; ink = '#F2F2F2' if dark else '#141414'; self.pg = np.zeros((H, W, 3), np.uint8); self.pg[:] = bgr('#121214' if dark else '#FFFFFF')
        c = np.dstack([self.pg, np.full((H, W), 255, np.uint8)]); x = 96; w = W - 2 * x; y = s.get('y', H * 0.30)
        if s.get('site'): T.put_text(c, s['site'], W / 2, y - 60, 'heavy', 32, s.get('brand', ink), -0.02, 600, 'ms'); cv2.line(c, (x, int(y - 34)), (W - x, int(y - 34)), (225, 225, 225, 255) if not dark else (60, 60, 60, 255), 1)
        y += 32
        for l in T.wrap(s['title'], 'uibold', 52, w, -0.025): T.put_text(c, l, x, y + 28, 'uibold', 52, ink, -0.025); y += 62
        if s.get('meta'): T.put_text(c, s['meta'].upper(), x, y + 14, 'uibold', 16, '#8A8A8A', 0.03); y += 36
        y, self.L = T.flow(c, s.get('body', ''), x, y + 26, w, 'ui', 27, '#D6D6D6' if dark else '#3A3A3A', 41, s.get('hot', ''), wght=400); self.pg = c[:, :, :3].copy()

    def frame(self, t):
        f = self.pg.copy(); t0 = self.s.get('mark_at', 0.45)
        if self.L and t > t0: Mark({'lines': self.L, 'mode': 'invert', 'dur': self.s.get('mark_dur', sum(l[2] for l in self.L) / 760)}, None).draw(f, t - t0, 9)
        z = 1 + self.s.get('zoom', 0.012) * t
        return zoomed(f, z, self.w, self.h, 0.5, 0.45) if z != 1 else f


@scene('phone')
class Phone(Scene):
    """A phone holding a screenshot, on the tech background or a colour; tilt and float are optional."""

    def build(self, s):
        self.bg = look_bg(self.w, self.h, s) if s.get('bg', 'tech') == 'tech' else np.full((self.h, self.w, 3), bgr(s['bg']), np.uint8)
        ph = s.get('ph', self.h * (0.60 if s.get('title') else 0.82)); pw = ph * 0.487; r = pw * 0.135; b = pw * 0.028
        sp, m = T.box(pw, ph, r, '#0A0A0C', '#4A4B50', 3, drop=(34, 0.5, 18)); scr = load_rgba(s['src'], w=int(pw - 2 * b)); hh = int(ph - 2 * b); scr = scr[:hh]
        if scr.shape[0] < hh: scr = cv2.copyMakeBorder(scr, 0, hh - scr.shape[0], 0, 0, cv2.BORDER_REPLICATE)
        T.over(sp, rounded(scr, r - b), int(m + b), int(m + b)); isl, _ = T.box(pw * 0.29, pw * 0.082, pw * 0.041, '#000000'); T.over(sp, isl, int(m + pw / 2 - isl.shape[1] / 2), int(m + b + pw * 0.028)); self.sp = sp

    def frame(self, t):
        s = self.s; f = self.bg.copy(); p = E.out5(t / 0.5); fl = math.sin(t * 1.5) * 5
        blend(f, self.sp, s.get('x', self.w / 2), s.get('y', self.h * (0.645 if s.get('title') else 0.53)) + 130 * (1 - p) + fl, 1 + 0.01 * t, s.get('angle', 0) * p, min(1, t / 0.12))
        if s.get('title'): self.text(f, s['title'], 80, 262, 'uibold', 54, '#F7F8FC', min(1, t / 0.15), -0.025)
        if s.get('kicker'): self.text(f, s['kicker'].upper(), 80, 196, 'ui', 25, '#E0743C', min(1, t / 0.15), 0.12, 600)
        return f


@scene('year')
class Year(Scene):
    """Date or price on white with one object under it (the '1977' card)."""

    def build(self, s):
        self.o = with_drop(load_rgba(s['src'], w=s.get('ow', int(self.w * 0.6))), 26, 0.25, 14) if s.get('src') else None

    def frame(self, t):
        s = self.s; f = np.full((self.h, self.w, 3), bgr(s.get('bg', '#F7F6F2')), np.uint8); x0 = self.w / 2
        for i in range(-22, 23): cv2.line(f, (int(x0 + i * 16 - (t * 40) % 16), 56), (int(x0 + i * 16 - (t * 40) % 16), 78 if i % 5 else 86), (188, 188, 188), 1, cv2.LINE_AA)
        cv2.rectangle(f, (int(x0 - 3), 44), (int(x0 + 3), 86), bgr('#E4572E'), -1)
        self.text(f, str(s['text']), x0, 300, 'cond', s.get('size', 210), s.get('color', '#18202E'), 1, 0, anchor='ms')
        if self.o is not None: blend(f, self.o, x0, self.h * 0.66, 0.9 + 0.1 * E.out5(t / 0.5) + 0.01 * t, 0, min(1, t / 0.1))
        return f


@scene('compare')
class Compare(Scene):
    """Two or three labelled bars that grow; the winner is in the accent colour. Values come from the edit file."""

    def frame(self, t):
        s = self.s; f = look_bg(self.w, self.h, s) if not hasattr(self, 'bg') else self.bg.copy(); self.bg = f.copy() if not hasattr(self, 'bg') else self.bg; rows = s['rows']; top = max(abs(r['v']) for r in rows); y = self.h * 0.30; W = self.w - 160
        if s.get('title'): self.text(f, s['title'], 80, y - 90, 'uibold', 50, '#F7F8FC', 1, -0.025)
        for i, r in enumerate(rows):
            p = E.out5((t - 0.12 * i) / 0.7); yy = y + i * 172; w = max(8, W * abs(r['v']) / top * p); col = s.get('accent', '#C9FF0D') if r.get('win') else '#3A3D47'
            sp, m = T.box(max(16, w), 76, 14, col); blend(f, sp, 80 - m, yy - m, anchor=(0, 0)); self.text(f, r['name'], 80, yy - 18, 'ui', 30, '#C9CCD6', 1, 0, 500)
            self.text(f, r.get('show', f"{r['v'] * p:,.0f}"), min(80 + w + 18, self.w - 80) if w < W * 0.8 else 80 + w - 20, yy + 50, 'uibold', 38, '#F7F8FC' if w < W * 0.8 or not r.get('win') else '#0C0E12', 1, -0.02, anchor='ls' if w < W * 0.8 else 'rs')
        if s.get('source'): self.text(f, 'Source: ' + s['source'], 80, self.h - 110, 'ui', 22, '#8B8F9C')
        return f


@scene('need')
class Need(Scene):
    """Placeholder for a picture that has not been found yet. Drafts show it; a final render refuses it."""

    def build(self, s):
        c = np.zeros((self.h, self.w, 4), np.uint8); c[:] = (58, 52, 50, 255); [cv2.line(c, (x, 0), (x - self.h, self.h), (66, 60, 58, 255), 18) for x in range(0, self.w + self.h, 90)]
        T.put_text(c, 'PICTURE NEEDED', self.w / 2, self.h / 2 - 60, 'mono', 34, '#FFD24A', 0.06, 700, 'ms'); y = self.h / 2 + 10
        for l in T.wrap(s.get('need', ''), 'uibold', 44, self.w * 0.8): T.put_text(c, l, self.w / 2, y, 'uibold', 44, '#FFFFFF', -0.02, anchor='ms'); y += 56
        self.im = c[:, :, :3].copy()

    def frame(self, t): return self.im.copy()
