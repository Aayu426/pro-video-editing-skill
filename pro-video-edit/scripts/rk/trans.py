"""Transitions. In the reference reels nine changes out of ten are plain cuts; these are for chapter breaks and the hook."""
import cv2
import numpy as np

from . import ease as E
from .comp import zoomed

# measured: red at 0.06 s, orange at 0.13, red again at 0.27, clean by 0.46; the picture changes at 0.23
LEAK_T, LEAK_CUT = 0.46, 0.23


def _screen(a, b):
    return 255 - cv2.multiply(255 - a, 255 - b, scale=1 / 255.0)


_grid = {}


def leak(frame, t, seed=0, strength=1.0):
    """Light leak over a frame, t seconds since it began."""
    if t <= 0 or t >= LEAK_T:
        return frame
    H, W = frame.shape[:2]; h, w = H // 24, W // 24
    if (h, w) not in _grid:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32); _grid[(h, w)] = (x / w, y / h)
    X, Y = _grid[(h, w)]; u = t / LEAK_T
    env = np.interp(u, [0, 0.14, 0.32, 0.55, 0.8, 1.0], [0, 0.80, 1.0, 0.85, 0.32, 0.0]) * strength
    s = 1 if seed % 2 == 0 else -1
    cx, cy = (0.5 + s * (0.55 - 1.0 * u)), 1.05 - 0.75 * u
    d = np.exp(-(((X - cx) / 0.75) ** 2 + ((Y - cy) / 0.55) ** 2))
    hot = np.interp(u, [0, 0.12, 0.30, 0.50, 1], [0, 0.35, 1.0, 0.25, 0.0])
    red = np.array([46, 22, 214], np.float32); gold = np.array([70, 178, 236], np.float32)
    g = (d * hot)[..., None]; col = red * (1 - g) + gold * g
    base = (0.62 + 0.38 * d)[..., None] * env
    L = cv2.resize(np.clip(col * base, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
    solid = cv2.resize(np.clip(col * (0.80 + 0.25 * d)[..., None], 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
    m = 0.42 * float(env)  # part of the leak covers the picture, part only lights it
    return cv2.addWeighted(_screen(frame, L), 1 - m, solid, m, 0)


def mirror_in(frame, t, dur=0.20, z0=0.45, slide=0.10):
    """Incoming shot arrives small, tiled with its own mirror images, and grows to full size."""
    if t >= dur:
        return frame
    p = E.out3(max(0.0, t) / dur); z = z0 + (1 - z0) * p
    H, W = frame.shape[:2]
    out = zoomed(frame, z, W, H, dx=W * slide * (1 - p), border=cv2.BORDER_REFLECT_101)
    b = int(16 * (1 - p))
    return cv2.blur(out, (b * 2 + 1, 1)) if b > 0 else out


def pull_back(frame, t, dur=0.55, z0=3.0, fx=0.5, fy=0.35):
    """Camera falls back from a close-up to the whole scene (hook of the Muse reel). Needs a sharp source."""
    if t >= dur:
        return frame
    z = z0 ** (1 - E.push(max(0.0, t) / dur)); H, W = frame.shape[:2]
    return zoomed(frame, z, W, H, fx, fy)
