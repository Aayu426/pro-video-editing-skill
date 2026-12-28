# Colour: clothes, room, graphics, product

A video looks expensive when shirt, room, inserts and graphics come from one small set of colours. Do this on every job.

## 1. Read the colours from the footage
```bash
python scripts/bg_replace.py talk.mp4 --report                                  # cloth colour, and the set that suits it (11)
python scripts/palette.py hero1.jpg hero2.jpg --k 6 -o palette.json --swatch swatch.png
```
| Relation | Rule | Use for |
|---|---|---|
| Tonal | same hue, lighter or darker | calm, premium |
| Neighbours | hue ±25–35° | warm rooms |
| Opposite, small | hue +180°, on under a tenth of the picture | one word, one button |
| Grey world, one hue | everything else toned down | product films |
Share of the frame: about 60 % set, 30 % clothes family, 10 % accent.

## 2. Graphics that belong to the video
- Dark cards: the clothes' hue at a third of its saturation, lightness 8–14 %. The measured near-black card is #0D0E13 with a hairline grid and a warm glow in one corner.
- Light cards: #F7F5F2 in a warm room, #F5F7FA in a cool one.
- `look.accent`: one colour, taken from the room's lamp or the product. The measured one is orange #E0743C beside an amber lamp.
- Gradients need 3–8 % grain or they band after upload (`look.grain`).
- No default blue-to-purple "AI" gradients.

## 3. Match shots to each other
Correct, then match, then style.
```python
import cv2, numpy as np
def match(src, ref, k=0.8):                      # colour only, brightness stays
    s, r = (cv2.cvtColor(i, cv2.COLOR_BGR2LAB).astype(np.float32) for i in (src, ref))
    for c in (1, 2):
        sm, ss, rm, rs = s[..., c].mean(), s[..., c].std() + 1e-6, r[..., c].mean(), r[..., c].std()
        s[..., c] = (s[..., c] - sm) * (1 + (rs / ss - 1) * k) + sm + (rm - sm) * k
    return cv2.cvtColor(np.clip(s, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
```
Work it out on one frame, bake it as a LUT, then use `"grade": "lut3d=file=look.cube"` on the source. Never run it per frame.
Skin check: put the face from three shots side by side. If one looks green or pink, fix that shot, not the look.

## 4. Grades (put the string in `"grade"`)
| Look | Filter |
|---|---|
| Explainer, warm room | `warm` |
| Letterbox | `eq=contrast=1.08:saturation=.92,colorbalance=rh=.06:gh=.02:bh=-.05:bs=.05` and `look.grain` 0.04 |
| White product film | `eq=contrast=1.02:brightness=.02:saturation=1.05`, no grain |
| Event | `eq=contrast=1.12:saturation=1.2` |
| Grey world | `hue=s=0.35,eq=contrast=1.06` |

**Keep one hue, grey the rest:**
```bash
ffmpeg -i in.mp4 -filter_complex "[0:v]split[o][k];[k]format=yuva420p,colorkey=0xC8E000:0.30:0.05,hue=s=0.25[g];[o][g]overlay=format=auto" pop.mp4
```
Set the hex to the product, tune 0.30 on stills. If skin or the room shares the colour, make a mask instead.

## 5. Check
- [ ] every graphic uses colours from the list
- [ ] the clothes' colour or its opposite comes back in at least one graphic
- [ ] three stills side by side: same skin, same white
- [ ] accent on under a tenth of the picture
