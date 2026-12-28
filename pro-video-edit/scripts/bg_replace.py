#!/usr/bin/env python3
"""bg_replace.py: put the speaker in a set that suits what they are wearing.

  python bg_replace.py talk.mp4 --report                     read the outfit, print the choice and the reason
  python bg_replace.py talk.mp4 --check 3.0 -o check.jpg     before / after of one frame
  python bg_replace.py talk.mp4 -o talk_bg.mp4               whole clip (runs matte.py first if there is no matte)
  python bg_replace.py photo.jpg -o photo_bg.jpg --bg room.jpg

--bg  auto | a room name (oak-day night-brick burgundy amber-lamp cream-soft slate, or the bright ones: butter sunny-coral mint-pop lilac-sun sky-pop) | photo or video of a room | #RRGGBB | blur
--mood bright   with --bg auto, pick from the five bright rooms instead: a loud wall in the colour opposite the clothes, for launches, fests and happy reels
A real or generated photo of a room beats the drawn rooms: pass it with --bg and it is blurred to the right depth.
The choice rules come from ten outfit/set pairs in the reference reels (nine with sampled colours), see references/11-background-from-outfit.md.
"""
import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matte as MT
from rk import rooms
from rk.comp import IMG, Writer, probe, zoomed

cv2.setNumThreads(1)


def lab(rgb):
    """L* 0-100, a*, b* of one RGB colour."""
    p = np.float32([[[v / 255 for v in rgb]]]); return [float(v) for v in cv2.cvtColor(p, cv2.COLOR_RGB2Lab)[0, 0]]


hexs = lambda c: '#%02X%02X%02X' % tuple(int(round(max(0, min(255, v)))) for v in c)


def outfit(frames):
    """Main cloth colour: person pixels below the neck, skin removed, largest of three clusters."""
    P = []
    for f, a in frames:
        ys, xs = np.where(a > 240)
        if len(ys) < 800: continue
        top, bot = np.percentile(ys, 1), np.percentile(ys, 99); s = ys > top + 0.50 * (bot - top); px = f[ys[s], xs[s]]
        yc = cv2.cvtColor(px[None], cv2.COLOR_BGR2YCrCb)[0].astype(int); skin = (yc[:, 1] > 136) & (yc[:, 1] < 175) & (yc[:, 2] > 80) & (yc[:, 2] < 125) & (yc[:, 0] > 70); px = px[~skin] if (~skin).sum() > 500 else px
        P.append(px[np.random.default_rng(0).choice(len(px), min(len(px), 15000), replace=False)])
    if not P: return (128, 128, 128)
    p = np.concatenate(P).astype(np.float32); cv2.setRNGSeed(3); _, l, c = cv2.kmeans(p, 3, None, (3, 30, 0.5), 3, cv2.KMEANS_PP_CENTERS); n = np.bincount(l.ravel(), minlength=3); k = np.argsort(-n)
    m = c[k[0]] if n[k[0]] > 1.25 * n[k[1]] else c[max(k[:2], key=lambda q: c[q].sum())]  # a tie is cloth in light and in shadow: take the lit one
    return tuple(float(v) for v in m[::-1])


def choose(rgb):
    """Room and reason. Every reference set is warm or neutral; what changes is how light it is and how it meets the cloth."""
    L, a, b = lab(rgb); C = (a * a + b * b) ** .5; h = np.degrees(np.arctan2(b, a)) % 360
    fam = 'neutral' if C < 11 else 'red' if h < 40 or h > 340 else 'earth' if h < 100 else 'green' if h < 185 else 'blue' if h < 300 else 'violet'
    if fam in ('blue', 'violet'): r, w = ('cream-soft', 'blue on a warm cream wall: opposite temperature, so the person comes forward') if L < 62 and fam == 'blue' and L > 30 else ('oak-day', 'light or deep blue against oak and cream') if fam == 'blue' else ('amber-lamp', 'violet against amber lamp light: near-opposite hues')
    elif L > 66: r, w = ('burgundy', 'off-white on a deep wine wall') if C < 14 else ('night-brick', 'cream knit on charcoal with one warm lamp')
    elif fam == 'red': r, w = ('oak-day', 'dark red on light oak, plants pick up the opposite green') if L < 28 else ('amber-lamp', 'rust in amber light: neighbours on the wheel, darker door behind for depth')
    elif fam in ('earth', 'green'): r, w = 'amber-lamp', 'olive or brown in lamp light: same warm family, lighter wall'
    elif L < 34: r, w = 'oak-day', 'black or charcoal needs a light wall or the shoulders vanish'
    else: r, w = 'night-brick', 'mid grey on a darker set with a warm lamp for life'
    return dict(room=r, why=w, outfit=hexs(rgb), family=fam, L=round(L, 1))


