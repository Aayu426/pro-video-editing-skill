"""Timing curves. The ones marked measured were fitted to frame-by-frame positions read off the reference reels."""
import math
import numpy as np

_S = np.linspace(0, 1, 1025)


def bezier(x1, y1, x2, y2):
    X = 3 * (1 - _S) ** 2 * _S * x1 + 3 * (1 - _S) * _S * _S * x2 + _S ** 3
    Y = 3 * (1 - _S) ** 2 * _S * y1 + 3 * (1 - _S) * _S * _S * y2 + _S ** 3
    return lambda u: float(np.interp(min(1.0, max(0.0, u)), X, Y))


def spring(t, stiffness=640.0, damping=28.8):
    """Position of a unit spring let go at t=0 (t in seconds)."""
    if t <= 0:
        return 0.0
    w0 = math.sqrt(stiffness); z = damping / 2 / w0
    if z >= 1:
        return 1 - math.exp(-w0 * t) * (1 + w0 * t)
    wd = w0 * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w0 * t) * (math.cos(wd * t) + z * w0 / wd * math.sin(wd * t))


# measured: UI card pop, 11 % overshoot at 0.13 s, settled by 0.36 s
def pop(t):
    return spring(t, 640.0, 28.8)


# measured: top panel pushed up by the next one, 0.42 s
PUSH_T = 0.42
push = bezier(0.70, 0.0, 0.0, 1.0)

# measured: highlighter wipe, fast start and a long tail; time constant 0.26 s
HL_TAU = 0.263


def wipe(t, length=0.75):
    return 0.0 if t <= 0 else min(1.0, (1 - math.exp(-t / HL_TAU)) / (1 - math.exp(-length / HL_TAU)))


out3 = lambda u: 1 - (1 - min(1.0, max(0.0, u))) ** 3
out5 = lambda u: 1 - (1 - min(1.0, max(0.0, u))) ** 5
in3 = lambda u: min(1.0, max(0.0, u)) ** 3
smooth = bezier(0.42, 0.0, 0.58, 1.0)
soft = bezier(0.22, 0.61, 0.36, 1.0)
lin = lambda u: min(1.0, max(0.0, u))


def seg(t, a, b):
    """0..1 progress of t between a and b."""
    return 0.0 if t <= a else 1.0 if t >= b else (t - a) / (b - a)
