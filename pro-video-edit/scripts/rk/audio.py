"""Sound: a small set of synthesised effects (no samples, no licences), placement from the edit file, voice/music/effects mix."""
import json
import os
import re
import subprocess
import tempfile

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 48000


def _t(d): return np.arange(int(d * SR)) / SR
def _noise(n, seed): return np.random.default_rng(seed).standard_normal(n).astype(np.float64)


def _band(x, lo, hi, order=2):
    lo = max(20, lo); hi = min(SR / 2 - 200, hi)
    return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)


def _sweep_noise(d, f0, f1, q=1.6, seed=1):
    """Noise through a band that slides from f0 to f1 (block-wise, overlapped)."""
    n = int(d * SR); x = _noise(n + 4096, seed); out = np.zeros(n + 4096); B = 1024; win = np.hanning(B * 2)
    for i in range(0, n, B):
        f = f0 * (f1 / f0) ** (i / max(1, n)); y = _band(x[max(0, i - 2048):i + 2 * B], f / q, f * q)[-2 * B:]
        out[i:i + len(y)] += y * win[:len(y)]
    return out[:n]


def _stereo(x, pan0=0.0, pan1=0.0):
    p = np.linspace(pan0, pan1, len(x)); a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1)


def _norm(x, peak=0.8):
    m = np.abs(x).max(); return x * (peak / m) if m > 0 else x


def whoosh(d=0.42, seed=3, up=True):
    t = _t(d); e = np.where(t < d * 0.55, (t / (d * 0.55)) ** 2.2, np.exp(-(t - d * 0.55) / (d * 0.13)))
    x = _sweep_noise(d, 380 if up else 2600, 3400 if up else 420, 1.9, seed) * e + 0.35 * _sweep_noise(d, 160, 700, 1.8, seed + 1) * e
    return _stereo(_norm(x), -0.55, 0.55), d * 0.55          # second value: the moment that must land on the cut


def pop(f=620, seed=5):
    t = _t(0.11); ph = 2 * np.pi * np.cumsum(f * (0.45 + 0.75 * np.exp(-t / 0.012))) / SR
    x = np.sin(ph) * np.exp(-t / 0.022) + 0.25 * _band(_noise(len(t), seed), 1800, 6500) * np.exp(-t / 0.004)
    return _stereo(_norm(x)), 0.004


def tick(f=2600, seed=6):
    t = _t(0.03); x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.0035) + 0.5 * _band(_noise(len(t), seed), 3000, 9000) * np.exp(-t / 0.0018)
    return _stereo(_norm(x)), 0.001


def click(seed=7):
    a = tick(1700, seed)[0]; b = tick(2300, seed + 1)[0] * 0.6; o = np.zeros((int(0.12 * SR), 2)); o[:len(a)] += a; k = int(0.062 * SR); o[k:k + len(b)] += b
    return _norm(o), 0.001


def marker(d=0.5, seed=8):
    t = _t(d); e = np.minimum(1, t / 0.02) * np.exp(-t / (d * 0.55)) * (0.75 + 0.25 * np.sin(2 * np.pi * 27 * t))
    x = _band(_noise(len(t), seed), 1400, 5200) * e
    return _stereo(_norm(x), -0.35, 0.35), 0.01


def swell(d=0.62, seed=9):
    t = _t(d); e = np.sin(np.pi * np.minimum(1, t / d)) ** 1.6
    x = _band(_noise(len(t), seed), 220, 2600) * e; x += 0.5 * np.sin(2 * np.pi * (70 + 40 * t / d) * t) * e
    return _stereo(_norm(x), 0.4, -0.4), d * 0.5


def hit(seed=10, d=0.9):
    t = _t(d); ph = 2 * np.pi * np.cumsum(38 + 74 * np.exp(-t / 0.045)) / SR
    x = np.tanh(1.7 * np.sin(ph) * np.exp(-t / 0.26)) + 0.3 * _band(_noise(len(t), seed), 90, 1800) * np.exp(-t / 0.03)
    return _stereo(_norm(x)), 0.004