def choose_bright(rgb):
    """Bright room and reason: the wall takes the colour opposite the clothes on the wheel, light enough to stay cheerful."""
    L, a, b = lab(rgb); C = (a * a + b * b) ** .5; h = np.degrees(np.arctan2(b, a)) % 360
    fam = 'neutral' if C < 11 else 'red' if h < 40 or h > 340 else 'earth' if h < 100 else 'green' if h < 185 else 'blue' if h < 300 else 'violet'
    if fam == 'blue': r, w = 'butter', 'blue or navy on butter yellow: opposite hues, the person comes forward'
    elif fam == 'violet': r, w = 'butter', 'violet on yellow: opposite hues'
    elif fam in ('green', 'earth') and h > 70: r, w = 'lilac-sun', 'olive or green on lilac: near-opposite hues, marigold sofa repeats the warm side'
    elif fam in ('red', 'earth'): r, w = 'sky-pop', 'red, rust or brown on sky blue: opposite temperature'
    elif L > 66: r, w = 'sunny-coral', 'white or cream on a coral wall: the clothes stay the lightest thing'
    else: r, w = 'mint-pop', 'black, charcoal or grey on mint with a coral sofa: light wall, so the shoulders hold'
    return dict(room=r, why=w, outfit=hexs(rgb), family=fam, L=round(L, 1))


def separation(bg, a, rgb):
    """L* gap between cloth and the wall around the shoulders. Nine sampled reference pairs: 19 to 80 apart, median 43."""
    k = cv2.dilate(a, np.ones((61, 61), np.uint8)); y0 = int(np.where(a.max(1) > 200)[0].min() + a.shape[0] * 0.2) if (a > 200).any() else 0; m = (k > 200) & (a < 10); m[:y0] = False
    if m.sum() < 100: return None
    return round(abs(lab(np.median(bg[m], 0)[::-1])[0] - lab(rgb)[0]), 1)


