"""Text and shape sprites. A sprite is a premultiplied BGRA uint8 image that the compositor can scale, turn and blur."""
import functools
import json
import math
import os
import re

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.normpath(os.path.join(HERE, '..', '..', 'assets', 'fonts'))

# role -> (file, axes). Swap a brand's own fonts in here or pass "font": "path.ttf" in the edit file.
ROLES = {
    'caption': ('Montserrat.ttf', {'wght': 600}),
    'caption2': ('Figtree.ttf', {'wght': 500}),
    'light': ('Figtree.ttf', {'wght': 300}),
    'serif': ('Gelasio-Italic.ttf', {'wght': 500}),
    'heavy': ('Montserrat.ttf', {'wght': 800}),
    'hand': ('Caveat.ttf', {'wght': 600}),
    'ui': ('Inter-Variable.ttf', {'wght': 500}),
    'uibold': ('Inter-Variable.ttf', {'wght': 700}),
    'mono': ('JetBrainsMono-Variable.ttf', {'wght': 500}),
    'cond': ('Anton-Regular.ttf', {}),
    'elegant': ('InstrumentSerif-Italic.ttf', {}),
    'serif_up': ('InstrumentSerif-Regular.ttf', {}),
}
INDIC = re.compile('[\u0900-\u097f\u0a80-\u0aff]')
INDIC_FONT = {'guj': ('BalooBhai2-Variable.ttf', {'wght': 700}), 'dev': ('Hind-SemiBold.ttf', {})}


@functools.lru_cache(maxsize=512)
def _font(path, size, axes):
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    if axes:
        want = dict(axes); vals = []
        for a, tag in zip(f.get_variation_axes(), _axis_tags(path)):
            vals.append(min(max(want.get(tag, a['default']), a['minimum']), a['maximum']))
        f.set_variation_by_axes(vals)
    return f


@functools.lru_cache(maxsize=64)
def _axis_tags(path):
    from fontTools.ttLib import TTFont
    return [a.axisTag for a in TTFont(path, lazy=True)['fvar'].axes]


def resolve(role, text=''):
    if INDIC.search(text) and role not in ('ui', 'mono'):
        role = 'guj' if re.search('[\u0a80-\u0aff]', text) else 'dev'
        name, axes = INDIC_FONT[role]
    elif role in ROLES:
        name, axes = ROLES[role]
    else:
        name, axes = role, {}
    path = name if os.path.isabs(name) or os.path.exists(name) else os.path.join(FONTS, name)
    return path, axes


def font(role, size, text='', wght=None):
    path, axes = resolve(role, text)
    axes = dict(axes)
    if wght and axes:
        axes['wght'] = wght
    return _font(path, max(4, int(round(size))), tuple(sorted(axes.items())))


def _hex(c, a=1.0):
    if isinstance(c, (tuple, list)):
        return tuple(c) if len(c) == 4 else (*c, int(255 * a))
    c = c.lstrip('#')
    if len(c) == 3:
        c = ''.join(q * 2 for q in c)
    v = tuple(int(c[i:i + 2], 16) for i in range(0, len(c), 2))
    return v if len(v) == 4 else (*v, int(round(255 * a)))


rgba = _hex


def advances(txt, f, track):
    """x of every glyph run; tracking is applied between letters only for scripts without joining."""
    if INDIC.search(txt) or abs(track) < 1e-3:
        return [(0.0, txt)], f.getlength(txt)
    xs, x = [], 0.0
    for i, ch in enumerate(txt):
        xs.append((x, ch))
        nx = f.getlength(txt[i:i + 2]) - f.getlength(txt[i + 1:i + 2]) if i + 1 < len(txt) else f.getlength(ch)
        x += nx + (track if i + 1 < len(txt) else 0)
    return xs, x


