# Overlays and motion

Every overlay shows what the voice is saying at that moment, and lands on that word. If the sound were off, the pictures should still tell the story.

## What is in the kit, and when to use it
| Overlay | For | Note |
|---|---|---|
| `image` with `enter: slide`, `behind: true` | a person, a post, a phone, a product | slides out from behind the head; needs a matte |
| `card` | a result list from an app, three rows at most | springs in; the real app's words and values |
| `arrow` | "this goes there" | one per shot, starts at the thing being named |
| `ring` | "look here" on a screen recording | off after a second |
| `mark` | words in footage or on a page | yellow multiplies on light paper, invert for a card |
| `quote` | one real sentence with its source | mark 3 to 6 words |
| `detect` | computer vision | only a real detector's output, or say on screen that it is an illustration |
| `chapter` | numbered lists | with a light leak, nowhere else |
| `nametag` | who is speaking | on the `card` layout |
| `title3` | the hook of a story | behind the head, first 1.5 s |
| `follow` | the end | the user's real handle |

## Motion, in one paragraph
Things arrive fast and settle: a pop is a stiff spring that overshoots once to 111 % and is still in a third of a second. A panel push is slow-fast-slow over
0.42 s. A marker starts fast and slows down. Leaving is a cut. Nothing drifts for decoration; a slow push of 4 to 8 % on a still picture is enough. The curves
are in `scripts/rk/ease.py`; use them by name, do not type new ones.

## Mistakes to look for on stills
- text or a card on the face
- a card that repeats the caption
- two overlays arriving together
- more than one accent colour
- made-up numbers inside a card
- a graphic held past the sentence

## Rough interface, real content
A screenshot is usually too busy at phone size. Rebuild the part that matters as a `card` or `article` with the same words, large. Never rebuild it with better
numbers than the original.

## When the kit is not enough
For liquid metal, 3D, characters or a long animated diagram, build that scene with the `bang-motion` skill on a transparent or matching background, film it to
PNG frames or a clip, and place it as `src` or as an `image` overlay.
