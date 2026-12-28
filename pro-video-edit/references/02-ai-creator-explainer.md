# AI-creator explainer (split screen)

A person explains something in 45–150 s while the top half proves every sentence. Layout, type and timing below are measured
(00-measured-specs.md); `reel.py` already uses them as defaults.

## Build it
```bash
python scripts/transcribe.py talk.mp4 -o words.json            # --lang hi or gu for Hindi, Hinglish, Gujarati
python scripts/plan.py tighten talk.mp4 words.json -o cut.mp4  # pauses and "um" out
python scripts/bg_replace.py cut.mp4 -o cut_bg.mp4             # only if the room is poor; writes cut_matte.mp4 too
python scripts/plan.py draft cut_bg.mp4 cut_words.json -o edit.json
```
Read the draft as an editor: rename misheard words, move a shot when the thought turns earlier, then fill each `need` slot. Then `--stills`, look, render, `qc.py`.

## The structure
1. **0–5 s, hook.** The claim in one sentence, with the strangest real picture on top. Two-line captions. 3 or 4 pictures. First change by 1.3–2 s.
2. **5–12 s, proof.** Someone else confirms it: interview clip in a `card`, headline in an `article`. This is where a long hold is allowed.
3. **Body.** One sentence, one picture. A turning-point line ("but", "here is how", "the reason", "now imagine") goes full frame every 8–15 s.
4. **Lists** get a `chapter` mark per item, under a light leak. Nothing else gets a leak.
5. **Last 3 s.** Full frame, one line, `follow` chip with the real handle.

## What goes on top (choose by the sentence)
| The voice says | Show |
|---|---|
| a number | `counter`, landing on the word |
| "X said", "a report" | `article` or `quote` with the real sentence, key words marked as they are spoken |
| an app or tool | the real screen recording, or `phone` with a real screenshot |
| a person | their photo or clip; cut-out `image` that slides in, with an `arrow` |
| more, less, faster | `compare` with the two real values |
| a place or thing | footage of exactly that, not a mood clip |
Screenshots, quotes, numbers and faces must be real. If one is missing, leave the slot empty and say so.

## Shot craft
- Cut on the first word of the phrase. `qc.py` checks it.
- Change one half at a time; let the other run.
- Two full-frame shots in a row differ in size (`z` 1.0 then 1.14).
- Tilted phone or posts go **behind** the head (`behind: true`), so the speaker stays in the room with them.
- A clip never appears twice.

## Filming advice to give the user
Vertical, chest and hands in frame, hair-to-chin about a quarter of the frame height, eyes near the top third, a plain light in front, a metre and a half to
the wall, 30 fps, mic near the mouth. A tight landscape shot makes the face too big for full-frame lines.

## Podcast clip
1080 × 1350 or 1080 × 1920. Punch between speakers on the turn of talk; mean shot 2–3 s. `power` captions: guest green, host yellow, bad news red. B-roll or a
drawn graphic when an idea needs a picture. End on the line that answers the question, not on the applause.
**Permission:** a clip from someone else's show needs their permission, or real added work (your comment, sourced cards, a comparison). Captions on
someone's episode are not enough, and platforms demote it. Ask which it is before cutting.