def text_mask(txt, role, size, track=0.0, wght=None, pad=8):
    """8-bit coverage of one line, plus its ink box and baseline. track is in em."""
    f = font(role, size, txt, wght)
    runs, w = advances(txt, f, track * size)
    asc, desc = f.getmetrics()
    W, H = int(math.ceil(w)) + 2 * pad + int(size * 0.5), asc + desc + 2 * pad
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for x, ch in runs:
        d.text((pad + size * 0.15 + x, pad + asc), ch, font=f, fill=255, anchor='ls')
    a = np.asarray(im)
    ys, xs = np.where(a > 40)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if len(xs) else (0, 0, 1, 1)
    return a, box, pad + asc


def width(txt, role, size, track=0.0, wght=None):
    _, b, _ = text_mask(txt, role, size, track, wght)
    return b[2] - b[0]


def fit_size(txt, role, target_w, lo, hi, track=0.0, wght=None):
    """Font size whose ink width is target_w, kept between lo and hi."""
    w = width(txt, role, 100, track, wght)
    return float(min(hi, max(lo, 100.0 * target_w / max(1, w))))


def colorize(mask, color):
    r, g, b, a = _hex(color)
    al = cv2.multiply(mask, a / 255.0) if a < 255 else mask
    f = al.astype(np.uint16)
    return np.dstack([(f * b // 255).astype(np.uint8), (f * g // 255).astype(np.uint8), (f * r // 255).astype(np.uint8), al])


def over(dst, src, x, y):
    """src over dst, both premultiplied BGRA."""
    H, W = dst.shape[:2]; h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return dst
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]; d = dst[y0:y1, x0:x1]
    inv = cv2.merge([255 - s[:, :, 3]] * 4)
    dst[y0:y1, x0:x1] = cv2.add(s, cv2.multiply(d, inv, scale=1 / 255.0))
    return dst


def shadow(mask, blur, color='#000000', alpha=0.5, dx=0, dy=0):
    k = int(blur) * 2 + 1
    m = cv2.GaussianBlur(mask, (k, k), blur / 2.0)
    if dx or dy:
        m = cv2.warpAffine(m, np.float32([[1, 0, dx], [0, 1, dy]]), (m.shape[1], m.shape[0]))
    return colorize(m, _hex(color, alpha))


def line(txt, role, size, color='#FFFFFF', track=0.0, wght=None, shade=None, pad=8):
    """One line of text as a sprite cropped to its ink (plus room for the shadow). Returns (sprite, ink box inside it)."""
    m, b, base = text_mask(txt, role, size, track, wght, pad)
    room = 0 if not shade else int(shade[0] * 2 + max(abs(shade[2]) if len(shade) > 2 else 0, 0)) + 2
    y0, y1, x0, x1 = b[1] - room, b[3] + room, b[0] - room, b[2] + room
    M = cv2.copyMakeBorder(m, room, room, room, room, cv2.BORDER_CONSTANT, value=0)[y0 + room:y1 + room, x0 + room:x1 + room]
    sp = colorize(M, color)
    if shade:
        sh = shadow(M, shade[0], alpha=shade[1], dy=shade[2] if len(shade) > 2 else 0)
        sp = over(sh, sp, 0, 0)
    return sp, (room, room, room + b[2] - b[0], room + b[3] - b[1]), base - b[1] + room


# ---------- shapes (cairo) ----------
def surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(math.ceil(w)), int(math.ceil(h)))
    return s, cairo.Context(s)


def to_sprite(s):
    s.flush()
    return np.frombuffer(bytes(s.get_data()), np.uint8).reshape(s.get_height(), s.get_stride() // 4, 4)[:, :s.get_width()].copy()


def setc(c, color, a=None):
    r, g, b, al = _hex(color)
    c.set_source_rgba(r / 255, g / 255, b / 255, al / 255 if a is None else a)


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); p = math.pi
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -p / 2, 0); c.arc(x + w - r, y + h - r, r, 0, p / 2)
    c.arc(x + r, y + h - r, r, p / 2, p); c.arc(x + r, y + r, r, p, 1.5 * p); c.close_path()


