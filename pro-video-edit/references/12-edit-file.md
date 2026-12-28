# The edit file (`edit.json`) and `reel.py`

One JSON file describes the whole video. `python scripts/reel.py edit.json --plan` prints it as a table, `--stills 0.8,3.2 -o s/` draws
single frames, `-o out.mp4` renders picture and sound. Rendering takes 1 to 2 s per second of video on two cores. Paths are relative to the file.

```json
{
 "size": [1080, 1920], "fps": 30,
 "look": {"seam": 1048, "edge": "hard", "caption": "seam-charcoal", "accent": "#E0743C", "grain": 0},
 "presenter": {"src": "talk_bg.mp4", "matte": "talk_matte.mp4", "grade": "warm"},
 "captions": {"words": "words.json", "hook_end": 4.2, "off": [[12.0, 13.5]]},
 "shots": [
  {"t": 0,    "layout": "split", "top": {"src": "road.mp4", "in": 3.2, "zoom": [1.0, 1.06]}},
  {"t": 1.3,  "layout": "split", "top": {"scene": "counter", "kicker": "Motion sensor", "to": 100, "line": "checks every second"}},
  {"t": 5.0,  "layout": "full"},
  {"t": 7.1,  "layout": "split", "trans": "push", "top": {"scene": "article", "site": "…", "title": "…", "body": "…", "hot": "exact words"}},
  {"t": 13.5, "layout": "full", "trans": "leak"}],
 "overlays": [
  {"type": "arrow", "t": 0.5, "end": 1.3, "from": [300, 860], "to": [520, 560], "bend": 0.35},
  {"type": "chapter", "t": 13.5, "end": 15.5, "n": 1, "label": "Live scoring"}],
 "audio": {"music": "bed.mp3", "music_db": -21, "duck_db": -8, "sfx": "auto", "target": -14, "sfx_only": "sfx.wav"}
}
```

## look
`seam` 986–1085 · `edge` hard | fade · `caption` seam | seam-charcoal | sky | lime · `accent` for generated cards · `grain` 0.03–0.08 ·
`tag` `{"text": "TOPIC", "until": 35}` over a letterbox picture · `key_font` caps | light | slab · `hook_fx` true for the three treated looks ·
`two_y` fixes the height of two-line captions.

## shots
`t` start in seconds; a shot ends where the next begins. `trans`: cut (default) | push (top panel only) | leak (chapter) | flash.
| layout | Picture |
|---|---|
| `split` | `top` above the seam, speaker below |
| `full` | speaker full frame, lower half shaded; or `src` for any clip or photo; `z` 1.0–1.25 punches in; `drift` 0.01 creeps |
| `square` | letterbox 1080 × 1072 (`box` [1080, 1168] for the taller one); `src` or the speaker; `pip` true puts the speaker in the corner |
| `strip` | 16:9 on black |
| `card` | rounded floating clip on black, for proof interviews; add a `nametag` overlay |
| `scene` | a generated picture full frame |

The speaker is framed on the face by itself (each shot separately). `cx` 0.4 moves them left of centre, `head_top` sets the hair line in full frame.

**A picture source** is `{"src", "in", "speed", "zoom": [a, b], "focus": [x, y], "crop": [x, y, w, h], "grade", "pull": {"z": 3, "dur": 0.55}}`.
Grades: none, warm, cool, punch, dim, mono-dim, or any ffmpeg filter string. `{"need": "what to find"}` is an empty slot: a grey card in drafts, refused in a final.

## scenes
`counter`, `compare` and `phone` sit on the dark tech ground; `base` and `glow` (hex) recolour it, e.g. `"base": "#2A1A72", "glow": "#FF4FA0"` for a bright reel.
| Scene | Needs | Use for |
|---|---|---|
| `counter` | `to`, `line`; `from kicker pre post dec dur wave base glow` | a number that is said |
| `article` | `title body hot`; `site meta dark` | a source, re-set with its real words; `hot` gets the inverted marker |
| `phone` | `src` screenshot; `title kicker angle bg` | app screens |
| `compare` | `rows: [{name, v, show, win}]`; `title source base glow` | two or three real values |
| `year` | `text`; `src` object PNG | dates, prices |
| `word` | `text` with `*tinted words*`, `move` settle/words/unfold/step, `tint` violet/blue/green/lineup/sky/ink or a list of hex; `bg` | launch films |
| `product` | `src` PNG with alpha; `pw from focus angle turn title kicker bg` | hero shot that falls back from macro |
| `lineup` | `srcs` | every colour of the product |
| `set` | `color src text solids` | one-colour stage |
| `endcard` | `logo name line` | last card, hold 2.5 s or more |
| `poster` `slang` `paper` `info` `grad` | see 06 | events |

## overlays
Every overlay has `type`, `t`, `end` (default: end of the shot). `behind: true` slides it behind the speaker in a `full` shot (needs `matte`).
| type | Fields |
|---|---|
| `card` | `at` centre, `title`, `rows: [{title, sub, value, tint}]`, `fan` list of PNGs that fan out behind |
| `image` | `src at w angle r enter: pop/slide/rise/cut from behind` |
| `arrow` `ring` | `from to bend` · `at r arrow_from` (degrees the fat arrow comes from) |
| `mark` | `lines: [[x, y, w, h]]`, `mode` yellow/invert, `angle`: for text inside footage |
| `quote` | `text hot at` |
| `detect` | `box label: [line1, line2]`: only when a real detector or a clearly labelled illustration is meant |
| `chapter` | `n label` · `title3` `lead a b` · `nametag` `text at` · `label` any line of type: `text at role size color align` (left, center, right) |
| `follow` | `handle` (required, the real one), `photo` |

## captions
With `words` they are cut into phrases and placed by layout. To write them yourself, give a list:
`{"mode": "seam", "t", "end", "text", "style"}` · `{"mode": "two", "lead", "punch", "at2"}` · `{"mode": "key", "text", "font"}` ·
`{"mode": "power", "before", "word", "after", "color": "guest"}`. Set `"caption": "none"` on a shot to keep it clean.

## audio
`voice` defaults to the speaker clip. `music` is a file you have the right to use, or `"synth"` for a plain draft bed. `sfx` "auto" puts sounds on animated
things only; `"none"` or a list `sfx_list: [{"t", "name", "gain"}]` with whoosh, pop, tick, click, marker, swell, hit, riser, shutter, typing.
`sfx_only` writes a second file for posting with a trending track.
