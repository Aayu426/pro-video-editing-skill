#!/usr/bin/env python3
"""matte.py: person cut-out for a whole clip (hair included), as a grey video the other tools read.

  python matte.py talk.mp4 -o talk_matte.mp4              about 4 frames a second on two cores
  python matte.py talk.mp4 -o talk_matte.mp4 --short 640  finer edges, slower
  python matte.py talk.mp4 --check 3.5 -o check.jpg       one frame over green, to look at the edge

Model: Robust Video Matting (MobileNetV3, 15 MB, GPL-3.0), fetched on first use from its GitHub release into
~/.cache/pro-video-edit. It remembers the previous frames, so the edge does not flicker. Needs: onnxruntime, opencv, numpy.
"""
import argparse
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk.comp import probe

CACHE = os.environ.get('PVE_MODELS', os.path.expanduser('~/.cache/pro-video-edit'))
URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
cv2.setNumThreads(1)


def model():
    p = os.path.join(CACHE, 'rvm_mobilenetv3_fp32.onnx')
    if not os.path.exists(p):
        os.makedirs(CACHE, exist_ok=True); print('downloading the matting model (15 MB)', file=sys.stderr)
        subprocess.run(['curl', '-L', '--fail', '-sS', '-o', p + '.part', URL], check=True); os.replace(p + '.part', p)
    return p


class RVM:
    def __init__(self, threads=1):
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = threads; so.inter_op_num_threads = 1
        self.s = ort.InferenceSession(model(), so, providers=['CPUExecutionProvider']); self.reset()

    def reset(self):
        self.r = [np.zeros([1, 1, 1, 1], np.float32)] * 4

    def __call__(self, bgr):
        """BGR uint8 in, 8-bit alpha out (same size). Frames must come in order."""
        x = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None] / 255; short = min(bgr.shape[:2])
        ds = np.array([min(1.0, 400.0 / short)], np.float32)
        _, pha, *self.r = self.s.run(None, {'src': x, 'r1i': self.r[0], 'r2i': self.r[1], 'r3i': self.r[2], 'r4i': self.r[3], 'downsample_ratio': ds})
        return (pha[0, 0] * 255 + 0.5).astype(np.uint8)


def guided(luma, a, r=6, eps=4e-4):
    """Pull a low-resolution alpha onto the edges of the full-resolution picture. Only the soft band is recomputed."""
    I = luma.astype(np.float32) / 255; p = a.astype(np.float32) / 255; k = (2 * r + 1,) * 2; b = lambda q: cv2.blur(q, k)
    mI, mp = b(I), b(p); v = b(I * I) - mI * mI; c = b(I * p) - mI * mp; A = c / (v + eps); B = mp - A * mI; q = np.clip(b(A) * I + b(B), 0, 1)
    band = cv2.dilate(((a > 6) & (a < 249)).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32); band = cv2.blur(band, (5, 5))
    return ((q * band + p * (1 - band)) * 255 + 0.5).astype(np.uint8)


def reader(src, w, h, fps, a=0.0):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-ss', '%.4f' % a, '-i', src, '-an', '-vf', f'fps={fps},scale={w}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.kill(); p.wait()


def part(src, w, h, fps, i0, i1, out, warm=10):
    """Frames i0..i1 with a short run-up so the memory of the network is filled before the first kept frame."""
    m = RVM(1); s = max(0, i0 - warm); p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-vf', 'scale=in_range=pc:out_range=pc,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-color_range', 'pc', out], stdin=subprocess.PIPE); n = s
    for f in reader(src, w, h, fps, s / fps):
        if n >= i1:
            break
        a = m(f)
        if n >= i0:
            p.stdin.write(a.tobytes())
        n += 1
    p.stdin.close(); p.wait()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('src'); p.add_argument('-o', '--out'); p.add_argument('--short', type=int, default=432, help='short side the network works at'); p.add_argument('--fps', type=float); p.add_argument('--check', type=float); p.add_argument('--jobs', type=int, default=os.cpu_count() or 1); p.add_argument('--part', nargs=6, help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.part:
        w, h, fps, i0, i1, out = a.part; return part(a.src, int(w), int(h), float(fps), int(i0), int(i1), out)
    i = probe(a.src); k = min(1.0, a.short / min(i['w'], i['h'])); w, h = int(i['w'] * k / 2) * 2, int(i['h'] * k / 2) * 2; fps = a.fps or i['fps']
    if a.check is not None:
        m = RVM(os.cpu_count() or 1); f = al = None; s = max(0, a.check - 12 / fps)
        for n, f in enumerate(reader(a.src, w, h, fps, s)):
            al = m(f)
            if s + n / fps >= a.check: break
        A = cv2.merge([al] * 3); g = np.zeros_like(f); g[:] = (60, 200, 60); o = cv2.add(cv2.multiply(f, A, scale=1 / 255.), cv2.multiply(g, 255 - A, scale=1 / 255.)); cv2.imwrite(a.out or 'check.jpg', np.hstack([f, A, o])); return print(a.out or 'check.jpg')
    n = int(round(i['dur'] * fps)); J = max(1, min(a.jobs, n // 60 or 1)); out = a.out or os.path.splitext(a.src)[0] + '_matte.mp4'; cut = [n * q // J for q in range(J + 1)]; ps = []; model()
    for q in range(J):
        ps.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), a.src, '--part', str(w), str(h), str(fps), str(cut[q]), str(cut[q + 1]), f'{out}.{q}.mp4']))
    if any(q.wait() for q in ps):
        raise SystemExit('matting failed')
    open(out + '.txt', 'w').write(''.join(f"file '{os.path.abspath(out)}.{q}.mp4'\n" for q in range(J))); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', out + '.txt', '-c', 'copy', out], check=True)
    [os.remove(f'{out}.{q}.mp4') for q in range(J)]; os.remove(out + '.txt'); print(out, n, 'frames')


if __name__ == '__main__':
    main()
