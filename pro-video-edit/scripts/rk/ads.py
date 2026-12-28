"""Product-film scenes. Timing, sizes and tints were read frame by frame off three launch films (see 05-product-launch-ads).
They copy the grammar only: bring your own product pictures, words, logo and colours."""
import math

import cv2
import numpy as np

from . import ease as E
from . import text as T
from .comp import blend, zoomed
from .comps import load_rgba, rounded, with_drop
from .scenes import Scene, bgr, scene

# text gradients seen on the white cards, left to right; build your own from two or three of the product's colours
TINTS = {
    'violet': ['#4E3F8E', '#7156A4', '#9C73BA'], 'blue': ['#274781', '#4D699F', '#697FB3'], 'green': ['#37623E', '#497947', '#58884B'],
    'lineup': ['#9F72BC', '#8B7EB3', '#7A8BB9', '#749784', '#6E9E5B'], 'sky': ['#189EEB', '#59B6EF'], 'ink': ['#000000', '#000000'],
}


def ramp(stops, n):
    c = np.array([bgr(s) for s in stops], np.float32); x = np.linspace(0, len(stops) - 1, n); i = np.minimum(x.astype(int), len(stops) - 2); f = (x - i)[:, None]
    return c[i] * (1 - f) + c[i + 1] * f


def tint_mask(mask, stops):
    """Fill a coverage mask with a left-to-right gradient."""
    h, w = mask.shape; col = np.repeat(ramp(stops, w)[None], h, 0).astype(np.uint8); m = cv2.merge([mask] * 3)
    return np.dstack([cv2.multiply(col, m, scale=1 / 255.0), mask])


