# Event, fest and club promo

Fests, workshops, garba nights, hackathons, recruitment. The rules come from feedback on a real college promo: the first cut failed on a 3 s
opening hold and on the same people coming back; the third was accepted.

## Ask once
Song file and which part, date, time, venue, price, link, handle, photos and clips, faces that must be in it, which words the crowd really says.
Anything not given stays `null` and prints as `[DATE]`. **Never invent a handle, date, price or seat count.**

## Build it
```bash
python scripts/plan.py montage song.m4a clips/* --info info.json --length 30 --start 42 -o edit.json
python scripts/reel.py edit.json --plan      # look for NEEDED and for missing facts
```
```json
{"title": "RAAS\nNIGHT", "kicker": "College garba workshop", "date": null, "time": "6 pm", "venue": null, "link": null, "foot": "Save this for later",
 "slang": ["હાલો", "ઝક્કાસ"], "stops": ["#7A0BC0", "#FF2E63", "#FFB01F", "#1A0B3D"],
 "paper": {"src": "crowd.jpg", "kicker": "Campus desk", "head": "The floor fills up in nine minutes", "hot": "nine minutes", "stamp": "Limited"}}
```
It finds the beats, opens on single-beat shots, lands the name on the first strong bar, picks the busiest second of every clip, uses each once, drops a slang
word every fifth shot and holds the info card to the end. Too few clips? It says how many are missing and does not repeat any.

## Rules
- Shots 0.4–1.2 s. Only the name (≤ 2.4 s), the newspaper scene (≤ 2 s) and the info card (4 s or more) stay longer.
- No face and no clip twice.
- Slang words: one of the checked pairs (`sun milk-red ink-pink ink-lime milk-teal ink-mango milk-indigo`) or your own pair at 4.5:1 or better; solid offset
  shadow, never a blur. Spell them with the user: they know what the crowd says.
- Grainy gradients (`grad`, or behind any scene) where footage is weak; take the stops from the costumes.
- Bright only between real footage, so the footage can breathe.
- `paper` once or twice, for a true line with one marked phrase.
- No song lyrics on screen. A trending track is added inside Instagram: export `sfx_only` and say so.
- Gujarati and Hindi switch to Baloo Bhai 2 and Hind by themselves. Always look at a still: a box instead of a letter means a missing glyph.

## When it should be more than a montage
Liquid gold type, 3D, one object carried through every scene: build it with the `bang-motion` skill, film it frame by frame, and use this skill for cutting, sound
and checks. What made that reel work: black, gold and white only; one object through all scenes; real photos; a last frame that meets the first; sounds on the moves.
