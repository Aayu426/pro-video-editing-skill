# Pro Video Editing Skill

A skill for Claude that turns raw clips, photos and a voice recording into a finished video: captions, motion graphics, cuts, a new background, sound and export.

You say what you want in plain words. Claude plans the edit, writes it to one JSON file, and the renderer in this repo draws the MP4. It runs on a normal laptop with Python and ffmpeg. No GPU and no paid service are needed for the rendering.

| Reel from 4 still photos | Split-screen explainer | Product film |
|:---:|:---:|:---:|
| <img src="docs/photo-reel.gif" width="230" alt="Reel made from photos of galaxies, a rocket, coffee and a cat"> | <img src="docs/explainer.gif" width="230" alt="Explainer with graphics on top and a speaker below"> | <img src="docs/product-film.gif" width="230" alt="Product film with words and a blue phone"> |
| [with sound](docs/photo-reel.mp4) | [with sound](docs/explainer.mp4) | [with sound](docs/product-film.mp4) |

The three videos above were made by the code in this repo. The voice, music and products in them are test material.

**Contents:** [What it can do](#what-it-can-do) · [Install](#install) · [Use it with Claude](#use-it-with-claude) · [Use it without Claude](#use-it-without-claude) · [The styles](#the-styles) · [Background from your clothes](#background-from-your-clothes) · [The edit file](#the-edit-file) · [How it was designed](#how-it-was-designed) · [Files](#whats-in-the-folder) · [Limits](#known-limits) · [Credits](#credits-and-licences)

## What it can do

- **Seven styles:** explainer, podcast clip, letterbox tech reel, event promo, and three kinds of product film.
- **Captions** in English, Gujarati and Hindi script, placed by layout and kept off the speaker's chin.
- **Motion graphics:** number counters, article cards with marked words, phone screens, comparisons, arrows, rings, chapter marks, quotes, follow chip.
- **New background from your clothes:** it cuts you out, reads the colour of your outfit and picks a room that suits it.
- **Cuts in the right place:** on the first word of a phrase for talking videos, on the beat for event promos.
- **Sound:** music that drops under the voice, effects on things that move, loudness set to −14 LUFS.
- **Reference study:** measures the cuts, pace, colours and loudness of a video you like.
- **Quality check:** compares the finished video with target numbers and reports PASS, LOOK or FIX.

## Install

### 1. Give the skill to Claude

**Claude app:** download [`pro-video-edit.zip`](pro-video-edit.zip) and upload it as a skill in Claude's settings.

**Claude Code:**
```bash
git clone https://github.com/Aayu426/pro-video-editing-skill.git
mkdir -p ~/.claude/skills
cp -r pro-video-editing-skill/pro-video-edit ~/.claude/skills/
```

### 2. Install what the scripts need

Arch Linux:
```bash
sudo pacman -S --needed ffmpeg python cairo fribidi
python -m venv ~/.venvs/pve && source ~/.venvs/pve/bin/activate
pip install -r pro-video-editing-skill/requirements.txt
```

Ubuntu or Debian: use `sudo apt install ffmpeg python3-venv libcairo2 libfribidi0` for the first line. The rest is the same.

The cut-out model (about 15 MB) and the English speech model (about 480 MB) download from GitHub the first time you use them.

### 3. Check that it works

```bash
cd pro-video-editing-skill/pro-video-edit/assets/examples
python ../../scripts/reel.py photo-reel.json -o test.mp4
```
You should get the coffee-and-cat reel shown at the top.

## Use it with Claude

Attach your files and say the style. For example:

> AI-creator style. Here is my 60-second clip. Change my background according to my outfit. My handle is @...

| You want | Say |
|---|---|
| A talking reel with graphics | "AI-creator style" |
| Clips from a long talk | "podcast clip" |
| A gadget or hack video | "cinematic letterbox" |
| A fest or workshop promo | "event promo", plus the song, clips, date and venue |
| A product ad | "product ad", then "Apple style", "Samsung style" or "Nokia style" |
| A new room behind you | "change my background according to my outfit" |
| To copy the feel of a video | "study this reference first", plus the file or link |

Facts you leave out appear as `[DATE]`, `[VENUE]` or an empty slot. The skill is told never to invent a price, handle, quote or screenshot.

## Use it without Claude

Every step is a normal command. Run them from the `pro-video-edit` folder:

```bash
python scripts/transcribe.py talk.mp4 -o words.json               # 1. words with times
python scripts/plan.py tighten talk.mp4 words.json -o cut.mp4     # 2. cut long pauses and "um"
python scripts/bg_replace.py cut.mp4 -o cut_bg.mp4                # 3. new background (optional)
python scripts/plan.py draft cut_bg.mp4 cut_words.json -o edit.json   # 4. first plan
python scripts/reel.py edit.json --stills 0.6,2.4,6 -o stills     # 5. look at a few frames
python scripts/reel.py edit.json -o final.mp4                     # 6. render
python scripts/qc.py final.mp4 --edit edit.json                   # 7. check
```

The draft in step 4 leaves slots marked `need` where a picture is missing. Fill those in before you render.

For an event promo, one command makes the first cut from a song and a folder of clips:
```bash
python scripts/plan.py montage song.m4a clips/* --info event-info.json -o edit.json
```

## The styles

### Explainer
The proof is on top, the speaker is below, and a short caption sits on the line between them. The speaker fills the frame for the important lines.

![Explainer style](pro-video-edit/assets/style-refs/01-explainer.jpg)

### Podcast clip
One huge word per line: green for the guest, yellow for the host, red for bad news.

![Podcast style](pro-video-edit/assets/style-refs/02-podcast.jpg)

### Letterbox tech reel
A near-square picture on black. Only key words appear on screen.

![Letterbox style](pro-video-edit/assets/style-refs/03-letterbox.jpg)

### Product films
**White card:** one idea at a time, and the product brings the colour.

![White product film](pro-video-edit/assets/style-refs/04-white-product-film.jpg)

**Bold word:** a word that jumps in size on the beat, and sets in a single colour.

![Bold word film](pro-video-edit/assets/style-refs/05-bold-word-and-colour-set.jpg)

**Colour pop:** everything is grey except the product.

![Colour pop film](pro-video-edit/assets/style-refs/06-colour-pop.jpg)

### Event promo
Cuts on the beat, local-language words in strong colours, and no clip used twice.

![Event style](pro-video-edit/assets/style-refs/07-event.jpg)

### Overlays you can use in any style
![Overlay kit](pro-video-edit/assets/style-refs/08-overlays.jpg)

## Background from your clothes

`bg_replace.py` cuts the person out, finds the main colour of the clothes, and picks a room where they stand out.

![The same frame in the bright rooms](pro-video-edit/assets/style-refs/09-set-from-clothes.jpg)

| Clothes | Room it picks |
|---|---|
| Off-white | deep wine wall |
| Cream, pale colours | charcoal brick with a warm lamp |
| Black, charcoal, maroon | cream wall and oak |
| Mid blue, denim | warm cream |
| Navy, royal or light blue | cream wall and oak |
| Rust, brown, olive, green, violet | khaki wall in lamp light |

If the clothes and the wall turn out too similar in brightness, it switches to the room with the biggest difference. You can also pass your own photo of a room with `--bg room.jpg`.

For happy reels, launches and fests, add `--mood bright`. It picks one of five bright rooms instead, with the wall in the colour opposite the clothes:

| Clothes | Bright room |
|---|---|
| Navy, blue, violet | `butter`: butter-yellow wall, terracotta shelf |
| Olive, khaki, green | `lilac-sun`: lilac wall, marigold sofa |
| Red, rust, brown | `sky-pop`: sky-blue wall, sunflower shelf |
| White, cream | `sunny-coral`: coral wall, teal sofa |
| Black, charcoal, grey | `mint-pop`: mint wall, coral sofa |

```bash
python scripts/bg_replace.py talk.mp4 --mood bright --report
python scripts/bg_replace.py talk.mp4 --mood bright -o talk_bg.mp4
```

## The edit file

A whole video is described in one JSON file. This is a complete, small one:

```json
{
  "size": [1080, 1920], "fps": 30, "dur": 4.5,
  "shots": [
    {"t": 0,   "layout": "square", "src": {"src": "photos/coffee.jpg", "zoom": [1.0, 1.15]}},
    {"t": 2.0, "layout": "scene", "scene": "word", "text": "Coffee *first*", "tint": ["#D9482B", "#E8A04C"], "move": "words"}
  ],
  "captions": [{"mode": "key", "t": 0.3, "end": 2.0, "text": "good morning"}],
  "audio": {"music": "synth"}
}
```

`t` is the second a shot starts, and it runs until the next one. Every layout, scene, overlay and caption option is listed in [`12-edit-file.md`](pro-video-edit/references/12-edit-file.md). Ready-made files are in [`assets/examples`](pro-video-edit/assets/examples).

## How it was designed

The defaults come from measuring published videos frame by frame: 10 reels featuring or made by two Indian tech creators, and 4 phone launch films. Only timing, layout, type sizes and colours were read. No footage, faces, logos or wording from them is in this repo.

| Style | Typical shot length (median) | What stood out |
|---|---|---|
| Explainer | 1.6–2.7 s | captions switch on and off without animation |
| Letterbox | 1.6–1.8 s | text only on key words |
| Podcast | 2.2–2.6 s | long holds only on strong answers |
| White product film | 1.7 s | one idea per card |
| Bold word film | 1.4 s | words step in size on the beat |
| Colour pop | 0.9 s | very little strong colour outside the product |

The event numbers are different: they come from feedback on a real college promo. All measurements, with what is judgement and what is measured, are in [`00-measured-specs.md`](pro-video-edit/references/00-measured-specs.md).

## What's in the folder

```
pro-video-edit/
  SKILL.md              the instructions Claude reads first
  references/           13 short guides: measurements, each style, colour, captions, sound, setup
  scripts/
    reel.py, rk/        the renderer and its parts
    transcribe.py       speech to words with times
    plan.py             cuts pauses, drafts an edit, builds beat-cut montages
    bg_replace.py       new background chosen from the clothes
    matte.py            person cut-out
    palette.py          colours from frames, contrast check
    beats.py            tempo and beats of a song
    study.py            takes a reference video apart
    browser_measure.js  the same for a video that only plays in a browser
    qc.py               checks a finished video
  assets/
    examples/           edit files you can run or copy
    style-refs/         the style pictures shown above
    fonts/, models/     free fonts and the face finder
docs/                   the demo videos
pro-video-edit.zip      the same folder, ready to upload to Claude
```

## Speed

On a two-core machine without a GPU, 60 seconds of video takes about 1 to 2 minutes to render. A new background adds about 10 minutes. These are scaled up from 24-second tests.

## Known limits

- Speech-to-text was tested on English only. Hindi and Gujarati use a second model that has not been tested here, so check every word.
- The sound effects are synthesised, and were checked by level, not by ear.
- The built-in rooms are simple drawings shown out of focus. A photo of a real room looks better.
- The cut-out keeps people. Objects held away from the body can disappear.
- The built-in music is a plain placeholder. Use a track you have the rights to.

## Please use it fairly

Get permission before you edit other people's footage or clip their podcast. Don't put a real person somewhere they never were, or put words in their mouth.

## Credits and licences

| What | From | Licence |
|---|---|---|
| Coffee photo | Rachel Michetti, courtesy of Pikolo Espresso Bar | CC0 |
| Cat photo | Stefan van der Walt | CC0 |
| Rocket photo | SpaceX | public domain |
| Galaxies photo | NASA, Hubble | public domain |
| People and office footage | [Intel sample videos](https://github.com/intel-iot-devkit/sample-videos) (the smiling parts of the head-pose clips, played forward then back); cropped, graded, background replaced, graphics and a computer voice added | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Fonts | listed in [`FONTS.md`](pro-video-edit/assets/fonts/FONTS.md) | SIL Open Font License 1.1 |
| Face finder (YuNet) | [OpenCV Zoo](https://github.com/opencv/opencv_zoo) | MIT |
| Cut-out model (Robust Video Matting) | downloaded on first use, not included | GPL-3.0 |

The four photos come from the [scikit-image](https://github.com/scikit-image/scikit-image) sample data. The people in the demo footage have no connection to this project.

By [Aayush Pachchigar](https://github.com/Aayu426).