@scene('word')
class Word(Scene):
    """One idea per card, on near-white. Measured moves:
    settle  whole line lands from 186 % with a 0.11 s time constant, then keeps shrinking 0.4 % a second
    words   words rise 14 px into place 0.07 s apart, grey to black; the *starred* part takes the tint
    unfold  letters open from a flat line in 0.15 s
    step    white on black, the word jumps to 1.6x and 3.4x on the beat, 7 frames each, no easing at all
    Headline 12 % of the short side, sentence 8 %. On a tall frame the line wraps and is fitted to 84 % of the width."""

    def build(self, s):
        W, H = self.w, self.h; self.bg = bgr(s.get('bg', '#F6F5F8')); short = min(W, H); self.dark = sum(self.bg) < 300; ink = s.get('ink', '#FFFFFF' if self.dark else '#000000'); size = s.get('size') or short * (0.12 if len(s['text']) <= 24 else 0.082)
        role = s.get('role', 'uibold'); wg = s.get('wght', 600); tr = s.get('track', -0.03); maxw = W * 0.84; stops = s.get('tint', 'violet'); stops = TINTS.get(stops, stops) if isinstance(stops, str) else stops
        raw = s['text']; allhot = '*' not in raw and s.get('tint') is not None; toks = []; hot = False
        for w in raw.split():
            if w.startswith('*'): hot = True
            c = w.strip('*'); toks.append((c, hot or allhot))
            if w.endswith('*'): hot = False
        longest = max(T.width(c, role, 100, tr, wg) for c, _ in toks); size = min(size, 100 * maxw / longest)
        while True:  # wrap: every break is tried, the evenest one that leaves the tinted phrase whole wins
            sp = size * 0.30; ws = [T.width(c, role, size, tr, wg) for c, _ in toks]; n = len(toks); best = None
            for cut in range(1 << min(n - 1, 10)):
                br = [0] + [i + 1 for i in range(n - 1) if i < 10 and cut >> i & 1] + [n]; lw = [sum(ws[a:b]) + sp * (b - a - 1) for a, b in zip(br, br[1:])]
                if max(lw) > maxw or len(lw) > s.get('max_lines', 3): continue
                split = sum(1 for i in br[1:-1] if toks[i][1] and toks[i - 1][1]); cost = len(lw) * maxw * 0.9 + max(lw) - min(lw) + split * maxw * 0.8
                if best is None or cost < best[0]: best = (cost, br)
            if best or size < 40: break
            size *= 0.93
        br = best[1] if best else [0, n]; lines = []
        for a, b in zip(br, br[1:]):
            x, cur = 0, []
            for i in range(a, b): cur.append((toks[i][0], toks[i][1], x, ws[i])); x += ws[i] + sp
            lines.append((cur, x - sp))
        lh = size * 1.12; y0 = s.get('y', H / 2) - lh * (len(lines) - 1) / 2 + size * 0.36; self.items = []; k = 0; tot = {}
        self.steps = s.get('steps', [1.0, 1.61, 3.36]); self.os = os_ = max(self.steps) if s.get('move') == 'step' else 1.0
        for li, (l, lw) in enumerate(lines):
            hx0 = min([x for c, h, x, w in l if h] or [0]); hx1 = max([x + w for c, h, x, w in l if h] or [1])
            for c, h, x, w in l:
                m, b, base = T.text_mask(c, role, size * os_, tr, wg); m = m[:, b[0]:b[2]]
                if h:
                    R = ramp(stops, 400); a = int(399 * (x - hx0) / max(1, hx1 - hx0)); z = int(399 * (x + w - hx0) / max(1, hx1 - hx0)); seg = R[a:max(a + 2, z)]; st = ['#%02X%02X%02X' % (int(q[2]), int(q[1]), int(q[0])) for q in seg[np.linspace(0, len(seg) - 1, 5).astype(int)]]; sp_ = tint_mask(m, st)
                else: sp_ = T.colorize(m, ink)
                self.items.append((sp_, W / 2 - lw / 2 + x, y0 + li * lh, base, k)); k += 1
        self.size = size; self.move = s.get('move', 'settle'); self.cx, self.cy = W / 2, s.get('y', H / 2)

    def frame(self, t):
        f = np.empty((self.h, self.w, 3), np.uint8); f[:] = self.bg; s = self.s
        if s.get('src') is not None: f = self.under(t)
        drift = 1 - 0.004 * t
        if self.move == 'settle': z = (1 + 0.86 * math.exp(-t / 0.11)) * drift
        elif self.move == 'step': z = self.steps[min(len(self.steps) - 1, int(t / s.get('beat', 7 / 30) + 1e-6))]  # hard jumps in size, one per half beat
        else: z = drift
        for sp, x, y, base, k in self.items:
            al, dy, sy = 1.0, 0.0, 1.0
            if self.move == 'words':
                p = E.out3((t - 0.07 * k) / 0.17); al = min(1, p * 1.1); dy = self.size * 0.11 * (1 - p)
            elif self.move == 'unfold':
                p = E.out3((t - 0.03 * (k // 2)) / 0.15); sy = max(0.04, p); al = min(1, p * 2)
            if al <= 0: continue
            X = self.cx + (x - self.cx) * z; Y = self.cy + (y - self.cy) * z + dy
            blend(f, sp, X, Y, (z / self.os, z * sy / self.os), 0, al, anchor=(0, base / sp.shape[0]))
        return f

    def under(self, t):  # white line over a full-bleed clip still
        if not hasattr(self, 'im'):
            im = cv2.imread(self.s['src']); k = max(self.w / im.shape[1], self.h / im.shape[0]) * 1.08; self.im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        return zoomed(self.im, 1.08 - 0.02 * t, self.w, self.h)


@scene('product')
class Product(Scene):
    """The object on its own ground. The camera is already moving when the cut lands: it falls back from a macro view and
    slows over 0.9 s, then never quite stops."""

    def build(self, s):
        self.o = load_rgba(s['src'], w=int(self.w * s.get('pw', 0.62)) if not s.get('ph') else None, h=int(self.h * s['ph']) if s.get('ph') else None); big = s.get('from', 2.6)
        self.hi = load_rgba(s['src'], w=min(3200, int(self.o.shape[1] * min(2.0, big)))) if big > 1.3 else self.o
        g = s.get('bg', '#F6F5F8'); c = [g, g] if isinstance(g, str) else g; r = np.array([bgr(x) for x in c], np.float32); y = np.linspace(0, 1, self.h)[:, None]; self.bg = np.repeat((r[0] * (1 - y) + r[1] * y)[:, None], self.w, 1).astype(np.uint8)
        if s.get('floor', True):  # contact shadow, soft and close to the object
            w, h = int(self.o.shape[1] * 1.02), int(self.o.shape[1] * 0.12); m = np.zeros((h * 3, w + 2 * h), np.uint8); cv2.ellipse(m, (m.shape[1] // 2, m.shape[0] // 2), (w // 2, h // 2), 0, 0, 360, 255, -1); k = h | 1; self.sh = T.colorize(cv2.GaussianBlur(m, (k, k), h / 3), T.rgba('#000000', s.get('shadow', 0.28)))
        self.logo = None

    def frame(self, t):
        s = self.s; f = self.bg.copy(); a = s.get('from', 2.6); d = s.get('dur', 0.9); z = (1 + (a - 1) * math.exp(-t / (d / 4.2))) * (1 - 0.012 * t); fx, fy = s.get('focus', (0.32, 0.24)); p = math.exp(-t / (d / 4.2)); x, y = s.get('x', self.w / 2), s.get('y', self.h * 0.52)
        X = x + self.o.shape[1] * (0.5 - fx) * (z - 1) * p * 1.2; Y = y + self.o.shape[0] * (0.5 - fy) * (z - 1) * p * 1.2; an = s.get('angle', 0) + s.get('turn', 0) * p + s.get('spin', 0) * t
        if s.get('floor', True): blend(f, self.sh, X, Y + self.o.shape[0] * z * 0.5, z, 0, 1 - p)
        q = self.hi if z > 1.25 and self.hi is not self.o else self.o; blend(f, q, X, Y, z * self.o.shape[1] / q.shape[1], an)
        if s.get('title'):
            u = E.out3((t - 0.35) / 0.35); yy = s.get('title_y', self.h * 0.14)
            if s.get('kicker'): self.text(f, s['kicker'], self.w / 2, yy - s.get('size', 110) * 0.95 + 16 * (1 - u), s.get('role', 'caption2'), s.get('size', 110) / 2.4, s.get('ink', '#111111'), u, -0.01, 600, 'ms')
            self.text(f, s['title'], self.w / 2, yy + 16 * (1 - u), s.get('role', 'caption2'), T.fit_size(s['title'], s.get('role', 'caption2'), self.w * 0.80, 40, s.get('size', 110), -0.02, 600), s.get('ink', '#111111'), u, -0.02, 600, 'ms')
        return f


@scene('lineup')
class Lineup(Scene):
    """Every colour of the product, fanned from one corner like a hand of cards."""

    def build(self, s):
        self.o = [load_rgba(p, w=int(self.w * s.get('pw', 0.56))) for p in s['srcs']]; self.bg = np.full((self.h, self.w, 3), bgr(s.get('bg', '#F6F5F8')), np.uint8)

    def frame(self, t):
        f = self.bg.copy(); n = len(self.o); p = E.out5(t / 0.75)
        for i, o in enumerate(self.o): blend(f, o, self.w * 0.5, self.h * 0.52, (1.35 - 0.35 * p) * (1 - 0.008 * t), self.s.get('angle', -14) + (i - (n - 1)) * -self.s.get('spread', 13) * p, 1, anchor=(0.5, 0.62))
        return f


@scene('set')
class Set_(Scene):
    """One-colour set: wall, floor, curve and light all in the product's hue, a few solids to stand it on. Black type, one to three words."""

    def build(self, s):
        W, H = self.w, self.h; hue = s['color']; c = np.array(bgr(hue), np.float32); y = np.linspace(0, 1, H)[:, None].astype(np.float32); hz = s.get('horizon', 0.70); lift = lambda k: np.clip(c * k + (255 - c) * max(0, k - 1) * 0.9, 0, 255)
        wall = lift(1.05) * (1 - y) + lift(0.97) * y; floor = lift(1.10); m = 1 / (1 + np.exp(-(y - hz) * 42)); col = wall * (1 - m) + floor * m; im = np.repeat(col[:, None], W, 1)
        xx, yy = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32)); L = np.exp(-(((xx - 0.30) / 0.60) ** 2 + ((yy - 0.22) / 0.42) ** 2))[..., None]; im = im + (255 - im) * L * 0.30 - im * (((xx - 0.5) ** 2 + (yy - 0.5) ** 2)[..., None]) * 0.18; self.bg = np.clip(im, 0, 255).astype(np.uint8)
        base = np.dstack([self.bg, np.full((H, W), 255, np.uint8)])
        for q in s.get('solids', [['disc', 0.5, 0.80, 0.34]]): self.solid(base, q, lift)
        self.bg = base[:, :, :3].copy(); self.o = load_rgba(s['src'], h=int(H * s.get('ph', 0.44))) if s.get('src') else None

    def solid(self, im, q, lift):
        W, H = self.w, self.h; k, x, y, r = q; X, Y, R = x * W, y * H, r * W; hx = lambda v: '#%02X%02X%02X' % (int(v[2]), int(v[1]), int(v[0])); su, c = T.surface(W, H)
        import cairocffi as cairo
        def fill(a, b, x0, x1):
            g = cairo.LinearGradient(x0, 0, x1, 0); ca, cb = T.rgba(hx(a)), T.rgba(hx(b)); g.add_color_stop_rgb(0, *[v / 255 for v in ca[:3]]); g.add_color_stop_rgb(1, *[v / 255 for v in cb[:3]]); c.set_source(g); c.fill()
        if k == 'disc':
            h = R * 0.28; c.save(); c.translate(X, Y + h); c.scale(R, R * 0.24); c.arc(0, 0, 1, 0, 7); c.restore(); fill(lift(1.02), lift(0.80), X - R, X + R); c.rectangle(X - R, Y, 2 * R, h); fill(lift(1.02), lift(0.80), X - R, X + R); c.save(); c.translate(X, Y); c.scale(R, R * 0.24); c.arc(0, 0, 1, 0, 7); c.restore(); fill(lift(1.28), lift(1.12), X - R, X + R)
        elif k == 'ball':
            g = cairo.RadialGradient(X - R * .35, Y - R * .4, R * .08, X, Y, R); [g.add_color_stop_rgb(p, *[v / 255 for v in T.rgba(hx(lift(b)))[:3]]) for p, b in ((0, 1.45), (0.5, 1.06), (1, 0.72))]; c.arc(X, Y, R, 0, 7); c.set_source(g); c.fill()
        elif k == 'arch':
            c.rectangle(X - R, Y - R * 1.6, 2 * R, R * 1.6); c.arc(X, Y - R * 1.6, R, math.pi, 0); fill(lift(1.16), lift(0.90), X - R, X + R)
        sp = T.to_sprite(su); a = sp[:, :, 3]; q4 = cv2.resize(a, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA); b = cv2.GaussianBlur(q4, (0, 0), W * 0.008); b = cv2.warpAffine(cv2.resize(b, (W, H)), np.float32([[1, 0, W * 0.02], [0, 1, H * 0.012]]), (W, H)); T.over(im, T.colorize(b, T.rgba(hx(lift(0.45)), 0.42)), 0, 0); T.over(im, sp, 0, 0)

    def frame(self, t):
        s = self.s; z = 1.06 - 0.02 * E.out3(t / 0.6) - 0.006 * t; f = zoomed(self.bg, z, self.w, self.h, 0.5, 0.6)
        if self.o is not None:
            p = E.pop(t); y = s.get('y', 0.80) * self.h + math.sin(t * 1.7) * s.get('float', 0); blend(f, self.o, s.get('x', 0.5) * self.w, y, 0.86 + 0.14 * p, s.get('angle', 0) + s.get('spin', 0) * t, min(1, t / 0.06), anchor=(0.5, 1.0))
        if s.get('text'):
            sz = T.fit_size(s['text'], 'caption2', self.w * s.get('tw', 0.62), 40, min(self.w, self.h) * 0.13, -0.02, 700); self.text(f, s['text'], self.w / 2, s.get('text_y', 0.20) * self.h, 'caption2', sz, s.get('ink', '#000000'), min(1, t / 0.08), -0.02, 700, 'ms')
        return f


@scene('endcard')
class EndCard(Scene):
    """Last card: mark, name, one line. Mark first, name 0.25 s later, nothing else moves. Hold at least 2.5 s."""

    def build(self, s):
        self.bg = np.full((self.h, self.w, 3), bgr(s.get('bg', '#F6F5F8')), np.uint8); self.o = load_rgba(s['logo'], w=int(self.w * s.get('lw', 0.16))) if s.get('logo') else None

    def frame(self, t):
        s = self.s; f = self.bg.copy(); ink = s.get('ink', '#000000'); y = self.h * 0.47
        if self.o is not None: blend(f, self.o, self.w / 2, y - self.o.shape[0] * 0.55, 1.10 - 0.10 * E.out5(t / 0.6), 0, min(1, t / 0.2))
        if s.get('name'): self.text(f, s['name'], self.w / 2, y + 120, s.get('role', 'uibold'), T.fit_size(s['name'], s.get('role', 'uibold'), self.w * 0.66, 40, 96, -0.03, 600), ink, E.lin((t - 0.25) / 0.25), -0.03, 600, 'ms')
        if s.get('line'): self.text(f, s['line'], self.w / 2, y + 200, 'ui', 38, ink, 0.72 * E.lin((t - 0.45) / 0.3), -0.01, 500, 'ms')
        return f
