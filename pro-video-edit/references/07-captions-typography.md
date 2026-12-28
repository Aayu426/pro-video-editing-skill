# Captions and type

Sizes are for a 1080 × 1920 frame. "Measured" values come from the reference reels (00); the rest is judgement.

## One video, one family, placed by layout
The explainer reels do use two kinds of caption in the same video, and the layout decides which one. That is a system, not a mix.
| Picture | Caption | Measured |
|---|---|---|
| split screen | one short boxed line centred **on** the seam | 38–43 px, box 58–61 px high |
| full-frame speaker, and the hook | two lines: light sans, then a wide serif italic | 64 px, then 60–100 px scaled to 660–790 px wide |
| letterbox | key words only, one style for the video | 72–117 px |
| podcast | small lead, huge condensed word, small trailing word | 46–50 px, 215–275 px |
| chapter | "#01" and a label chip | 186 px digits |

## Rules that come out of the measurements
- **No entrance animation on captions.** They cut on with the first word and cut off with the last. Motion belongs to the pictures. (Exceptions: the hook title
  and the podcast power word fade up.)
- 2–6 words, up to 27 letters, 0.5–1.4 s. Keep commas, full stops and question marks.
- Break where a person would breathe. Never leave "the", "a", "of", "to" at the end of a card.
- In the two-line caption the second line carries the meaning: "ye app / *har pothole ka*". It arrives with its own first word.
- One accent per card at most.
- The caption never sits on a chin. `reel.py` moves the two-line caption below the chin by reading the face.

## Safe area (judgement, Instagram, TikTok and Shorts)
Keep words out of the top 220 px, the bottom 380 px and the right 140 px below the middle. The seam and y 1050–1320 are safe.

## Legibility
- White text on video needs shade under it: `full` shots get it from the engine. On boxes the contrast is built in.
- `python scripts/palette.py --contrast FFFFFF 7E5F38` gives the ratio: 4.5 or more for captions, 3 or more for words over 60 px.
- Look at every still at 25 % size. If you cannot read it there, a phone viewer cannot either.

## Fonts in `assets/fonts` (all free, OFL)
| Role in edit files | Font | Used for |
|---|---|---|
| `caption`, `heavy` | Montserrat | boxed captions, chapter digits, hook title |
| `caption2`, `light` | Figtree | two-line captions, charcoal boxes |
| `serif` | Gelasio Medium Italic | second line. The references use a paid serif; this is the nearest free one |
| `ui`, `uibold` | Inter | cards, launch films, key words |
| `cond` | Anton | podcast power word, name tag |
| `mono` | JetBrains Mono | topic tag, labels |
| `hand` | Caveat | small hook line |
| `elegant` | Instrument Serif Italic | narrower alternative to the serif |
| Gujarati | Baloo Bhai 2, Hind Vadodara, Noto Sans Gujarati | chosen by script, no setting needed |
| Hindi | Hind | same |
`python -c "from rk import text; print(text.ROLES)"` inside `scripts/` lists every role.

## Gujarati, Hindi, Hinglish
- Text is shaped with HarfBuzz, so conjuncts and matras join correctly. Look at one still per word anyway.
- Hinglish in Latin letters reads fastest for a mixed audience: "ye app har pothole ka hisaab rakhti hai".
- Ask the user to check slang. Do not guess a spelling.
