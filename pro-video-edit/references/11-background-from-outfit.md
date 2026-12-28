# Set from the clothes

For a messy or plain room, for clips from different days that must look like one place, or when the user says "change the background to match my clothes".

## What the reference creators do (sampled colours are in 00)
- **@vaibhavsisinty: a different set per video, picked for the outfit.** Cream knit on charcoal brick with one lamp. Off-white on a wine wall. Burgundy on oak and
  cream. Blue on warm beige. Cream polo on beige, tone on tone. Inside one video every angle has the same room and light.
- **@yournishaant: one room, different clothes.** Amber lamp left, dark door right. Olive, rust and brown sit beside the lamp's colour; violet and royal blue
  stand against it.
- **Common to all ten:** the set is warm or neutral, never cool. Clothes are one plain colour. The room is softer and duller than the clothes. A lamp or a window is
  visible, on one side.
- **Lightness does the separating.** Cloth and wall are 19 to 80 L* apart (nine pairs, median 43). The closest pair, blue on beige, is held apart by hue.

## The choice `--bg auto` makes
| Clothes | Set | Why |
|---|---|---|
| Off-white | `burgundy` | light on deep |
| Cream, pale colours | `night-brick` | light on charcoal, one warm lamp |
| Maroon, dark red | `oak-day` | dark on light, plants as the opposite green |
| Rust, brick, orange-red | `amber-lamp` | neighbours, dark door for depth |
| Brown, olive, mustard, green | `amber-lamp` | same family, lighter wall |
| Mid blue, denim | `cream-soft` | cool on warm |
| Navy, royal, or light blue | `oak-day` | blue on oak and cream |
| Violet | `amber-lamp` | near-opposites |
| Black, charcoal | `oak-day` | on a dark wall the shoulders vanish |
| Mid grey | `night-brick` | the lamp brings life |
If cloth and wall end up under 20 L* apart, it takes the room with the largest gap and says so. `slate` is there for a cool look on request. The mapping for colours the
references do not wear (green, mustard, grey, black) is judgement.

## The bright rooms: `--mood bright`
The reference sets are warm and quiet. For a happy reel, a launch or a fest the user may want colour instead. `--mood bright` picks from five bright rooms: one loud
but light wall in the hue opposite the clothes, one accent in the clothes' own family, fresh green plants, daylight, a softer vignette.
| Clothes | Set | Why |
|---|---|---|
| Navy, blue, violet | `butter` | opposite hues, the person comes forward |
| Olive, khaki, green | `lilac-sun` | near-opposites; the marigold sofa repeats the warm side |
| Red, rust, brown | `sky-pop` | opposite temperature |
| White, cream, pale | `sunny-coral` | the clothes stay the lightest thing |
| Black, charcoal, grey | `mint-pop` | a light wall holds dark shoulders |
The same 20 L* check runs, among the bright rooms only. Pair a bright room with the `sunny` presenter grade and, for cards, a bright tech ground
(`"base": "#2A1A72", "glow": "#FF4FA0"`) and an accent taken from the room (the marigold `#FFB340` with `lilac-sun`).

## Do it
```bash
python scripts/bg_replace.py talk.mp4 --report                 # cloth, set, reason, gap (add --mood bright for the bright rooms)
python scripts/bg_replace.py talk.mp4 --check 3.0 -o check.jpg  # before and after of one frame: look at hair, shoulders, hands
python scripts/bg_replace.py talk.mp4 -o talk_bg.mp4            # whole clip; also leaves talk_matte.mp4 for `behind: true`
python scripts/bg_replace.py photo.jpg -o photo_bg.jpg          # stills work too
```
`--bg` takes `auto`, a room name, your own photo or video of a room, `#RRGGBB`, or `blur` (keep the room, soften it). Speed on two cores: cut-out about 5 frames a
second, compositing about 8. Run long clips after `tighten`, never before.

## Better than the drawn rooms: a real or generated photo
The eleven built-in rooms are painted by code and shown out of focus. They pass behind a person in a reel; they are not photographs. For a hero video, use a photo of a real
room, or an image model with:
"Empty cosy home studio, no people, vertical 9:16, camera at chest height, background softly out of focus. Walls {hex and name}, oak shelves, one linen
floor lamp on the {left/right} glowing warm, soft window light from the same side, one green plant, one small object in {accent}. Muted, natural, no text, no logos."
One picture per video, used for every angle. Put the lamp on the side where the face is brighter. `--blur 0` if it is already soft.

## What the compositor does
Cut-out with Robust Video Matting (remembers earlier frames, so edges do not flicker) → the soft edge takes the colour from just inside the person, so no
halo of the old room → the person moves a quarter of the way to the new light → the set spills slightly over the edge → the set creeps in 2 % so it is not a frozen photo.

## Look for
- [ ] hair and shoulders at 200 %: no light rim from the old room
- [ ] hands, mic, cup, laptop still there. The model keeps people; objects held away from the body can go. If so use `blur`, or film again closer
- [ ] three frames in a row: no flicker
- [ ] in greyscale the outline still reads
- [ ] same set and grade on every clip of the video

Film for it: plain wall, one and a half metres from it, light from one side, nothing in the hands that leaves the body's outline, no motion blur.

A new room is a set, not a claim. Do not place the user somewhere they were not (a company's office, a stage, a landmark).
