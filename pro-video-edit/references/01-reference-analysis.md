# Taking a reference video apart

A reference gives rhythm and grammar. Read the numbers off the video; an estimate from a few screenshots is not a measurement (version 1 of this
skill made that mistake and got the cut rate, the seam and the caption boxes wrong).

## A. You have the file
```bash
python scripts/study.py ref.mp4 -o study/                                      # cuts to the frame, rhythm, one picture per shot, colours, loudness
python scripts/study.py ref.mp4 --at 12.3 --crop 0,980,1080,240 -o crop.png    # native pixels, for measuring type
```

## B. It only plays in a browser (Instagram, YouTube)
Open the reel in the user's browser, then load `scripts/browser_measure.js` with the JavaScript tool. Nothing is downloaded: frames are drawn to small
canvases and only numbers and contact sheets come back.
```js
await M.scan(0.12); M.rep()                 // cuts, mean, median, longest holds. 60–100 s of video takes several calls
await M.sheet(M.mid, 7, 114, 203)           // one frame per shot, then take a screenshot
await M.crop([[2.4, 0, 960, 1080, 220]], .5)// a caption at native size: [time, x, y, w, h] in a 1080-wide frame
await M.text(2.4, 200, 960, 680, 200)       // boxes of the text lines
await M.colour(2.4, [[540, 1500], [90, 300]])// hex values
await M.box(5.0, 5.6, 30, x, y, w, h, (r,g,b) => r > 240 && b < 90) // where a moving thing is in each frame: its easing
```
It works by seeking, so a hidden tab is fine. Instagram blocks pasted code: keep the text in `localStorage`, load it through a `blob:` script and
delete the key when done. Keep each call under about 40 s.

## C. What to write down
| Read | From | Use as |
|---|---|---|
| shots, mean, median, middle half, longest holds, first change | `study.py`, `M.rep()` | pace targets |
| what happens inside each hold over 4 s | the sheet | where holds are allowed |
| line between picture areas, face size | crops | `seam`, `box`, `cx`, `head_top` |
| caption font shape, size, colour, box, letters per card, seconds per card | crops at native size | `look.caption` |
| position of a moving thing per frame | `M.box` | easing in `rk/ease.py` |
| cloth, wall and lamp hex | `M.colour` away from highlights | set choice (11) |
| what is on screen for each sentence | sheet plus transcript | picture list (02) |
| loudness, peak, sound at cuts | file only | mix (09) |

Name the font only if letter shapes match. Say "close to X" when it is by eye.

## D. Turn it into a brief
"Kept: median shot 1.8 s, line at 55 %, boxed captions on the line, full frame on turning points. Changed: colours (from our clothes), fonts (free ones), every
word and picture." Then plan.

## E. Limits
- No faces, footage, logos, wordings or music from the reference in the user's video.
- One reel is a sample. Look at three before calling something a style.
- Label what is measured and what is a guess.
