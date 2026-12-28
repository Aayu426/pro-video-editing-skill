#!/usr/bin/env python3
"""beats.py: tempo, beat times and energy of a song, for montages that cut on the beat. No extra libraries.

  python beats.py song.m4a -o beats.json          beats, bars (first beat of four) and a 0-1 energy value per beat
  python beats.py song.m4a --click check.wav      the song with a tick on every beat, to check by ear
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk import audio as A

HOP = 480  # 10 ms


def onset(x):
    """Spectral flux in bands, summed: jumps in energy, whatever instrument makes them."""
    m = x.mean(1); N = 2048; w = np.hanning(N); n = (len(m) - N) // HOP; F = np.empty((n, 24)); f = np.fft.rfftfreq(N, 1 / A.SR); e = np.geomspace(35, 12000, 25); idx = np.searchsorted(f, e)
    for i in range(n):
        S = np.abs(np.fft.rfft(m[i * HOP:i * HOP + N] * w)); F[i] = [np.log1p(20 * S[a:max(a + 1, b)].mean()) for a, b in zip(idx[:-1], idx[1:])]
    d = np.maximum(0, F[2:] - F[:-2]); w_ = np.linspace(1.6, 0.8, 24); o = np.r_[0, 0, (d * w_).sum(1)]; k = 50; mu = np.convolve(o, np.ones(2 * k + 1) / (2 * k + 1), 'same'); return np.maximum(0, o - mu), F


def beats(x, lo=70, hi=175):
    o, F = onset(x); o = o / (o.std() + 1e-9); n = len(o); L = np.arange(int(6000 / hi), int(6000 / lo) + 1); ac = np.array([np.dot(o[:-l], o[l:]) + 0.5 * np.dot(o[:-2 * l], o[2 * l:]) + 0.33 * np.dot(o[:-4 * l], o[4 * l:]) if 4 * l < n else 0 for l in L]) / n; pr = np.exp(-0.5 * (np.log2(6000 / L / 118) / 0.7) ** 2); P = float(L[np.argmax(ac * pr)])
    q = np.arange(P * .97, P * 1.03, 0.02); best = max(q, key=lambda p: max(o[np.round(np.arange(ph, n - 1, p)).astype(int)].mean() for ph in range(0, int(p), 2))); P = float(best)
    C = np.full(n, -1e9); B = np.full(n, -1, int); w = 100.0  # dynamic programme: strong onsets, even spacing
    for i in range(n):
        a, b = int(i - 2 * P), int(i - P / 2); C[i] = o[i]
        if b > 0:
            j = np.arange(max(0, a), b); s = C[j] - w * np.log((i - j) / P) ** 2; k = int(np.argmax(s)); C[i] = o[i] + max(0, s[k]); B[i] = j[k] if s[k] > 0 else -1
    i = int(n - P + np.argmax(C[int(n - P):])); T = []
    while i >= 0: T.append(i); i = B[i]
    T = np.array(T[::-1]); low = F[:, :6].sum(1); m = x.mean(1); Q = int(P * HOP * 0.9); w_ = np.hanning(Q); f = np.fft.rfftfreq(Q, 1 / A.SR); k = (f > 90) & (f < 1600)
    S = np.array([np.sqrt(np.abs(np.fft.rfft(np.pad(m[t * HOP:t * HOP + Q], (0, max(0, Q - len(m[t * HOP:t * HOP + Q])))) * w_))[k]) for t in T]); S /= np.linalg.norm(S, axis=1, keepdims=True) + 1e-9; ch = np.r_[0, 1 - (S[1:] * S[:-1]).sum(1)]  # chords usually change on the first beat of a bar
    acc = np.array([o[min(n - 1, t)] + 0.4 * low[min(n - 1, t)] / (low.std() + 1e-9) for t in T]); sc = acc / (acc.std() + 1e-9) + 1.6 * ch / (ch.std() + 1e-9); ph = max(range(4), key=lambda p: sc[p::4].mean()) if len(T) > 8 else 0
    e = np.array([np.sqrt((x[t * HOP:int((t + P) * HOP)] ** 2).mean() + 1e-12) for t in T]); e = 20 * np.log10(e); e = np.clip((e - np.percentile(e, 5)) / max(1e-6, np.percentile(e, 95) - np.percentile(e, 5)), 0, 1)
    return dict(bpm=round(float(6000 / P), 2), beats=[round(float(t * HOP / A.SR + 0.02), 3) for t in T], bars=[round(float(t * HOP / A.SR + 0.02), 3) for t in T[ph::4]], energy=[round(float(v), 2) for v in e])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('song'); p.add_argument('-o', '--out', default='beats.json'); p.add_argument('--click'); a = p.parse_args(); x = A.read(a.song); r = beats(x); json.dump(r, open(a.out, 'w')); print(f"{r['bpm']} BPM, {len(r['beats'])} beats, {len(r['bars'])} bars -> {a.out}")
    if a.click:
        y = x * 0.6; b = set(r['bars'])
        for t in r['beats']: s, _ = A.tick(3200 if t in b else 2000); k = int(t * A.SR); y[k:k + len(s)] += s[:len(y) - k] * 0.7
        A.write(a.click, y); print(a.click)


if __name__ == '__main__':
    main()
