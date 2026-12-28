#!/usr/bin/env python3
"""Palette from real footage: dominant colours, wardrobe vs set colour, harmony
suggestions for backgrounds/graphics, and WCAG contrast checks.

usage:
  palette.py frame1.jpg [frame2.jpg ...] [--k 6] [--person-box auto|none|x,y,w,h]
             [-o palette.json] [--swatch swatch.png]
  palette.py --video clip.mp4 --count 5 ...          # samples frames itself
  palette.py --contrast FFFFFF 1A0B3D                 # contrast ratio only
"""
import argparse, colorsys, json, os, subprocess, sys, tempfile
import numpy as np
import cv2


def hexs(rgb):
    return "#%02X%02X%02X" % tuple(int(round(c)) for c in rgb)


def parse_hex(h):
    h = h.strip().lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rel_lum(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted([rel_lum(a), rel_lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def kmeans_colors(pixels_bgr, k):
    if len(pixels_bgr) == 0:
        return []
    lab = cv2.cvtColor(pixels_bgr.reshape(-1, 1, 3), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    k = min(k, len(lab))
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    cv2.setRNGSeed(7)
    _, labels, centers = cv2.kmeans(lab, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    rgb = cv2.cvtColor(centers.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2RGB).reshape(-1, 3)
    order = np.argsort(-counts)
    return [{"hex": hexs(rgb[i]), "share": round(float(counts[i] / counts.sum()), 3)} for i in order]


def sample_video(path, n, td):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                "default=nw=1:nk=1", path], capture_output=True, text=True).stdout)
    out = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = os.path.join(td, f"s{i}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", p])
        if os.path.exists(p):
            out.append(p)
    return out


PERSON_HEURISTIC = []


def person_box(img, spec):
    h, w = img.shape[:2]
    if spec == "none":
        return None
    if spec and spec != "auto":
        x, y, bw, bh = (int(v) for v in spec.split(","))
        return x, y, bw, bh
    faces = []
    xml = os.path.join(getattr(getattr(cv2, "data", None), "haarcascades", ""), "haarcascade_frontalface_default.xml")
    if os.path.exists(xml):
        casc = cv2.CascadeClassifier(xml)
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = casc.detectMultiScale(g, 1.1, 5, minSize=(max(24, w // 20), max(24, w // 20)))
    if len(faces) == 0:
        # heuristic for a centred talking head: torso sits in the middle-lower part of the frame
        PERSON_HEURISTIC.append(True)
        return int(w * 0.28), int(h * 0.50), int(w * 0.44), int(h * 0.32)
    fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
    # torso: below the chin, about 2.4 face widths wide and 2.2 face heights tall
    x0 = max(0, int(fx - 0.7 * fw)); x1 = min(w, int(fx + 1.7 * fw))
    y0 = min(h - 1, int(fy + 1.35 * fh)); y1 = min(h, int(fy + 3.6 * fh))
    return x0, y0, x1 - x0, max(1, y1 - y0)


def hsl(rgb):
    r, g, b = (c / 255 for c in rgb)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    return hh * 360, s, l


def from_hsl(h, s, l):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s)))
    return hexs((r * 255, g * 255, b * 255))


def readable_accent(h, s, bg_hex, target=4.5):
    """Lightest-needed version of hue h that reads on bg (raises L until contrast >= target)."""
    bg = parse_hex(bg_hex)
    for l in [0.55 + i * 0.03 for i in range(14)]:
        c = from_hsl(h, s, l)
        if contrast(parse_hex(c), bg) >= target:
            return c
    return from_hsl(h, s, 0.92)


def harmonies(base_hex):
    h, s, l = hsl(parse_hex(base_hex))
    s2 = max(s, 0.35)
    return {
        "base": base_hex,
        "bg_dark": from_hsl(h, s * 0.35, 0.10),
        "bg_light": from_hsl(h, s * 0.30, 0.94),
        "card_light": from_hsl(h, 0.12, 0.965),
        "analogous": [from_hsl(h - 30, s2, l), from_hsl(h + 30, s2, l)],
        "complementary_accent": readable_accent(h + 180, max(0.75, s), from_hsl(h, s * 0.35, 0.10)),
        "split_complementary": [from_hsl(h + 150, 0.75, 0.55), from_hsl(h + 210, 0.75, 0.55)],
        "tonal": [from_hsl(h, s, max(0.08, l - 0.25)), from_hsl(h, s, min(0.92, l + 0.25))],
        "gradient_stops": [from_hsl(h - 20, min(1, s2 + 0.2), 0.45), from_hsl(h + 25, min(1, s2 + 0.25), 0.35)],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="*")
    ap.add_argument("--video")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--person-box", default="auto")
    ap.add_argument("--contrast", nargs=2, metavar=("FG", "BG"))
    ap.add_argument("-o", "--out")
    ap.add_argument("--swatch")
    a = ap.parse_args()

    if a.contrast:
        r = contrast(parse_hex(a.contrast[0]), parse_hex(a.contrast[1]))
        verdict = "AA body" if r >= 4.5 else ("AA large (60px+) only" if r >= 3 else "FAIL")
        print(json.dumps({"fg": a.contrast[0], "bg": a.contrast[1], "ratio": round(r, 2), "verdict": verdict}))
        return

    with tempfile.TemporaryDirectory() as td:
        paths = list(a.images) + (sample_video(a.video, a.count, td) if a.video else [])
        if not paths:
            ap.error("give images or --video")
        allpx, wardpx, setpx = [], [], []
        for p in paths:
            img = cv2.imread(p)
            if img is None:
                continue
            sc = 320 / max(img.shape[:2])
            small = cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
            allpx.append(small.reshape(-1, 3))
            box = person_box(img, a.person_box)
            if box:
                x, y, bw, bh = (int(v * sc) for v in box)
                wardpx.append(small[y:y + bh, x:x + bw].reshape(-1, 3))
                mask = np.ones(small.shape[:2], bool)
                ex0, ex1 = max(0, x - bw // 3), x + bw + bw // 3
                mask[:, ex0:ex1] = False
                setpx.append(small[mask].reshape(-1, 3))
    res = {"frames": len(paths), "dominant": kmeans_colors(np.concatenate(allpx), a.k)}
    if PERSON_HEURISTIC:
        res["note"] = "no face detector/face found: wardrobe sampled from the centre-lower box; pass --person-box x,y,w,h to be exact"
    if wardpx:
        w = kmeans_colors(np.concatenate(wardpx), 3)
        res["wardrobe"] = w[0]["hex"]
        res["wardrobe_clusters"] = w
    if setpx:
        res["set"] = kmeans_colors(np.concatenate(setpx), 3)[0]["hex"]
    base = res.get("wardrobe") or res["dominant"][0]["hex"]
    res["suggest"] = harmonies(base)
    sug = res["suggest"]
    res["checks"] = {
        "white_on_bg_dark": round(contrast((255, 255, 255), parse_hex(sug["bg_dark"])), 2),
        "accent_on_bg_dark": round(contrast(parse_hex(sug["complementary_accent"]), parse_hex(sug["bg_dark"])), 2),
        "bg_dark_on_card_light": round(contrast(parse_hex(sug["bg_dark"]), parse_hex(sug["card_light"])), 2),
    }
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)
    if a.swatch:
        cols = [d["hex"] for d in res["dominant"]] + [res.get("wardrobe", base), res.get("set", base)] + \
               [sug["bg_dark"], sug["bg_light"], sug["complementary_accent"]] + sug["analogous"]
        sw = np.zeros((120, 80 * len(cols), 3), np.uint8)
        for i, c in enumerate(cols):
            r, g, b = parse_hex(c)
            sw[:, i * 80:(i + 1) * 80] = (b, g, r)
        cv2.imwrite(a.swatch, sw)


if __name__ == "__main__":
    sys.exit(main())
