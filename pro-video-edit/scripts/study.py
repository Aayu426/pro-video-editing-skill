#!/usr/bin/env python3
"""study.py: take a finished video apart. Works on any file you have (your own export, a client's reference you were given).

  python study.py clip.mp4 -o study/        cuts to the frame, rhythm, one picture per shot, main colours, loudness
  python study.py clip.mp4 --at 12.3 --crop 0,980,1080,240 -o crop.png      native-size crop for measuring type

Every frame is compared with the next one, so cut times are exact. For a reel that only plays in a browser use browser_measure.js.
"""
import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk.comp import probe


def frames(src, w, h, fps=None):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', src, '-an', '-vf', (f'fps={fps},' if fps else '') + f'scale={w}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3: break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def cuts(src, info=None):
    """[(time, kind, where)]: kind hard | soft; where all | top | bottom (split-screen panels change one at a time)."""
    i = info or probe(src); tall = i['h'] >= i['w']; w, h = (36, 64) if tall else (64, 36); F = np.stack(list(frames(src, w, h))).astype(np.int16); n = len(F); fps = n / i['dur'] if i['dur'] else i['fps']
    d = np.r_[0, np.abs(np.diff(F, axis=0)).mean((1, 2, 3))]; a, b = int(h * .5), int(h * .6); dt = np.r_[0, np.abs(np.diff(F[:, :a], axis=0)).mean((1, 2, 3))]; db = np.r_[0, np.abs(np.diff(F[:, b:], axis=0)).mean((1, 2, 3))]; out = []; W = max(6, int(fps * .27)); L = max(2, int(fps * .1))
    for q in range(1, n):
        if d[q] < 9: continue
        nb = np.r_[d[max(1, q - W):q - 1], d[q + 2:q + W + 1]]; bg = np.percentile(nb, 88) if len(nb) else 0
        if d[q] > 2.0 * bg + 3 and d[q] >= d[q - 1] and d[q] >= (d[q + 1] if q + 1 < n else 0) and np.abs(F[min(n - 1, q + L)] - F[max(0, q - L)]).mean() > .5 * d[q]: out.append((q / fps, 'hard', 'top' if dt[q] > 8 and db[q] < 4 else 'bottom' if db[q] > 8 and dt[q] < 4 else 'all'))
    S = int(fps * .3); run = None  # changes spread over several frames: wipes, leaks, whips, dissolves
    for q in range(S, n - S, max(1, int(fps * .05))):
        e = np.abs(F[q + S] - F[q - S]).mean(); pre = np.abs(F[q - S] - F[max(0, q - 3 * S)]).mean(); post = np.abs(F[min(n - 1, q + 3 * S)] - F[q + S]).mean(); ok = e > 24 and e > 1.8 * max(pre, post) and not any(abs(c[0] - q / fps) < .45 for c in out if c[1] == 'hard')
        if ok: run = (q, e) if run is None or e > run[1] else run
        elif run: out.append((run[0] / fps, 'soft', 'all')); run = None
    out.sort(); keep = []
    for c in out:
        if keep and c[0] - keep[-1][0] < 0.2: continue
        keep.append(c)
    return [c for c in keep if 0.05 < c[0] < i['dur'] - 0.05]


def rhythm(T, dur):
    E = [0] + list(T) + [dur]; L = np.diff(E); q = lambda p: round(float(np.percentile(L, p)), 2); w = lambda a, b: round((min(b, dur) - a) / max(1, sum(a <= t < b for t in T)), 2)
    return dict(shots=len(L), mean=round(float(L.mean()), 2), q25=q(25), median=q(50), q75=q(75), longest=sorted((round(float(x), 2) for x in L), reverse=True)[:4], first_cut=round(E[1], 2), first_5s=w(0, 5), first_15s=w(0, 15))


def palette(im, k=6):
    p = cv2.resize(im, (96, 96), interpolation=cv2.INTER_AREA).reshape(-1, 3).astype(np.float32); cv2.setRNGSeed(1); _, l, c = cv2.kmeans(p, k, None, (3, 25, .5), 2, cv2.KMEANS_PP_CENTERS); n = np.bincount(l.ravel(), minlength=k); return [('#%02X%02X%02X' % tuple(int(v) for v in c[j][::-1]), round(float(n[j] / n.sum()), 2)) for j in np.argsort(-n)]


def still(src, t, w=None, h=None):
    i = probe(src); w, h = w or i['w'], h or i['h']; b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.4f' % max(0, t), '-i', src, '-frames:v', '1', '-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(h, w, 3).copy() if len(b) == w * h * 3 else np.zeros((h, w, 3), np.uint8)


def sheet(src, ts, path, cols=None, info=None):
    i = info or probe(src); tall = i['h'] >= i['w']; w, h = (180, 320) if tall else (320, 180); cols = cols or (8 if tall else 5); T = []
    for t in ts:
        f = still(src, t, w, h); cv2.rectangle(f, (0, 0), (58, 18), (0, 0, 0), -1); cv2.putText(f, '%.2f' % t, (3, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 255, 255), 1, cv2.LINE_AA); T.append(f)
    while len(T) % cols: T.append(np.zeros((h, w, 3), np.uint8))
    cv2.imwrite(path, np.vstack([np.hstack(T[q:q + cols]) for q in range(0, len(T), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('src'); p.add_argument('-o', '--out', default='study'); p.add_argument('--at', type=float); p.add_argument('--crop'); p.add_argument('--max', type=int, default=64)
    a = p.parse_args(); i = probe(a.src)
    if a.at is not None:
        f = still(a.src, a.at)
        if a.crop: x, y, w, h = (int(v) for v in a.crop.split(',')); f = f[y:y + h, x:x + w]
        cv2.imwrite(a.out if a.out.endswith(('.png', '.jpg')) else a.out + '.png', f); return
    os.makedirs(a.out, exist_ok=True); C = cuts(a.src, i); T = [c[0] for c in C]; E = [0] + T + [i['dur']]; mid = [(x + y) / 2 for x, y in zip(E, E[1:])]; sheet(a.src, mid[:a.max], os.path.join(a.out, 'shots.jpg'), info=i)
    pal = palette(np.vstack([still(a.src, t, 96, 96) for t in mid[::max(1, len(mid) // 10)][:10]])); r = dict(file=os.path.basename(a.src), size=[i['w'], i['h']], fps=round(i['fps'], 3), dur=round(i['dur'], 2), rhythm=rhythm(T, i['dur']), cuts=[[round(c[0], 3), c[1], c[2]] for c in C], colours=pal)
    try:
        from rk import audio as A; m = A.loudness(a.src); r['loudness'] = dict(lufs=float(m['input_i']), true_peak=float(m['input_tp']), range=float(m['input_lra']))
    except Exception: r['loudness'] = None
    json.dump(r, open(os.path.join(a.out, 'study.json'), 'w'), indent=1); print(json.dumps({k: v for k, v in r.items() if k != 'cuts'}, indent=1)); print('cuts:', ' '.join('%.2f%s' % (c[0], {'hard': '', 'soft': 's'}[c[1]] + {'all': '', 'top': 'T', 'bottom': 'B'}[c[2]]) for c in C)); print('look at', os.path.join(a.out, 'shots.jpg'))


if __name__ == '__main__':
    main()
