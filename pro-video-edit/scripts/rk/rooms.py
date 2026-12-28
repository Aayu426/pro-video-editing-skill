"""Out-of-focus rooms drawn from shapes and light, for when there is no photo of a real set to put behind the speaker.
Wall, furniture and lamp colours were sampled from the sets in the reference reels. A real photo is still better: use
bg_replace.py --bg room.jpg when you have one."""
import math

import cairocffi as cairo
import cv2
import numpy as np

from . import text as T

# name: wall top, wall foot, second tone, wood, light, accents (sampled hex)
ROOMS = {
    'oak-day': dict(wall=('#E9DCC8', '#CDB493'), wood='#B08A5E', light='#FFF1D8', lamp=None, leaf='#7F8A48', cloth='#D9C7AE', note='cream wall, oak shelf, plants, window light from the right'),
    'night-brick': dict(wall=('#34343A', '#1E1F23'), wood='#72432C', light='#FFC98A', lamp=(0.86, 0.20), leaf='#5F7A3C', cloth='#2B3A55', note='charcoal wall, one warm lamp, brown leather, blue cushion'),
    'burgundy': dict(wall=('#5A2729', '#3A191B'), wood='#8D663F', light='#FFD7A3', lamp=(0.14, 0.30), leaf='#5C6B3A', cloth='#A99279', note='wine wall, wooden desk, dark shelf with plants'),
    'amber-lamp': dict(wall=('#C79A5C', '#7E5F38'), wood='#2A2320', light='#FFCE82', lamp=(0.13, 0.24), leaf='#6F7044', cloth='#B9B3A6', note='khaki wall lit by a fabric lamp, dark door on the right, tiny string lights'),
    'cream-soft': dict(wall=('#EFE6D9', '#D8C6AE'), wood='#C39C70', light='#FFF6E6', lamp=(0.88, 0.26), leaf='#6E7F58', cloth='#C7B8A4', note='plain warm wall, one plant, soft lamp'),
    'slate': dict(wall=('#4A535E', '#262C33'), wood='#565046', light='#DDEBFF', lamp=(0.12, 0.16), leaf='#54705C', cloth='#39434E', note='blue-grey studio, cool window light'),
    # bright sets: one loud wall, one opposite accent, fresh green, daylight. Built on the oak-day and cream-soft layouts.
    'butter': dict(layout='oak-day', wall=('#FFE58A', '#F7C948'), wood='#E07A5F', light='#FFFBEA', lamp=None, leaf='#2F9E5B', cloth='#3D7BF5', seat='#F4A261', books=('#3D7BF5', '#E07A5F', '#FFFFFF', '#2A9D8F', '#F28482', '#264653'), note='butter-yellow wall, terracotta shelf, blue accents: for navy and blue clothes'),
    'sunny-coral': dict(layout='cream-soft', wall=('#FFC2A8', '#FF9472'), wood='#F6E7CF', light='#FFF6EC', lamp=(0.88, 0.26), leaf='#2E9E6A', cloth='#1FA7A0', seat='#1FA7A0', note='coral wall, teal sofa, cream frame: for blue, white and black'),
    'mint-pop': dict(layout='oak-day', wall=('#C6F1E0', '#8EDBC0'), wood='#F2B33D', light='#F6FFFB', lamp=None, leaf='#1F8A4C', cloth='#FF6F59', seat='#FF8A66', books=('#FF6F59', '#F2B33D', '#FFFFFF', '#3D5A80', '#EE6C4D', '#F7B2BD'), note='mint wall, mustard shelf, coral sofa: for red, rust, navy and black'),
    'lilac-sun': dict(layout='cream-soft', wall=('#E4DAFF', '#B9A6F5'), wood='#FFC15E', light='#FFFAF0', lamp=(0.88, 0.26), leaf='#3BAA6E', cloth='#FFB340', seat='#FFB340', note='lilac wall, marigold sofa: for olive, khaki and green, its near opposite'),
    'sky-pop': dict(layout='oak-day', wall=('#CDEBFF', '#8CCBF7'), wood='#FFCF40', light='#FFFFFF', lamp=None, leaf='#2E9E5B', cloth='#FF7AA2', seat='#FFCF40', books=('#FF7AA2', '#FFCF40', '#FFFFFF', '#2EC4B6', '#FF9F1C', '#3A86FF'), note='sky-blue wall, sunflower shelf, pink accents: for orange, brown, black and charcoal'),
}
BRIGHT = ('butter', 'sunny-coral', 'mint-pop', 'lilac-sun', 'sky-pop')


