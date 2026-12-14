# Make your phone video look like a premium documentary edit

Free, MIT, no account, no API key. Paste this into Claude Code:

```
https://github.com/joshpocock/luxury-doc

Install this skill, run python scripts/doctor.py and the selftest, open the selftest contact sheet and check it, then confirm /luxury-doc works.
```

The dark, gold, documentary look used to take a professional editor or hours of tutorials, then
the same hours again on every video. Claude can now plan that edit from your own words and build it
on your computer. The only optional extra is the twin pictures, made in any image tool you already
use (many have a free tier).

## 1. What the install does

Claude clones it into your skills folder, then:

- `python scripts/doctor.py` checks Python, ffmpeg, Node.js 20+, faster-whisper, the pinned
  renderer and free disk, and prints the one line to install anything missing on Windows or a Mac
  ([references/setup.md](references/setup.md)). It ends with `DOCTOR PASS`.
- `python scripts/selftest.py` edits a 10 second test card with a tone (no footage of anyone) through
  every step, saves `selftest-sheet.jpg` (six frames of the result) and prints where it is, and ends
  with one line, `SELFTEST PASS`. Open the sheet: you should see a dark stage with a line of text typing
  on, chrome digits counting to 31,000 in a gold ring, and the colour-bar test card at two sizes (the
  wide frame and the closer crop). If you see those, your computer can do it.

**A real run** (a 40 second take, edited by this skill, draft quality, nothing touched up):

| The second voice beside you | A number gets its own moment | Your illustrated twin |
|---|---|---|
| ![serif line typing beside the speaker](assets/run-1-second-voice.jpg) | ![chrome 23M landing in a gold ring](assets/run-2-chrome-number.jpg) | ![illustrated twin under a spotlight](assets/run-3-twin.jpg) |

**How long the first win takes, measured on Windows 11:** 10 to 20 minutes, most of it waiting.
The install and `doctor.py` take about 1 minute and the selftest 0.5 to 5 minutes (23 s on a Mac
mini, 1.5 to 5 minutes on a busy Windows PC). Then a 40 second clip of
yours: transcription about 1 minute, build half a minute, and a draft render of 1.5 minutes on a quiet
computer, up to 7.5 minutes on a busy one (four test runs, 2026-11-14 and 15). Then the time it takes
you to read a one-page plan. The very first run also downloads the renderer, a browser and the speech
model once (under 1 GB), so add that on a slow connection.

### Before you run

- **Only your own face.** Edit videos of you, and make the twin from your own photos. Never another real person.
- **Music you have the rights to.** None is included. Without your own track you get a plain placeholder pad that is fine for a draft, not for publishing.
- **Disk space.** Keep 2 to 5 GB free for the first render (the doctor checks it).
- **Nothing is posted.** The finished video is a file on your computer. Uploading is your step.

**Words used below.** `JOB` is a folder the skill makes for one edit, for example `edits/first`.
Everything for that video lives in it: the plan, your settings, the renders. In the examples,
`videos/my-take.mp4` stands for **your** video file; use your own path.

## 2. Film for the look

The edit can only darken and frame what you give it. Most of the look is decided before you press
record.

**Framing.** A medium shot: the bottom of the frame at your belt or the desk, both hands in the shot.
Your face takes up about a quarter of the frame height, eyes about a third of the way down. Sit a
little to one side so there is empty space for the text on the other side.

**The room.** Film in a real room, not against a blank wall. Sit 2 metres or more from the wall
behind you so it falls soft.

- A warm lamp or a practical light (a table lamp, a candle, a wall light) somewhere behind you, in
  the shot. The glow colour of the edit should feel like it came from that lamp.
- A mid-tone wall, a stop or so darker than your face. Not white, not black.
- Turn off the ceiling light. It flattens your face and lights the wall.
- One big soft light near the camera for your face (a window or a softbox), not too bright.
- Nothing branded behind you and no microphone in the shot. Logos and a mic arm compete with the
  text and pull the eye.

**Cameras.** Film in 4K if your phone can, so the closer crop stays sharp. If you have a second
phone, put it at three-quarter, about 30 degrees to the side, at eye level. Two real angles beat the
crop every time.

**Delivery.** Talk in whole paragraphs, one breath of energy each. Do not stop before the big line:
the edit adds the pause with the picture and the music. Keep your energy up the whole way. Use your
hands on every line.

## 3. Run it on your own video

Tell Claude which video of yours to edit:

```
/luxury-doc edit videos/my-take.mp4      (your own file and path)
```

What happens, in order:

1. **Transcribe.** Every word and when you said it, on your own computer (about 1 minute for a
   40 second clip with the `small` model).
2. **Plan.** One graphic per spoken line, chosen from a menu, paced like the look.
3. **You read the plan** (next section) and change anything. Nothing renders until you approve.
4. **Build and draft render.** Claude tells you how long it will take first. A 40 second draft took
   1.5 to 7.5 minutes in testing, depending on how busy the computer was.
5. **Scorecard.** The video is measured against the look and every row says pass, fail or not
   measured.
6. **Final render**, only when you say so.

## 4. Read the one-page plan

`PLAN.md` is a table. Each row is one line you said, what the edit shows for it, and why.

| Column | What it means |
|---|---|
| # | the line number. Use it to change the line |
| time | when the line starts |
| you say | your words |
| it shows | the graphic, for example "chrome digits count to 6.5M views" |
| why | the reason, for example "a number gets its own moment" or "your choice" |