def box(w, h, r, fill, stroke=None, sw=0, drop=None):
    """Rounded box sprite; drop = (blur, alpha, dy) adds a soft shadow. Returns (sprite, margin)."""
    m = int(drop[0] * 2 + abs(drop[2]) + 2) if drop else 0
    s, c = surface(w + 2 * m, h + 2 * m)
    rrect(c, m + sw / 2, m + sw / 2, w - sw, h - sw, r); setc(c, fill); c.fill_preserve()
    if stroke:
        setc(c, stroke); c.set_line_width(sw or 1); c.stroke()
    else:
        c.new_path()
    sp = to_sprite(s)
    if drop:
        ma = np.zeros((h_ := sp.shape[0], sp.shape[1]), np.uint8); r = int(round(min(r, w / 2, h / 2)))
        cv2.rectangle(ma, (m + r, m), (m + int(w) - r, m + int(h)), 255, -1); cv2.rectangle(ma, (m, m + r), (m + int(w), m + int(h) - r), 255, -1)
        for cx, cy in ((m + r, m + r), (m + int(w) - r, m + r), (m + r, m + int(h) - r), (m + int(w) - r, m + int(h) - r)):
            cv2.circle(ma, (int(cx), int(cy)), int(r), 255, -1)
        q = cv2.resize(ma, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        k = max(3, int(drop[0] / 2) | 1); q = cv2.GaussianBlur(q, (k * 2 + 1, k * 2 + 1), drop[0] / 8.0 + 0.1)
        q = cv2.resize(q, (sp.shape[1], h_), interpolation=cv2.INTER_LINEAR)
        q = cv2.warpAffine(q, np.float32([[1, 0, 0], [0, 1, drop[2]]]), (q.shape[1], q.shape[0]))
        sp = over(colorize(q, _hex('#000000', drop[1])), sp, 0, 0)
    return sp, m


def put_text(sp, txt, x, y, role, size, color, track=0.0, wght=None, anchor='ls'):
    """Draw a line on a sprite. anchor: l/m/r + s(baseline)/m(middle of cap height)."""
    m, b, base = text_mask(txt, role, size, track, wght)
    w = b[2] - b[0]
    X = x - b[0] if anchor[0] == 'l' else x - b[0] - w if anchor[0] == 'r' else x - b[0] - w / 2
    if anchor[1] == 'm':
        _, cb, cbase = text_mask('H', role, size, 0, wght); cap = cbase - cb[1]
        Y = y - base + cap / 2
    else:
        Y = y - base
    return over(sp, colorize(m, color), int(round(X)), int(round(Y)))


def wrap(txt, role, size, max_w, track=0.0, wght=None):
    out, cur = [], ''
    for w in txt.split():
        t = (cur + ' ' + w).strip()
        if cur and width(t, role, size, track, wght) > max_w:
            out.append(cur); cur = w
        else:
            cur = t
    return out + ([cur] if cur else [])


def flow(sp, txt, x, y, w, role, size, color, lh, hot='', track=0.0, wght=None):
    """Set a paragraph word by word from baseline y. Returns (last baseline, marks): one [x, y, w, h] box per line for the
    `hot` phrase, even when it breaks over two lines."""
    words, hw = txt.split(), hot.split(); clean = lambda q: re.sub(r'^\W+|\W+$', '', q).lower()
    at = next((i for i in range(len(words) - len(hw) + 1) if hw and [clean(v) for v in words[i:i + len(hw)]] == [clean(v) for v in hw]), None)
    f = font(role, size, txt, wght); gap = f.getlength(' ') + track * size; cx, marks = x, []
    for i, wd in enumerate(words):
        ww = advances(wd, f, track * size)[1]
        if cx > x and cx + ww > x + w: cx = x; y += lh
        put_text(sp, wd, cx, y, role, size, color, track, wght)
        if at is not None and at <= i < at + len(hw):
            if marks and marks[-1][3] == y: marks[-1][2] = cx + ww
            else: marks.append([cx, 0, cx + ww, y])
        cx += ww + gap
    pad = size * 0.14; return y, [[a - pad, yy - size * 0.98, b - a + 2 * pad, size * 1.30] for a, _, b, yy in marks]