def _f(c): r, g, b, _ = T.rgba(c); return r / 255, g / 255, b / 255


def _mix(a, b, k):
    a, b = np.array(_f(a)), np.array(_f(b)); return tuple(a * (1 - k) + b * k)


def draw(name, W, H, seed=4, blur=1.0, dim=1.0, over=None):
    """BGR uint8 room at W x H, defocused as if shot at f/2 from two metres."""
    R = over or ROOMS[name]; name = R.get('layout', name); r = np.random.default_rng(seed); s, c = T.surface(W, H); u = min(W, H * 0.60)  # furniture is sized from the height, so a wide frame shows more room, not bigger chairs
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *_f(R['wall'][0])); g.add_color_stop_rgb(1, *_f(R['wall'][1])); c.rectangle(0, 0, W, H); c.set_source(g); c.fill()
    if name == 'night-brick':
        bh = H * 0.030
        for j in range(int(H * 0.72 / bh)):
            for i in range(-1, int(W / (u * 0.21)) + 2):
                k = r.uniform(-0.10, 0.12); col = _mix(R['wall'][0], '#5B6070' if k > 0 else '#101114', abs(k) * 2.2); x = i * u * 0.21 + (j % 2) * u * 0.105; c.rectangle(x + 2, j * bh + 2, u * 0.21 - 4, bh - 4); c.set_source_rgb(*col); c.fill()
    # shelf unit
    dark = name in ('burgundy', 'slate'); sx, sw = (W * 0.62, W * 0.42) if name in ('oak-day', 'burgundy') else (W * 0.02 if W > H else -W * 0.06, W * 0.30 if W > H else W * 0.34) if name in ('night-brick', 'slate') else (None, None)
    if sx is not None:
        ys = [0.10, 0.24, 0.38, 0.52]
        for y in ys:
            c.rectangle(sx, y * H, sw, H * 0.010); c.set_source_rgb(*(_f('#1D1C1E') if dark else _f(R['wood']))); c.fill(); x = sx + u * 0.02
            while x < sx + sw - u * 0.03:
                k = r.random()
                if k < 0.62:   # books
                    w = r.uniform(0.010, 0.022) * u; h = r.uniform(0.045, 0.085) * H; col = _mix(list(R.get('books', ('#C9B08A', '#8C5A3C', '#E5DCCB', '#5B6B70', '#A34E3A', '#2E3440')))[r.integers(6)], R['wall'][1], 0.12 if 'books' in R else 0.25); c.rectangle(x, y * H - h, w, h); c.set_source_rgb(*col); c.fill(); x += w + 1
                elif k < 0.76:  # vase
                    q = r.uniform(0.018, 0.03) * u; c.arc(x + q, y * H - q, q, 0, 7); c.set_source_rgb(*_mix('#EFE7DA', R['wood'], r.uniform(0, 0.5))); c.fill(); x += 2.4 * q
                else: x += r.uniform(0.02, 0.05) * u
    if name == 'amber-lamp':   # dark panelled door
        dx = W * 0.52 if W <= H else W * 0.62; c.rectangle(dx, 0, u * 0.40, H); c.set_source_rgb(*_f('#241C19')); c.fill()
        for y in (0.04, 0.42): c.rectangle(dx + u * 0.06, y * H, u * 0.28, H * 0.33); c.set_source_rgb(*_f('#33261F')); c.fill_preserve(); c.set_source_rgb(*_f('#1A1412')); c.set_line_width(u * 0.012); c.stroke()
    if name in ('oak-day', 'cream-soft'):  # frame on the wall
        x, y, w, h = (0.10, 0.12, 0.26, 0.17) if name == 'oak-day' else (0.34, 0.08, 0.30, 0.18); X = x * W; w *= u; c.rectangle(X, y * H, w, h * H); c.set_source_rgb(*_mix(R['wood'], '#FFFFFF', 0.15)); c.fill(); c.rectangle(X + u * .012, y * H + u * .012, w - u * .024, h * H - u * .024); c.set_source_rgb(*_f('#F1E9DC')); c.fill(); c.arc(X + w * .5, (y + h * .56) * H, w * 0.2, 0, 7); c.set_source_rgb(*_f(R['cloth'])); c.fill()

    def plant(px, py, k, lean=0):
        if name in ('oak-day', 'cream-soft', 'night-brick', 'slate'):  # it stands on a sideboard, not in the air
            ty = py + 0.105 * u * k; c.rectangle(px - 0.34 * u, ty, 0.56 * u, H - ty); c.set_source_rgb(*_mix(R['wood'], '#000000', 0.12)); c.fill(); c.rectangle(px - 0.35 * u, ty, 0.58 * u, H * 0.010); c.set_source_rgb(*_mix(R['wood'], '#FFFFFF', 0.22)); c.fill(); c.rectangle(px - 0.065 * u, ty + H * 0.03, 0.004 * u, H); c.set_source_rgb(*_mix(R['wood'], '#000000', 0.45)); c.fill()
        if name == 'amber-lamp': ty = py + 0.105 * u * k; c.rectangle(px - 0.09 * u, ty, 0.18 * u, H * 0.012); c.rectangle(px - 0.012 * u, ty, 0.024 * u, H); c.set_source_rgb(*_f(R['wood'])); c.fill()  # small round table
        c.move_to(px - 0.055 * u * k, py); c.line_to(px + 0.055 * u * k, py); c.line_to(px + 0.042 * u * k, py + 0.105 * u * k); c.line_to(px - 0.042 * u * k, py + 0.105 * u * k); c.close_path(); c.set_source_rgb(*_mix('#F4EDE2', '#6A4A38', 0.12 if R['wall'][0] > '#8' else 0.55)); c.fill()
        for i in range(26):
            a = -math.pi / 2 + float(np.clip(r.normal(lean, 0.62), -1.35, 1.35)); L = u * k * r.uniform(0.10, 0.26); x1, y1 = px + math.cos(a) * L, py + math.sin(a) * L; n = np.array([-math.sin(a), math.cos(a)]) * L * 0.16; c.move_to(px, py); c.curve_to(px + (x1 - px) * .4 + n[0], py + (y1 - py) * .4 + n[1], x1 + n[0] * .5, y1 + n[1] * .5, x1, y1); c.curve_to(x1 - n[0] * .5, y1 - n[1] * .5, px + (x1 - px) * .4 - n[0], py + (y1 - py) * .4 - n[1], px, py); c.set_source_rgb(*_mix(R['leaf'], '#FFFFFF' if r.random() > .5 else '#12180C', r.uniform(0, 0.32))); c.fill()
    plant(*{'oak-day': (0.12 * W, 0.50 * H, 1.25), 'night-brick': (0.10 * W, 0.56 * H, 1.0), 'burgundy': (0.80 * W, 0.235 * H, 0.55), 'amber-lamp': (0.44 * W, 0.62 * H, 0.45), 'cream-soft': (0.10 * W, 0.56 * H, 1.35), 'slate': (0.86 * W, 0.56 * H, 1.1)}.get(name, (0.12 * W, 0.55 * H, 1.0)))
    # sofa or chair behind the shoulders, desk edge at the foot
    seat = R.get('seat') or {'night-brick': '#7A4730', 'oak-day': '#CDBBA2', 'cream-soft': '#D9CBB6', 'burgundy': '#7A5A50', 'amber-lamp': '#A39D92', 'slate': '#525B66'}[name if name in ROOMS else 'cream-soft']; X = W * 0.5 + u * 0.04; T.rrect(c, X, H * 0.45, u * 0.42, H * 0.75, u * 0.15); g = cairo.LinearGradient(X, 0, X + u * 0.44, 0); g.add_color_stop_rgb(0, *_mix(seat, '#000000', 0.22)); g.add_color_stop_rgb(0.7, *_f(seat)); g.add_color_stop_rgb(1, *_mix(seat, '#000000', 0.32)); c.set_source(g); c.fill()
    if name in ('burgundy', 'amber-lamp'): T.rrect(c, -u * 0.08, H * 0.60, u * 0.38, H * 0.55, u * 0.06); c.set_source_rgb(*_mix(R['cloth'], '#000000', 0.12)); c.fill(); T.rrect(c, -u * 0.05, H * 0.575, u * 0.27, H * 0.12, u * 0.05); c.set_source_rgb(*_f(R['cloth'])); c.fill()  # sofa arm and cushion
    if R['lamp']:   # shade and stand, drawn sharp; its glow is added after the blur
        x, y = R['lamp'][0] * W, R['lamp'][1] * H; c.rectangle(x - u * .006, y, u * .012, H * 0.5); c.set_source_rgb(*_mix(R['wood'], '#000000', 0.4)); c.fill(); c.move_to(x - u * .075, y - H * .035); c.line_to(x + u * .075, y - H * .035); c.line_to(x + u * .105, y + H * .035); c.line_to(x - u * .105, y + H * .035); c.close_path(); g = cairo.LinearGradient(0, y - H * .04, 0, y + H * .04); g.add_color_stop_rgb(0, *_mix(R['light'], '#C98A46', 0.25)); g.add_color_stop_rgb(1, *_mix(R['light'], '#FFFFFF', 0.45)); c.set_source(g); c.fill()
    im = T.to_sprite(s)[:, :, :3].copy()
    k = 1.0 * u / 1080 * blur  # defocus: disc kernel for lens blur, on a half-size picture in linear light
    lin = ((cv2.resize(im, (W // 2, H // 2), interpolation=cv2.INTER_AREA).astype(np.float32) / 255) ** 2.2); rad = max(2, int(17 * k)); K = np.zeros((2 * rad + 1,) * 2, np.float32); cv2.circle(K, (rad, rad), rad, 1, -1, cv2.LINE_AA); K /= K.sum()
    if name == 'amber-lamp':
        for i in range(16): cv2.circle(lin, (int((0.55 + 0.4 * i / 16) * W / 2), int((0.075 + 0.02 * math.sin(i * 1.1)) * H / 2)), max(1, int(2.2 * k)), (5.0, 8.5, 11.5), -1)
    lin = cv2.filter2D(lin, -1, K, borderType=cv2.BORDER_REPLICATE); lin = cv2.GaussianBlur(lin, (0, 0), 2.2 * k)
    yy, xx = np.mgrid[0:H // 2, 0:W // 2].astype(np.float32); xx /= W / 2; yy /= H / 2; L = np.array(_f(R['light'])[::-1], np.float32) ** 2.2
    if R['lamp']:
        lx, ly = R['lamp']; d2 = ((xx - lx) * W / H * 1.0) ** 2 + (yy - ly) ** 2; k_ = 0.34 if name == 'cream-soft' else 0.7 if name == 'slate' else 1.0; lin += L * k_ * (0.55 * np.exp(-d2 / 0.022) + 0.16 * np.exp(-d2 / 0.14))[..., None]
    elif not over:
        lin += L * (0.20 * np.exp(-(((xx - 1.05) / 0.55) ** 2 + ((yy - 0.25) / 0.45) ** 2)))[..., None]
    v = 1 - (0.16 if 'books' in R or R.get('seat') else 0.36) * np.clip(((xx - 0.5) / (0.72 if W <= H else 0.82)) ** 2 + ((yy - 0.46) / 0.70) ** 2, 0, 1.4)[..., None]; out = np.clip(lin * v * dim, 0, 1) ** (1 / 2.2) * 255
    return cv2.resize(out.astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
