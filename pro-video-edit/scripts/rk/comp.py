"""Frame compositor: BGR uint8 frames, premultiplied BGRA sprites, everything clipped to the touched region."""
import math
import os
import subprocess

import cv2
import numpy as np

cv2.setNumThreads(1)


def blend(frame, sp, x, y, scale=1.0, angle=0.0, alpha=1.0, blur=(0, 0), anchor=(0.5, 0.5)):
    """Draw sprite with its anchor at (x, y). scale may be (sx, sy); angle in degrees, clockwise."""
    if alpha <= 0.004 or sp is None:
        return frame
    H, W = frame.shape[:2]; h, w = sp.shape[:2]
    sx, sy = scale if isinstance(scale, (tuple, list)) else (scale, scale)
    if sx <= 0.004 or sy <= 0.004:
        return frame
    while max(sx, sy) < 0.5 and min(h, w) > 8:  # keep small copies clean
        sp = cv2.resize(sp, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
        sx *= w / sp.shape[1]; sy *= h / sp.shape[0]; h, w = sp.shape[:2]
    a = math.radians(angle); ca, sa = math.cos(a), math.sin(a)
    ax, ay = anchor[0] * w, anchor[1] * h
    M = np.array([[ca * sx, -sa * sy, 0], [sa * sx, ca * sy, 0]], np.float64)
    M[0, 2] = x - (M[0, 0] * ax + M[0, 1] * ay); M[1, 2] = y - (M[1, 0] * ax + M[1, 1] * ay)
    c = M @ np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]], np.float64)
    bx, by = int(blur[0]), int(blur[1])
    x0, y0 = max(0, int(math.floor(c[0].min())) - 1 - bx), max(0, int(math.floor(c[1].min())) - 1 - by)
    x1, y1 = min(W, int(math.ceil(c[0].max())) + 1 + bx), min(H, int(math.ceil(c[1].max())) + 1 + by)
    if x1 <= x0 or y1 <= y0:
        return frame
    if angle == 0 and sx == 1 and sy == 1 and abs(M[0, 2] - round(M[0, 2])) < 0.02 and abs(M[1, 2] - round(M[1, 2])) < 0.02 and not (bx or by):
        X, Y = int(round(M[0, 2])), int(round(M[1, 2]))
        x0, y0, x1, y1 = max(0, X), max(0, Y), min(W, X + w), min(H, Y + h)
        if x1 <= x0 or y1 <= y0:
            return frame
        s = sp[y0 - Y:y1 - Y, x0 - X:x1 - X]
    else:
        M[0, 2] -= x0; M[1, 2] -= y0
        s = cv2.warpAffine(sp, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        if bx > 0:
            s = cv2.blur(s, (bx * 2 + 1, 1))
        if by > 0:
            s = cv2.blur(s, (1, by * 2 + 1))
    if alpha < 0.996:
        s = cv2.multiply(s, (alpha,) * 4)
    d = frame[y0:y1, x0:x1]
    inv = 255 - s[:, :, 3]
    d[:] = cv2.add(s[:, :, :3], cv2.multiply(d, cv2.merge([inv, inv, inv]), scale=1 / 255.0))
    return frame


def paste_mask(frame, img, mask):
    """frame = img where mask is 255 (same size, uint8 mask)."""
    m = cv2.merge([mask] * 3) if mask.ndim == 2 else mask
    frame[:] = cv2.add(cv2.multiply(img, m, scale=1 / 255.0), cv2.multiply(frame, 255 - m, scale=1 / 255.0))
    return frame


def mul_rows(frame, rows, y0=0):
    """Multiply rows y0.. by a 1-D uint8 ramp (255 = unchanged). Used for seam fades and lower-third shading."""
    n = min(len(rows), frame.shape[0] - y0)
    if n <= 0:
        return frame
    d = frame[y0:y0 + n]; m = np.repeat(rows[:n, None], d.shape[1], 1)
    d[:] = cv2.multiply(d, cv2.merge([m, m, m]), scale=1 / 255.0)
    return frame


def zoomed(img, z, W, H, fx=0.5, fy=0.5, dx=0.0, dy=0.0, angle=0.0, border=cv2.BORDER_REPLICATE):
    """View of img (which covers W x H at z=1) enlarged z times around (fx, fy)."""
    h, w = img.shape[:2]
    s = max(W / w, H / h) * z
    if s == 1 and (w, h) == (W, H) and not angle and not dx and not dy:
        return img
    a = math.radians(angle); ca, sa = math.cos(a) * s, math.sin(a) * s
    cx, cy = w * fx, h * fy
    M = np.float64([[ca, -sa, W * fx - (ca * cx - sa * cy) + dx], [sa, ca, H * fy - (sa * cx + ca * cy) + dy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR if s >= 0.7 else cv2.INTER_AREA, borderMode=border)


def probe(src):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:stream_tags=rotate:stream_side_data=rotation:format=duration', '-of', 'default=nw=1', src], capture_output=True, text=True).stdout
    d = dict(l.split('=', 1) for l in out.splitlines() if '=' in l)
    w, h = int(d.get('width', 0)), int(d.get('height', 0))
    rot = abs(int(float(d.get('rotation', d.get('TAG:rotate', 0)) or 0))) % 180
    if rot == 90:
        w, h = h, w
    n, m = (d.get('r_frame_rate', '30/1').split('/') + ['1'])[:2]
    return {'w': w, 'h': h, 'fps': float(n) / max(1.0, float(m)), 'dur': float(d.get('duration', 0) or 0)}


IMG = ('.jpg', '.jpeg', '.png', '.webp', '.bmp')


class Clip:
    """Frames of a video or a still at the output rate, already scaled to cover a w x h box.
    room = spare size for zooms (1.15 means frames come 15 % larger than the box)."""

    def __init__(self, src, w, h, t_in=0.0, fps=30, focus=(0.5, 0.5), crop=None, room=1.0, speed=1.0, vf='', gray=False, loop=True):
        self.w, self.h = int(round(w * room / 2) * 2), int(round(h * room / 2) * 2)
        self.n, self.last, self.p, self.gray = -1, None, None, gray
        self.ch = 1 if gray else 3
        if src.lower().endswith(IMG):
            im = cv2.imread(src, cv2.IMREAD_COLOR)
            if im is None:
                raise FileNotFoundError(src)
            if crop:
                x, y, cw, chh = crop; im = im[int(y):int(y + chh), int(x):int(x + cw)]
            H, W = im.shape[:2]; s = max(self.w / W, self.h / H)
            im = cv2.resize(im, (max(self.w, round(W * s)), max(self.h, round(H * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
            x = int((im.shape[1] - self.w) * focus[0]); y = int((im.shape[0] - self.h) * focus[1])
            self.last = im[y:y + self.h, x:x + self.w].copy(); self.still = True
            return
        self.still = False
        f = []
        if crop:
            f.append('crop=%d:%d:%d:%d' % (crop[2], crop[3], crop[0], crop[1]))
        if speed != 1.0:
            f.append('setpts=(PTS-STARTPTS)/%g' % speed)
        f += ['fps=%g' % fps, f'scale={self.w}:{self.h}:force_original_aspect_ratio=increase:flags=lanczos',
              f'crop={self.w}:{self.h}:(iw-ow)*{focus[0]}:(ih-oh)*{focus[1]}']
        if vf:
            f.append(vf)
        if gray:  # mattes are stored full range
            f.append('scale=in_range=pc:out_range=pc,format=gray')
        cmd = ['ffmpeg', '-v', 'error', '-nostdin'] + (['-stream_loop', '-1'] if loop else []) + ['-ss', '%.4f' % max(0, t_in), '-i', src, '-an', '-sn', '-vf', ','.join(f), '-f', 'rawvideo', '-pix_fmt', 'gray' if gray else 'bgr24', '-']
        if not os.path.exists(src):
            raise FileNotFoundError(src)
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.w * self.h * self.ch)

    def frame(self, n):
        """n-th frame since the clip came in. Asking again for the same n is free; going back is not possible."""
        if self.still:
            return self.last
        size = self.w * self.h * self.ch
        while self.n < n:
            b = self.p.stdout.read(size)
            if len(b) < size:
                break
            self.last = np.frombuffer(b, np.uint8).reshape((self.h, self.w) if self.gray else (self.h, self.w, 3)); self.n += 1
        if self.last is None:
            self.last = np.zeros((self.h, self.w) if self.gray else (self.h, self.w, 3), np.uint8)
        return self.last

    def close(self):
        if self.p:
            self.p.kill(); self.p.stdout.close(); self.p.wait(); self.p = None


class Writer:
    def __init__(self, path, w, h, fps, crf=17, preset='veryfast', audio=None, dur=None):
        tag = ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv']
        cmd = ['ffmpeg', '-y', '-v', 'error', '-nostdin', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-']
        if audio:
            cmd += ['-i', audio, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000']
        cmd += ['-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', preset, '-crf', str(crf)] + tag + ['-movflags', '+faststart'] + (['-t', '%.4f' % dur] if dur else []) + [path]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, bgr):
        self.p.stdin.write(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).tobytes())

    def close(self):
        self.p.stdin.close(); r = self.p.wait()
        if r:
            raise RuntimeError('ffmpeg could not write the video')
