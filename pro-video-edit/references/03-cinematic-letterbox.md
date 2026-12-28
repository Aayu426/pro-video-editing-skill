# Letterbox tech reel

One person, one warm room, a real object in the hands. A near-square picture floats on black; text is rare. Numbers: 00-measured-specs.md.

## Settings
```json
"look": {"key_font": "caps", "tag": {"text": "YOUR TOPIC", "until": 35}, "grain": 0.04, "hook_fx": false},
"shots": [{"t": 0, "layout": "square"}, {"t": 1.2, "layout": "square", "src": {"src": "macro.mp4", "in": 2}},
          {"t": 6.0, "layout": "square", "src": {"src": "screen.mp4"}, "pip": true}],
"captions": [{"mode": "key", "t": 6.4, "end": 7.6, "text": "64 GB storage"}]
```
Picture 1080 × 1072, or `"box": [1080, 1168]` for the taller one.

## How it is cut
- Median shot 1.6–1.8 s; the speaker returns every two or three inserts.
- Order: result first, then the thing itself in macro, then how, then what it means, then "follow".
- **Key words only**: names of parts, numbers, the topic. No running captions. One type style for the whole video (`caps`, `light` or `slab`), cutting on with the
  shot. If the audience watches muted, tell the user this style gives up full captions and offer the explainer style.
- Screen recordings always keep the speaker in the corner (`pip`).
- `hook_fx` gives the first six frames three treated looks. Use it when the first picture is ordinary; skip it when the picture is already strange.

## Picture
- Keep one room for the series and change the clothes: olive, rust and brown sit next to the lamp; violet and royal blue stand against it.
- Lamp in frame, about a stop brighter than the face. Grade `warm`, blacks slightly lifted, grain 0.03–0.05.
- Inserts are shot close with the same lamp, so they match without grading.
- Handheld is fine. Digital zooms are not: move the camera.