The top line compares the plan with the look: graphics a minute (about 9 to 10 in the first three
minutes) and time on full-screen graphics (34 to 52%).

To change a line, tell Claude "make line 7 just my face" or "put the cards on line 10". It runs:

```
python scripts/plan.py JOB --set 7=face
python scripts/plan.py JOB --set 10=cards
```

Under the top line the plan names **the one word people need to remember** and when you say it. The
biggest camera push of the whole video is saved for that word: a hard cut two frames before it, then a
fast push in (1.5 times by default) while every other shot only drifts. The planner picks the word your
call to action asks for ("comment X", "search X"), or else the word that keeps coming back. To choose
your own, tell Claude "the key word is lighting" (it sets `"key": "lighting"`), or `"off"` for none.

The menu: face, serif, list, stage, number, cards, window, twin. When the plan reads right, say yes.

## 5. Make it yours

The cuts, the pacing and the layout are the look. The paint on top is yours. Tell Claude in plain
words, or edit `JOB/settings.json`:

- **Colour.** "Make the glow blue" sets `accent` and `accent_light`, for example `#2E7DFF` and
  `#6FA8FF`. Pick the colour of the lamp in your room and it will feel like it belongs.
- **Fonts.** Point `serif_font` and `sans_font` at any font file you have the right to use.
- **How much twin.** `twin` is `off`, `some` (about 15% of the first three minutes) or `lots`.
- **The closer crop.** `punch` 1.15 if you filmed close, up to 1.4 for a 4K medium shot. `hero_push`
  sets the one big push (1.5 by default; 1.25 if you filmed close).
- **Edges.** `edges` `dark` (the look) darkens the edges of your footage; `off` keeps your frame exactly as filmed.
- **Vertical.** `split` `auto` (on for 9:16), `on` or `off`. When on, windows, lists and the serif line sit in a panel across the top (`panel`, share of the frame, 0.38) and your footage moves down by `drop` (0.21) and stays sharp below it.
- **Which side the text goes.** `face_x` says where your face is (0 left, 1 right). The text goes on
  the other side, never over your face.
- **Music.** `music` points at a track you have the right to use. Without one you get a plain
  placeholder pad, which is fine for a draft and not for publishing.
- **Sounds.** `sound` `off` removes the impact, the booms and the bell.

- **Your real app on screen.** When you talk about an app, the edit shows a framed window. Drop a
  screenshot of your real app in `JOB/screens/` named after the line number in the plan, for example
  `JOB/screens/line7.png`, and line 7's window shows it instead of the plain typing window.
- **Finish in your own editor.** `python scripts/render.py JOB --overlays` renders only the graphics
  with a see-through background (a ProRes 4444 `.mov`) plus `second-voice.srt` with the serif lines.
  Put your video on track 1, the overlays on track 2, and load `kit/luxury-doc-grade.cube` as a LUT
  on your video for the same grade (add a soft vignette yourself).

Your twin: [references/twin.md](references/twin.md) has the prompts to make it from your own photos
with any image tool you already use.

## 6. What it cannot copy

Three things, and they are all on you.

- **The room.** The look needs a warm light somewhere behind you. A lamp is enough. If you film
  against a white wall under a ceiling light, the edit can darken the edges but it cannot add depth
  that is not there.
- **The camera.** The look cuts between two angles. With one phone, the skill crops in to fake the
  second one. It works. It is not the same as a real second camera.
- **The delivery.** No edit makes a boring sentence interesting. The scorecard measures your pauses
  a minute so you can see it, but the words are still the job.

Two things it does not do:

- **Trim your retakes first.** Ask Claude to cut them with ffmpeg (no editing app needed), or use
  any editor you like. The skill does not remove retakes or stutters yet.
- **Long videos take long.** A 40 second clip renders in about 1.5 to 7.5 minutes depending on how
  busy your computer is, so a 10 minute video can take an hour or more. Try a short clip first.

The scorecard also says plainly what it cannot measure: sound design hidden under a voice, exact
typefaces, motion blur, how much the twin looks like you, and whether the music fits.

## 7. Troubleshooting

- **"faster-whisper is not installed"**: `pip install faster-whisper` (or `pip3` on a Mac).
- **The words are a little off:** transcribe again with `--model small`.
- **Text covers my face:** set `face_x` to where your face really is, or `side` to `left` or `right`,
  then plan, approve, build and render again.
- **The close crop cuts off my head:** lower `punch` to 1.15 or film wider.
- **"the plan is not approved"**: read PLAN.md, then `python scripts/plan.py JOB --approve`.
- **The render stops and says it is long:** that is the gate. Say yes and Claude adds `--yes`, or
  render a piece first with `--start 0 --end 30`.
- **The render fails:** check `node --version` is 20 or newer, that you have a few GB free on the
  drive, and run it again. The first render downloads a browser once.
- **The music is too loud or too quiet:** it is set about 20 dB under your voice and the whole mix is
  mastered to -14 LUFS. Use a calmer track without vocals or drums.
- **The twin does not look like me:** make the scene again from your character sheet, and check it
  against a real photo before you use it.

## 8. Next step

Got your first `SELFTEST PASS` and a draft of your own video? Film your next take with the checklist
in section 2 (a lamp behind you, hands in frame, no ceiling light) and run it again: the room makes
the biggest difference. The step-by-step page, with more free skills, is at
https://strideaiacademy.com/r/luxury-doc