class Compositor:
    def __init__(self, bg, wrap=0.22, warm=1.0, light=None):
        self.set_bg(bg); self.wrap, self.light = wrap, light; self.gain = None; self.warm = warm

    def set_bg(self, bg):
        self.bg = bg; h, w = bg.shape[:2]; q = cv2.resize(bg, (w // 8, h // 8), interpolation=cv2.INTER_AREA); self.soft = cv2.resize(cv2.GaussianBlur(q, (0, 0), 5), (w, h), interpolation=cv2.INTER_LINEAR)

    def relight(self, f, a):
        """One fixed gain per channel (set on the first frame, so nothing pumps): a quarter of the way to the set's own light."""
        m = a > 200; fg = f[m].mean(0) if m.any() else np.array([128.] * 3); hi = np.percentile(self.bg.reshape(-1, 3)[::97], 80, axis=0); tint = hi / hi.mean(); level = np.clip((self.bg.mean() / 118.0) ** 0.22, 0.84, 1.06)
        self.gain = np.clip((1 + (tint - 1) * 0.24 * self.warm) * level, 0.78, 1.16)
        y = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); lo = float(np.percentile(y[m], 1)) if m.any() else 0; k = max(0.0, lo - 10) * 0.75  # a hazy, backlit original gets its blacks back
        self.lut = np.clip((np.arange(256) - k) * 255 / (255 - k), 0, 255).astype(np.uint8); self.wrap *= float(np.clip(self.bg.mean() / 120, 0.45, 1.0))  # little spill in a dark room

    def __call__(self, f, a):
        if self.gain is None: self.relight(f, a)
        h, w = a.shape; f = cv2.LUT(f, self.lut); a = cv2.LUT(a, np.clip((np.arange(256) - 26) * 1.16, 0, 255).astype(np.uint8))  # drop the last grey veil of the old wall
        q = (w // 4, h // 4); s = cv2.resize(a, q, interpolation=cv2.INTER_AREA); solid = ((s > 250) * 255).astype(np.uint8); solid = cv2.erode(solid, np.ones((3, 3), np.uint8)); s3 = cv2.merge([solid] * 3)
        fs = cv2.multiply(cv2.resize(f, q, interpolation=cv2.INTER_AREA), s3, scale=1 / 255.0).astype(np.float32); num = cv2.GaussianBlur(fs, (0, 0), 3); den = cv2.GaussianBlur(solid.astype(np.float32) / 255, (0, 0), 3)[..., None]; inner = cv2.resize(np.where(den > 0.02, num / np.maximum(den, 1e-3), cv2.resize(f, q)).clip(0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
        e = cv2.LUT(a, np.array([0 if i < 2 else 235 if i < 200 else max(0, int(235 * (252 - i) / 52)) for i in range(256)], np.uint8)); e3 = cv2.merge([e] * 3)  # only the soft edge takes the inner colour: no halo of the old room
        F = cv2.add(cv2.multiply(inner, e3, scale=1 / 255.0), cv2.multiply(f, 255 - e3, scale=1 / 255.0)); F = cv2.multiply(F, tuple(float(v) for v in self.gain) + (1.0,))
        ia = 255 - cv2.resize(cv2.GaussianBlur(cv2.resize(a, (w // 8, h // 8), interpolation=cv2.INTER_AREA), (0, 0), 1.6 * w / 1080 + 0.6), (w, h), interpolation=cv2.INTER_LINEAR); wr = cv2.multiply(ia, self.wrap * 1.9); w3 = cv2.merge([wr] * 3); F = cv2.add(cv2.multiply(F, 255 - w3, scale=1 / 255.0), cv2.multiply(self.soft, w3, scale=1 / 255.0))
        a3 = cv2.merge([a] * 3); return cv2.add(cv2.multiply(F, a3, scale=1 / 255.0), cv2.multiply(self.bg, 255 - a3, scale=1 / 255.0))


def plate(bg, W, H, cx, blur):
    """Background picture at W x H."""
    if bg in rooms.ROOMS:
        return rooms.draw(bg, W, H)
    if bg.startswith('#'):
        c = [int(bg[i:i + 2], 16) for i in (5, 3, 1)]; y, x = np.mgrid[0:H, 0:W].astype(np.float32); v = 1.06 - 0.30 * (((x / W - .5) / .8) ** 2 + ((y / H - .4) / .8) ** 2); return np.clip(np.array(c, np.float32) * v[..., None], 0, 255).astype(np.uint8)
    im = cv2.imread(bg)
    if im is None: raise SystemExit('cannot read ' + bg)
    im = zoomed(im, 1.0, W, H); k = blur * W / 1080
    if k < 0.5: return im
    f = (cv2.resize(im, (W // 2, H // 2), interpolation=cv2.INTER_AREA).astype(np.float32) / 255) ** 2.2; r = max(1, int(k)); K = np.zeros((2 * r + 1,) * 2, np.float32); cv2.circle(K, (r, r), r, 1, -1, cv2.LINE_AA); return cv2.resize((np.clip(cv2.filter2D(f, -1, K / K.sum()), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)


def grab(src, t, w=None, h=None, gray=False):
    i = probe(src); w, h = w or i['w'], h or i['h']; b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.4f' % t, '-i', src, '-frames:v', '1', '-vf', f'scale={w}:{h}' + (':in_range=pc:out_range=pc,format=gray' if gray else ''), '-f', 'rawvideo', '-pix_fmt', 'gray' if gray else 'bgr24', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape((h, w) if gray else (h, w, 3)) if len(b) == w * h * (1 if gray else 3) else None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('src'); p.add_argument('-o', '--out'); p.add_argument('--bg', default='auto'); p.add_argument('--matte'); p.add_argument('--blur', type=float, default=14, help='defocus of your own photo, px on a 1080 frame; 0 leaves it sharp'); p.add_argument('--wrap', type=float, default=0.22); p.add_argument('--drift', type=float, default=0.02, help='slow push on the set over the clip'); p.add_argument('--mood', choices=['ref', 'bright'], default='ref', help='ref: rooms read from the reference reels; bright: the five bright rooms'); p.add_argument('--report', action='store_true'); p.add_argument('--check', type=float); p.add_argument('--crf', type=int, default=16)
    a = p.parse_args(); still = a.src.lower().endswith(IMG)
    if still:
        f = cv2.imread(a.src); H, W = f.shape[:2]; k = min(1.0, 720.0 / min(W, H)); m = MT.RVM(os.cpu_count() or 1); s = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        for _ in range(4): al = m(s)          # the network settles after a few looks at the same picture
        al = MT.guided(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), cv2.resize(al, (W, H), interpolation=cv2.INTER_LINEAR)); smp = [(f, al)]; ts = [0]
    else:
        i = probe(a.src); W, H = i['w'] // 2 * 2, i['h'] // 2 * 2; mp = a.matte or os.path.splitext(a.src)[0] + '_matte.mp4'; ts = [i['dur'] * q for q in (0.15, 0.4, 0.65, 0.9)]
        if a.report or a.check is not None:
            m = MT.RVM(os.cpu_count() or 1); k = min(1.0, 432.0 / min(W, H)); smp = []
            for t in ([a.check] if a.check is not None else []) + ts:
                f = grab(a.src, t, W, H); s = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); m.reset()
                for _ in range(4): al = m(s)
                smp.append((f, cv2.resize(al, (W, H), interpolation=cv2.INTER_LINEAR)))
        else:
            if not os.path.exists(mp): subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'matte.py'), a.src, '-o', mp], check=True)
            smp = [(grab(a.src, t, W, H), grab(mp, t, W, H, True)) for t in ts]
    c = outfit(smp); ch = (choose_bright if a.mood == 'bright' else choose)(c); bg = ch['room'] if a.bg == 'auto' else a.bg; ch['used'] = bg
    al = smp[0][1]; xs = np.where(al.max(0) > 200)[0]; cx = float(xs.mean()) if len(xs) else W / 2
    B = cv2.GaussianBlur(smp[0][0], (0, 0), 16 * W / 1080) if bg == 'blur' else plate(bg, W, H, cx, a.blur); ch['L_gap'] = separation(B, al, c)
    if ch['L_gap'] is not None and ch['L_gap'] < 20 and a.bg == 'auto':
        alt = max((n for n in (rooms.BRIGHT if a.mood == 'bright' else [q for q in rooms.ROOMS if q not in rooms.BRIGHT])), key=lambda n: separation(plate(n, W, H, cx, 0), al, c) or 0); ch.update(used=alt, why=ch['why'] + f"; but only {ch['L_gap']} L* apart here, so {alt} instead"); B = plate(alt, W, H, cx, 0); ch['L_gap'] = separation(B, al, c)
    elif ch['L_gap'] is not None and ch['L_gap'] < 20: print(f"note: clothes and wall are only {ch['L_gap']} L* apart; {ch['room']} would separate them better", file=sys.stderr)
    print(json.dumps(ch, indent=1))
    if a.report: return
    K = Compositor(B, a.wrap)
    if still or a.check is not None:
        f, al = smp[0]; o = K(f, al if still else MT.guided(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), al)); q = a.out or 'check.jpg'; cv2.imwrite(q, o if still and a.check is None else np.hstack([f, o]), [cv2.IMWRITE_JPEG_QUALITY, 94]); return print(q)
    fps = i['fps']; n = int(round(i['dur'] * fps)); out = a.out or os.path.splitext(a.src)[0] + '_bg.mp4'; R = MT.reader(a.src, W, H, fps); im = probe(mp); A = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', mp, '-vf', f'fps={fps},scale={W}:{H}:flags=bicubic:in_range=pc:out_range=pc,format=gray', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE); w = Writer(out, W, H, fps, a.crf, 'veryfast', a.src if subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', a.src], capture_output=True, text=True).stdout.strip() else None); last = None
    for q, f in enumerate(R):
        b = A.stdout.read(W * H); last = np.frombuffer(b, np.uint8).reshape(H, W) if len(b) == W * H else last
        if q % 6 == 0 and a.drift and bg != 'blur': K.bg = zoomed(B, 1 + a.drift * q / max(1, n), W, H, 0.5, 0.4)
        if bg == 'blur': K.set_bg(cv2.GaussianBlur(cv2.resize(f, (W // 4, H // 4)), (0, 0), 5).repeat(4, 0).repeat(4, 1)[:H, :W]) if q % 3 == 0 else None
        w.write(K(f, MT.guided(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), last)))
    w.close(); A.kill(); print(out)


if __name__ == '__main__':
    main()
