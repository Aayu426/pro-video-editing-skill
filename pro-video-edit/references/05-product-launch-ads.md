# Product launch films

Three grammars, measured (00-measured-specs.md). Pick one, never mix. Work for the user's own product with their own words, logo and colours: no brand's
wordmark, slogan, font or footage.

## First questions (one message)
What is it, the one thing people should remember, who it is for, where it runs (reel 9:16 or site 16:9), date and price if they may be shown, product photos
(PNG with a clean cut-out, or plain background), brand colours, logo file. Never write a spec, price or claim that was not given.

## A. White card (Apple grammar)
Near-white ground, black type, one idea per card, product colours as the only colour.
| Beat | Time | Scene |
|---|---|---|
| Name | 1.2 s | `word` move settle |
| The feeling in one word | 1.4 s | `word` tint from the product's colours |
| All colours | 1.6 s | `lineup` |
| Feature card, then the feature | 1.5 s + 2.5–5 s | `word` move words, then `product` (falls back from macro) or a real clip |
| repeat for 2–4 features | | alternate card and picture, never two cards of the same move in a row |
| End | 2.5–3 s | `endcard` |
Tint with two or three hex values taken from the product (`"tint": ["#4E3F8E", "#9C73BA"]`). Light theme only; no shadows on type, no gradients on the ground.

## B. Bold word (Samsung A-series grammar)
Black cards and loud real life, on the beat. `word` with `"bg": "#000000", "move": "step"`: the word jumps in size every half beat. Run
`beats.py` first and put `beat` = 30 / BPM. People wear the product's colours; the room picks up one of them. White words sit centred over
the action. Median shot 1.4 s. One joke is allowed.

## C. Colour pop (Nokia grammar)
The world is grey and the product is not. Grade every clip down (`"grade": "hue=s=0.35,eq=contrast=1.06"`), protect the product colour with the mask recipe in
04, repeat that colour in one small prop. Macro, shallow focus, hands at work. Median shot 0.9 s. Two-line caps title at the end.

## One-colour set
`set` builds wall, floor and solids from one hex and stands the product on them. Good for bright, playful products and for a user with no studio.
Change the hue on the beat to run through the colours.

## Lengths
6 s: name, hero, end card. 15 s: name, two features, end card. 30 s: the full table with three features. 60 s only with real footage.

## Check
Read every card aloud: is it true, and did the user say it? Hero visible in the first 3 s. Same light direction in every product picture. Prices and dates
exactly as given. Paid claims ("best", "number one") need a source on screen.
