# Setup, folders, ffmpeg

## Install
Arch Linux:
```bash
sudo pacman -S --needed ffmpeg python cairo fribidi
python -m venv ~/.venvs/pve && source ~/.venvs/pve/bin/activate
pip install numpy scipy opencv-python-headless pillow cairocffi fonttools      # render, study, plan, qc, beats
pip install onnxruntime                                                         # matte.py, bg_replace.py
pip install sherpa-onnx soundfile                                               # transcribe.py
```
In Claude's workspace: `pip install --break-system-packages …` with the same names.
Downloaded on first use, from GitHub releases, into `~/.cache/pro-video-edit`: the cut-out model (15 MB, Robust Video Matting, GPL-3.0) and the speech model
(about 480 MB for English). The face finder (YuNet, MIT) ships in `assets/models`. No GPU, no account.

## Folders
```
project/
  src/     originals, never changed
  work/    words.json, cut.mp4, cut_bg.mp4, cut_matte.mp4, study/, stills/
  edit.json
  out/     final.mp4, sfx.wav, cover.jpg
```

## Order of work
```bash
ffprobe -v error -show_entries stream=codec_type,width,height,r_frame_rate:format=duration -of compact src/talk.mp4
python scripts/transcribe.py src/talk.mp4 -o work/words.json
python scripts/plan.py tighten src/talk.mp4 work/words.json -o work/cut.mp4
python scripts/bg_replace.py work/cut.mp4 -o work/cut_bg.mp4          # optional
python scripts/plan.py draft work/cut_bg.mp4 work/cut_words.json -o edit.json
python scripts/reel.py edit.json --plan
python scripts/reel.py edit.json --stills 0.6,2,4.5,8 -o work/stills
python scripts/reel.py edit.json -o out/final.mp4
python scripts/qc.py out/final.mp4 --edit edit.json
```
A re-render after a small change: `--from 12 --to 18` for a look, then the whole file once.

## Fix sources first
```bash
# phone footage with a variable frame rate, or HEVC
ffmpeg -i in.mov -vf "fps=30,setsar=1" -c:v libx264 -preset veryfast -crf 15 -pix_fmt yuv420p -c:a aac -b:a 256k -ar 48000 -ac 2 out.mp4
# HDR phone footage to normal colours
ffmpeg -i in.mov -vf "zscale=t=linear:npl=100,tonemap=hable,zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p" -c:v libx264 -crf 15 -c:a copy out.mp4
# hum and hiss
ffmpeg -i in.mp4 -c:v copy -af "highpass=f=80,afftdn=nf=-25" out.mp4
# landscape to a tall crop round the subject: use "focus": [0.35, 0.4] on the source instead of cropping first
```

## Useful one-offs
```bash
ffmpeg -ss 4.2 -i out/final.mp4 -frames:v 1 -q:v 2 out/cover.jpg                               # cover picture
ffmpeg -i a.mp4 -i b.mp4 -filter_complex "[0:v][1:v]xfade=slideleft:duration=0.3:offset=4.7" x.mp4  # a transition outside the kit
ffmpeg -i out/final.mp4 -af loudnorm=I=-14:TP=-1:print_format=summary -f null -                  # loudness
```

## Export
`reel.py` writes H.264 High, yuv420p, AAC 48 kHz, fast start: right for Instagram, YouTube, TikTok, WhatsApp. `--crf 17` is the default; 20 for a small preview.
Send the original file, not a WhatsApp copy, when quality matters. For YouTube in 16:9 set `"size": [1920, 1080]`; for a feed post `[1080, 1350]`.

## Speed on two cores
| Step | Time for 60 s of video (scaled up from 24 s tests) |
|---|---|
| transcribe | about 15 s |
| cut-out | about 6 min |
| background | about 4 min |
| render | 1 to 2 min |
