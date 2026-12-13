# The look, in numbers

These are the rules the planner and the scorecard use. They were measured frame by frame on the
first three minutes of three premium documentary-style YouTube edits, then written down as ranges.
No footage, frames, music or words from those videos are in this repo. Only the numbers.

## Cuts and pace

| Rule | Number |
|---|---|
| Every cut lands before the next word | 1 to 3 frames early (the default is 2) |
| Transitions between shots of you | none: hard cuts only. A 3 to 6 frame warm light-leak only on big scene changes in the first 3 minutes |
| Shot length, first 3 minutes | 1.5 to 3 s |
| Shot length, after that | 3 to 8 s, longer talking runs are fine |
| Graphics a minute, first 3 minutes | about 9 to 10 |
| Time on full-screen graphics, first 3 minutes | 34 to 52% |
| After 3 minutes | about 5 to 7.5 graphics a minute, a third to a half of the time |
| Frame rate | 25 frames a second |

The second angle: a closer crop of you (default 1.3 times) cut in between sentences. A real second
camera at three-quarter is better.

The one word: the word people need to remember gets the only big camera move on the A-roll, a hard cut
2 frames before it into the close crop and a fast push to 1.5 times (half the move in about 0.12 s),
held up to 2.6 s. Every other shot drifts 3%. The line holding the word stays on your face.

Vertical (9:16, `size` [1080, 1920]): windows, lists and the serif second voice sit in a panel across the top
(`panel`, 0.38 of the frame) with a gold line under it, and your footage moves down (`drop`, 0.21) and stays sharp
and full width below, so the cuts between your wide frame and the closer crop keep going under it. Text in the
panel starts below the top 13% of the frame, where phone apps put their own buttons. Number and stage graphics stay
full screen. `"split": "off"` brings back the landscape behaviour.

## The menu (one per spoken line)

| Device | When the planner picks it |
|---|---|
| face | honest or personal lines, short lines, and when the minute's graphics are spent |
| serif | the key words of a line type on beside you in an italic serif, each word on its spoken word |
| list | three or more short items in a row stack beside you, one per item |
| stage | a big claim or a question: near-black stage, one glow, the line large |
| number | any spoken number of 10 or more (or a percent, a price, a "5x"): chrome digits count up and land on the last syllable, a gauge fills around them |
| cards | "step two", "three things": glass cards with a lit icon each. Step cards come back at every new step with the current one lit |
| window | a line about an app, a screen, a search or a prompt: a framed app window on a blurred copy of your room, typing |
| twin | a situation ("I spent a week...", "you open it and..."): your illustrated twin under a spotlight, with a slow push or pull, dust in the light, blinks |

## Look

- Stages are near black (default `#121113`), lit by one soft glow in the accent colour. The darkest
  1% of a stage should be 0.04 or darker on a 0 to 1 scale.
- Two type voices only: the italic serif for words people say, the sans for labels and UI. Sentence
  case. No boxes behind text. Text never sits over the face.
- After text lands it stays still. Cameras move on pictures, not on words.
- Film grain on everything, darker edges on the A-roll.

## Sound

- Silence is the default. At most 1 in 4 graphics gets a sound.
- One low impact in the first half second.
- Before the biggest reveal of each minute, the music drops out for about 2.5 s while you keep
  talking, and a low boom with a short swell lands on the reveal.
- The first card stage can get a bell over the boom.
- The bed sits about 20 dB under your voice and dips a little more while you talk.
- Master: -14 LUFS integrated, -1.5 dBTP true peak.

## Delivery (the part only you can do)

- Long runs: under 20 pauses of 0.12 s or more a minute, and no pause before a reveal. The picture
  and the music do the pausing.
- The finished edit runs about 208 to 238 words a minute.
