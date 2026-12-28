# Pace and sound

## Pace targets
| Style | First change | Median shot | Middle half | Long holds |
|---|---|---|---|---|
| Explainer (measured, 5 reels) | 0.4–2.2 s, one at 3.5 s | 1.6–2.7 s | 1.1–2.8 s (list reel to 3.7) | up to 6–9.7 s, only with movement inside |
| Letterbox (measured, 3 reels) | 0.2–1.2 s, one at 5.3 s after an opening effect | 1.6–1.8 s | 0.8–2.7 s | 5–8.7 s, demo or a story line |
| Podcast (measured, 2 clips) | 0.6–1.6 s | 2.2–2.6 s | 0.8–3.8 s | up to 9.8 s on a strong answer |
| Apple grammar (measured, 1 film) | 1.2 s | 1.7 s | 1.2–2.3 s | 5–6 s demo |
| Samsung A grammar (measured, 1 film) | 1.7 s | 1.4 s | 0.9–2.0 s | 8–13 s scenes with action |
| Colour pop (measured, 1 film) | 0.2 s | 0.9 s | 0.8–1.4 s | 4 s |
| Event (from the user's feedback, not measured) | 0.4–0.8 s | 0.4–1.2 s | – | name 2.4 s, info card 4 s or more |
`qc.py` compares a finished video with these. The median matters more than the mean.

## Where cuts go
- **Explainers: on the first word of a phrase**, within a frame or two. Not on the beat.
- **Events and word cards: on the beat.** `beats.py song.m4a --click check.wav` lets the user hear whether the beats are right.
- About nine changes in ten are plain cuts. Save the leak for chapters and the push for "next picture, same thought".

## Speech
- `plan.py tighten` shortens pauses over 0.34 s and removes "um" and "uh". Listen to the joins.
- `reel.py` cuts rumble below 75 Hz, rounds off peaks and sets loudness. It does not remove noise: clean a noisy room first (`-af afftdn=nf=-25`), or record again.
- Do not speed a voice up past 1.08×.

## Mix
| Layer | Level |
|---|---|
| Whole video | −14 LUFS, true peak under −1 dB (measured references: −14.1 and −14.7) |
| Music under speech | about 15 dB below the voice (measured), a little up in gaps |
| Effect sounds | 6–10 dB below the voice |

## Effect sounds
- **None on plain cuts.** In the two reels measured, plain cuts had no added sound. Sounds go on things that move: a card pop, a marker, a leak, a counter, a cursor.
- `sfx: "auto"` follows that rule. Two effects closer than 0.06 s become one.
- The built-in sounds are synthesised, so there is nothing to license. Listen before sending: they were checked by level and spectrum, not by ear.

## Music
- Use a file the user has the right to use. For a trending track, export without music and with `sfx_only`, and add the track inside the app.
- `"synth"` is a plain bed for drafts. Tell the user it is a placeholder.
- Start the bed under the first word, drop it for one beat before the main reveal, end on a bar.