def riser(d=1.2, seed=11):
    t = _t(d); e = (t / d) ** 2.4; f = 180 * (6.5 ** (t / d))
    x = _sweep_noise(d, 500, 7000, 1.7, seed) * e + 0.3 * np.sin(2 * np.pi * np.cumsum(f) / SR) * e
    x[-240:] *= np.linspace(1, 0, 240)
    return _stereo(_norm(x), -0.2, 0.2), d


def shutter(seed=12):
    o = np.zeros(int(0.16 * SR))
    for at, a, dec in ((0.0, 1.0, 0.006), (0.052, 0.8, 0.009)):
        t = _t(0.06); x = _band(_noise(len(t), seed), 900, 7500) * np.exp(-t / dec) * a; k = int(at * SR); o[k:k + len(x)] += x; seed += 1
    return _stereo(_norm(o)), 0.002


def typing(n=8, gap=0.055, seed=13):
    r = np.random.default_rng(seed); o = np.zeros((int((n * gap + 0.08) * SR), 2)); at = 0.0
    for i in range(n):
        a = tick(1500 + 900 * r.random(), seed + i)[0] * (0.6 + 0.4 * r.random()); k = int(at * SR); o[k:k + len(a)] += a[:len(o) - k]; at += gap * (0.75 + 0.5 * r.random())
    return _norm(o), 0.001


KIT = {f.__name__: f for f in (whoosh, pop, tick, click, marker, swell, hit, riser, shutter, typing)}
# how loud each one sits, in dB below full scale at its peak; the voice peaks around -3
LEVEL = dict(whoosh=-15, pop=-15, tick=-22, click=-17, marker=-21, swell=-17, hit=-10, riser=-19, shutter=-15, typing=-23)


def lay_sfx(events, dur):
    """events: [{'t':1.2,'name':'whoosh','gain':0}] -> stereo float array. t is the moment the peak should land."""
    out = np.zeros((int(dur * SR) + SR, 2))
    for i, e in enumerate(events):
        x, at = KIT[e['name']](**{**e.get('args', {}), 'seed': 20 + i * 7})
        g = 10 ** ((LEVEL[e['name']] + e.get('gain', 0)) / 20) / 0.8
        k = int((e['t'] - at) * SR)
        if k < 0:
            x = x[-k:]; k = 0
        n = min(len(x), len(out) - k)
        if n > 0:
            out[k:k + n] += x[:n] * g
    return out[:int(dur * SR)]


