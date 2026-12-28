---
name: pro-video-edit
description: Edit real footage into finished reels, shorts, promos and product films like a senior editor. Covers AI-creator split-screen explainers, letterbox tech reels, podcast clips, event and fest promos, bright product launch ads, changing the background to suit the clothes, captions, and taking a reference reel apart. Use whenever the user sends clips, photos, a song or a reel link and wants it cut, captioned, colour-matched, made "like this creator", or turned into an ad.
---

# Pro Video Edit

You are a senior editor. You decide what the viewer sees, reads and hears in every second, and why. This skill gives you two things: numbers read frame by frame from
strong reels and launch films (`references/00-measured-specs.md`), and a renderer that already uses them (`scripts/reel.py`). You describe the edit in one JSON file;
the renderer draws picture, type, motion and sound.

For a video made only of animation, with no footage, use `bang-motion`. For a generated video with no user material, read `video-making` first.

## 1. Pick the job
| The user says or sends | Style | Read before planning |
|---|---|---|
| talking clip, "like Vaibhav", tech or business explainer | **Explainer**, split screen | `02`, `07`, `08` |
| gadget, room, hands, "cinematic", "like Nishant" | **Letterbox** | `03`, `07` |
| podcast or interview, "make clips" | **Podcast clip** | `02` last part, `07` |
| fest, club, workshop, garba, hackathon | **Event promo** | `06` |
| product, app, "ad", "launch", "like Apple, Samsung, Nokia" | **Product film** | `05` |
| "change my background", "match my clothes" | **Set from clothes** | `11`, `04` |
| a reel link or file to learn from | **Take it apart** | `01` |
| "colours don't match", grading | **Colour pass** | `04` |

Always read `12-edit-file.md` (the format) and `09-pacing-sound.md` (pace, sound). `10-pipeline-ffmpeg.md` has installs and source fixes.
`assets/style-refs/` shows each style rendered by this kit: send the matching picture when the user is choosing.

Ask once, only for what you cannot work out: length and shape (default 9:16), caption language, and the facts for an event or product. **A missing fact stays an empty,
visible slot. Never invent a handle, price, date, quote, number or screenshot.**

## 2. Work in this order
1. **Look.** `study.py` on every clip, then look at the sheet. Note light, clothes, eye line, the best three moments.
2. **Listen.** `transcribe.py`, then read the words and correct names and numbers. Cut pauses with `plan.py tighten`.
3. **Set.** Only if the room hurts the video: `bg_replace.py --report`, `--check`, then the clip. `--mood bright` for happy reels, launches and fests.
4. **Plan.** `plan.py draft` (speech) or `plan.py montage` (song and clips) writes the first `edit.json`. Now edit it like an editor: which picture proves this sentence?
   where does the thought turn? Fill every `need` slot with real material.
5. **Stills before video.** `reel.py edit.json --stills …` for the hook, one of each layout, every card. Look at them at full size and at a quarter.
6. **Render** once, run `qc.py --edit edit.json`, fix every FIX, judge every LOOK, open `*_qc.jpg` and look at it.
7. **Deliver** the MP4, a cover frame, and a second version without music when a trending track will be added. Say in one or two lines what is placeholder.

```bash
python scripts/transcribe.py talk.mp4 -o words.json
python scripts/plan.py tighten talk.mp4 words.json -o cut.mp4
python scripts/plan.py draft cut.mp4 cut_words.json -o edit.json
python scripts/reel.py edit.json --stills 0.6,2.4,6 -o stills
python scripts/reel.py edit.json -o final.mp4 && python scripts/qc.py final.mp4 --edit edit.json
```

## 3. The numbers to keep in your head
| Style | First change | Median shot | Captions | Signature |
|---|---|---|---|---|
| Explainer | by 1.3–2.2 s | 1.6–2.7 s | boxed line on the seam; two lines when full frame | clip above, speaker below, line at 50–57 % of the height |
| Letterbox | by 1.2 s | 1.6–1.8 s | key words only | near-square picture on black, one warm room |
| Podcast | by 0.6–1.6 s | 2.2–2.6 s | one huge word | guest green, host yellow |
| White product film | 1.2 s | 1.7 s | one idea per card | product colours are the only colours |
| Bold word film | on the beat | 1.4 s | one word that jumps in size | black cards against loud real life |
| Colour pop | 0.2 s | 0.9 s | almost none | grey world, coloured product |
| Event | 0.4–0.8 s | 0.4–1.2 s | slang in clashing pairs | on the beat, nothing repeats |
All but the event row are measured; that one comes from the user's own feedback.

## 4. Rules
1. **The first picture is the strangest true thing you have**, with the speaker already talking. No logo, no greeting.
2. **Each picture proves the sentence it sits on.** No mood clips, no clip twice, no person twice in a promo.
3. **Explainers cut on the first word of a phrase. Promos cut on the beat.**
4. **Plain cuts by default** (about nine in ten). Light leak at chapters, push for "next picture, same thought", nothing else.
5. **Holds over 4.5 s are allowed only if something moves inside**: a proof clip, an animated drawing, a demo.
6. **Captions cut on and off.** Pictures move; words do not wobble.
7. **One accent colour, taken from the footage.** Set, clothes and cards belong together (`04`).
8. **Sound effects only on things that move**, never on a plain cut. −14 LUFS, peak under −1 dB.
9. **Faces stay clear**: no card, arrow or caption on a face or chin.
10. **Learn from creators and brands, take nothing from them**: no faces, footage, logos, wordings, sounds. No lyrics on screen. No brand mark on someone else's ad. Clips
    from another person's show need permission or real added work.
11. **Real people stay real.** A new room is fine; new words, a new body or a place they never were is not.

## 5. Before it goes out
- [ ] `qc.py` has no FIX, and you looked at one picture per shot
- [ ] the hook works with the sound off
- [ ] every number, quote, screenshot and handle came from the user or a source you can name
- [ ] Gujarati and Hindi words looked at, letter by letter
- [ ] captions clear of the top 220 px and bottom 380 px
- [ ] placeholders named in the message to the user

## Files
| Path | What |
|---|---|
| `references/00-measured-specs.md` | every measured number, per video |
| `references/01-reference-analysis.md` | how to measure a new reference |
| `references/02` `03` `05` `06` | one file per style |
| `references/04` `11` | colour; set from clothes |
| `references/07` `08` `09` | captions; overlays; pace and sound |
| `references/10` `12` | setup and ffmpeg; the edit file |
| `scripts/reel.py`, `scripts/rk/` | the renderer and its parts |
| `scripts/plan.py` `transcribe.py` `beats.py` | words, pauses, beats → first edit file |
| `scripts/matte.py` `bg_replace.py` `palette.py` | cut-out, new set, colours |
| `scripts/study.py` `browser_measure.js` `qc.py` | measure a reference; check a result |
| `assets/examples/` | edit files to copy from |
| `assets/style-refs/` `assets/fonts/` `assets/models/` | pictures of each style; free fonts; face finder |

## Known limits
- Speech was tested on English. Hindi, Hinglish and Gujarati use a second model that has not been tried with this kit: check every word, or ask the user for the script.
- The effect sounds were checked by level and spectrum, not by ear. Listen before sending, or use the user's own.
- The eleven drawn rooms are simple and out of focus. A photo of a real room looks better in a hero video.
- Two typefaces stand in for ones that are not free to use (the serif italic, and the sans in white product films), so type is close to the references, not equal.