def read(path, dur=None, t_in=0.0):
    c = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(t_in), '-i', path, '-vn'] + (['-t', str(dur)] if dur else []) + ['-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    b = subprocess.run(c, capture_output=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, 2).astype(np.float64)


def write(path, x):
    x = np.clip(x, -1, 1).astype(np.float32)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-c:a', 'pcm_s24le', path], input=x.tobytes(), check=True)


def loudness(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'loudnorm=I=-14:TP=-1:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return json.loads(r[r.rindex('{'):r.rindex('}') + 1])


def master(src, dst, target=-14.0, tp=-1.0):
    """Two-pass loudness: measure, then apply one fixed gain (linear) so nothing pumps."""
    m = loudness(src)
    af = f"loudnorm=I={target}:TP={tp}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,alimiter=limit={10 ** (tp / 20):.4f}:level=false"
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-af', af, '-ar', str(SR), '-c:a', 'pcm_s24le', dst], check=True)
    return m


def env(x, a=0.01, r=0.25):
    """Fast attack, slow release level follower at 1 kHz."""
    h = SR // 1000; n = len(x) // h; p = np.sqrt((x[:n * h].reshape(n, h, -1) ** 2).mean((1, 2)) + 1e-12); o = np.empty(n); v = 0.0; ka, kr = np.exp(-0.001 / a), np.exp(-0.001 / r)
    for i in range(n):
        k = ka if p[i] > v else kr; v = k * v + (1 - k) * p[i]; o[i] = v
    return o


def mix(voice, music, sfx, dur, music_db=-19.0, duck_db=-9.0, fade=1.2):
    """voice/music: float arrays or None. Music sits music_db under full scale and drops duck_db more while someone speaks."""
    n = int(dur * SR); out = np.zeros((n, 2))
    if voice is not None:
        v = voice[:n]; v = sosfiltfilt(butter(2, 75, 'high', fs=SR, output='sos'), v, axis=0)
        pk = np.percentile(np.abs(v), 99.9) + 1e-9; v = v * (10 ** (-6 / 20) / pk); v = np.tanh(v * 1.25) / np.tanh(1.25); out[:len(v)] += v
    if music is not None:
        m = music
        while len(m) < n:
            m = np.concatenate([m, music])
        m = m[:n].copy(); r = np.sqrt((m ** 2).mean()) + 1e-9; m *= 10 ** (music_db / 20) / r
        if voice is not None:
            e = env(out); act = np.clip((20 * np.log10(e + 1e-9) + 38) / 14, 0, 1); g = 10 ** (duck_db * act / 20); g = np.interp(np.arange(n), np.arange(len(g)) * (SR // 1000), g)
            m *= g[:, None]
        k = int(fade * SR); m[-k:] *= np.linspace(1, 0, k)[:, None]; m[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))[:, None]
        out += m
    if sfx is not None:
        out[:len(sfx)] += sfx[:n]
    return out


def bed(dur, bpm=104, key=57, seed=2, mood='tech'):
    """A plain synth bed for drafts, so a cut can be judged with music under it. Replace it with a licensed track."""
    r = np.random.default_rng(seed); n = int(dur * SR); out = np.zeros((n, 2)); beat = 60 / bpm; t = np.arange(n) / SR
    chords = {'tech': [(0, 7, 12, 15), (-4, 3, 8, 12), (-7, 0, 5, 8), (-2, 5, 10, 14)], 'bright': [(0, 4, 7, 12), (5, 9, 12, 17), (-3, 0, 4, 9), (7, 11, 14, 19)], 'calm': [(0, 7, 14, 16), (-3, 4, 9, 12)]}[mood]
    f = lambda m: 440 * 2 ** ((m - 69) / 12)
    for b in range(int(dur / beat) + 1):
        c = chords[(b // 4) % len(chords)]; k = int(b * beat * SR)
        if b % 4 == 0:  # pad
            L = min(n - k, int(4 * beat * SR + 0.3 * SR))
            if L > 0:
                tt = np.arange(L) / SR; e = np.minimum(1, tt / 0.25) * np.minimum(1, (L / SR - tt) / 0.3); x = sum(np.sin(2 * np.pi * f(key + q) * tt + r.random() * 6) + 0.3 * np.sin(4 * np.pi * f(key + q) * tt) for q in c) * e * 0.05
                out[k:k + L, 0] += x; out[k:k + L, 1] += np.roll(x, 400)
        for h, (amp, q) in enumerate(((0.10, 12), (0.07, 19), (0.09, 15 if mood != 'bright' else 16), (0.06, 24))):  # pluck
            j = k + int(h * beat / 4 * SR); L = min(n - j, int(0.22 * SR))
            if L > 0:
                tt = np.arange(L) / SR; x = np.sin(2 * np.pi * f(key + c[0] + q) * tt) * np.exp(-tt / 0.07) * amp; p = 0.5 + 0.35 * (-1) ** h; out[j:j + L, 0] += x * p; out[j:j + L, 1] += x * (1 - p)
        L = min(n - k, int(0.25 * SR))
        if L > 0 and mood != 'calm':  # kick on every beat, hat between
            tt = np.arange(L) / SR; x = np.sin(2 * np.pi * np.cumsum(46 + 90 * np.exp(-tt / 0.02)) / SR) * np.exp(-tt / 0.09) * 0.30; out[k:k + L] += x[:, None]
            j = k + int(beat / 2 * SR); L = min(n - j, int(0.05 * SR))
            if L > 0:
                tt = np.arange(L) / SR; out[j:j + L] += (_band(_noise(L, b), 7000, 14000) * np.exp(-tt / 0.012) * 0.05)[:, None]
    return out
