# Luxury Doc

Edits your own talking-head video in the luxury-doc look, the dark, gold documentary edit a professional editor charges for, on your computer: a 40 second clip goes from your file to a finished draft in 3 to 10 minutes (measured on Windows 11). One Claude skill. Free, MIT, no signup, no API key, nothing to connect.

**Nothing renders until you approve a one-page plan. Your face is never relit, reshaped or cut out. Nothing is uploaded or posted: the video is a file on your computer.**

A real run of this skill on a 40 second take (draft quality, nothing touched up):

| The second voice beside you | A number gets its own moment | Your illustrated twin |
|---|---|---|
| ![serif line typing beside the speaker](assets/run-1-second-voice.jpg) | ![chrome 23M landing in a gold ring](assets/run-2-chrome-number.jpg) | ![illustrated twin under a spotlight](assets/run-3-twin.jpg) |

## What you get

- Hard cuts that land 1 to 3 frames before your next word, between your wide frame and a closer crop.
- The one word people need to remember gets the biggest camera push of the video, landing on that exact word. The planner picks it (the word your call to action asks for, or the word that keeps coming back) and the plan says which and why; pick your own with `"key"`.
- A second voice: the key words of a line type on beside you in an italic serif, never over your face.
- Near-black stages lit by one glow, chrome numbers that count up and land on the last syllable, glass cards with lit icons, framed app windows that type.
- An optional illustrated twin of you, made from your own photos with any image tool, moved in 2.5D.
- Silence by default, a music bed that drops out before the big reveal, a few low booms, mastered to -14 LUFS.
- Vertical Reels and Shorts too: set `size` to `[1080, 1920]` and app windows, lists and the serif second voice sit in a panel across the top with a gold line under it, while your footage moves down and stays sharp and full width below. Nothing of you is blurred or covered. `"edges": "off"` keeps your frame exactly as filmed.
- A scorecard that measures the finished video against the look, and says "not measured" where it cannot.
- Your own app screenshots in the window graphic (`JOB/screens/line7.png`), and an export for your own editor: the graphics with a see-through background (ProRes 4444), the serif lines as an `.srt`, and the grade as a `.cube` LUT.

## Install

One paste: the link and the instruction together, in one block. Paste it into Claude and it does the rest.

```
https://github.com/joshpocock/luxury-doc

Install this skill, run python scripts/doctor.py and the selftest, open the selftest contact sheet and check it, then confirm /luxury-doc works.
```

`doctor.py` checks Python, ffmpeg, Node.js 20+, faster-whisper, the pinned renderer and free disk, and prints the one-line fix for anything missing. `selftest.py` edits a 10 second test card (no footage of anyone) through every step, saves `selftest-sheet.jpg` with six frames of the result, and ends in one `SELFTEST PASS` line.

Then tell it which video of yours to edit: `/luxury-doc edit videos/my-take.mp4`.

### Paste-in, when code cannot run

On the Claude app with code execution off, or anywhere the scripts cannot run, paste [SKILL.md](SKILL.md) and [references/look.md](references/look.md) into the chat, then paste your transcript (or your script). Claude writes the one-page plan by hand from the menu and the numbers in look.md: one graphic per line, the cut points, where the music drops. You build it in your own editor. Nothing renders, and the scorecard does not run.

### By hand

```
git clone https://github.com/joshpocock/luxury-doc.git ~/.claude/skills/luxury-doc
```

You also need Python 3.8+, ffmpeg, Node.js 20+ and `pip install faster-whisper`. One-line installs for Windows and macOS: [references/setup.md](references/setup.md). Tested from a clean install on Windows 11 and on macOS 26.3 (Apple silicon): `doctor.py` and `selftest.py` pass on both. Editing a real talking-head clip, with transcription, has been tested on Windows only so far.

## The guide

[GUIDE.md](GUIDE.md) covers it in plain steps. The short version:

- **Film for it.** A medium shot with your hands in frame. A real room with a warm lamp behind you, a mid-tone wall, the ceiling light off, no mic or logo in the shot. A second phone at three-quarter if you have one. Talk in whole paragraphs and keep the energy up.
- **Run it.** Tell Claude the file. It transcribes, plans, shows you the plan, and waits for your yes.
- **Make it yours.** Change the glow colour, the fonts, how much twin, which side the text goes.
- **What it cannot copy:** your room, your camera and your delivery. Those are on you.

## Commands

| Command | The job |
| --- | --- |
| `/luxury-doc` | Asks which video, plans the edit, shows you the plan, then builds, renders and scores it |

Or run it yourself:

```
python scripts/make.py edits/first --video my-take.mp4      transcribe and plan, then stop
python scripts/plan.py edits/first --set 7=face             change any line
python scripts/plan.py edits/first --approve                your yes
python scripts/make.py edits/first --go                     build, draft render, scorecard
python scripts/render.py edits/first --final --yes          full quality
```

## One example, start to finish

A real run on Windows 11 on a 40.4 second piece of a talking-head take: a tight close-up in front of a logo backdrop with a microphone in frame (the opposite of what the guide asks for, on purpose). Twin pictures were made beforehand with an image tool from the host's photos.

The planner read 117 words as 12 lines and chose: a serif line on the hook, an app window, a stacked list, two chrome numbers (6.5M and 23M views), a twin scene, and five lines left on the face. Two lines were changed by hand before approving (line 10 to glass cards, line 11 to face). The one setting changed was `punch` 1.15, because the take was already close.

Times: transcription 62 s (the `small` model, on the CPU), build 28 s, draft render 91 s. The scorecard:

```
PASS  cuts land before the word (frames, median)          2 (100% of 13 cuts in 1 to 3)  want 1 to 3, most cuts
PASS  planned cuts visible in the render                  13 of 14                       want 80% or more
PASS  median shot length, first 3 min (s)                 2.5                            want 1.5 to 3.0
PASS  graphics a minute, first 3 min                      10.4                           want 8.7 to 10 (8 to 11.5 passes)
PASS  time on full-screen graphics, first 3 min           30%                            want 34 to 52% (30 to 55 passes)
PASS  darkest 1% on the dark stages (0 to 1)              0.008                          want 0.04 or darker
PASS  loudness (LUFS integrated)                          -14.0                          want -14, within 1
PASS  true peak (dBTP)                                    -1.7                           want -1.5 (-1.0 or lower passes)
PASS  graphics that get a sound                           1 of 7                         want 1 in 4 or fewer
PASS  music drops before a reveal (planned)               1                              want 1 or more in a video of 20 s or longer
FAIL  your pauses a minute (0.12 s or longer)             25.6                           want under 20
NOTE  your words a minute                                 173                            the look runs 208 to 238 after the cut
----  sound effects compared with the reference           not measured
----  the exact typefaces of the reference                not measured
----  motion blur and depth of field                      not measured
----  the twin's likeness and acting                      not measured
----  your room, light and camera                         not measured
----  whether the music fits the story                    not measured

10 of 11 measured rows pass, 6 not measured
```

The one fail is the delivery, which is the speaker's job, not the edit's. Three more real runs, approved with no changes and no twin, are in [tests/outputs/](tests/outputs/): cut timing, pacing, black level and loudness passed on all three; the full-screen share failed on two takes with few numbers or steps (16% and 23% against 34 to 52%). Side by side with a real premium edit you can still tell which is which: the room, the single camera and the backdrop show.

## The tools

| Tool | What it does | Needs |
| --- | --- | --- |
| `scripts/doctor.py` | checks every tool and the disk, prints the fix | standard library |
| `scripts/selftest.py` | a 10 s test card through every step, one PASS line | standard library, ffmpeg, Node.js |
| `scripts/make.py` | runs the steps in two halves, with your yes in the middle | standard library |
| `scripts/transcribe.py` | every word and when you said it, on your computer | faster-whisper, ffmpeg |
| `scripts/plan.py` | one graphic per line, the one-page plan, your changes, your approval | standard library |
| `scripts/build.py` | the graded copy of your video, the HyperFrames page, the three sounds | standard library, ffmpeg |
| `scripts/render.py` | the mp4, the music mix, the -14 LUFS master, or `--overlays` for your editor; asks before a long render | Node.js, ffmpeg |
| `scripts/check.py` | the scorecard, measured on the video file | standard library, ffmpeg |

Rendering uses the public HyperFrames package, pinned to one version, through `npx`. Tests: `python -m unittest discover -s tests`. The rules and numbers behind the look: [references/look.md](references/look.md). Your twin: [references/twin.md](references/twin.md).

## The fine print

- Use your own face, or a character you made or own. Never another real person, and never another creator's footage, frames or music.
- Bring your own music file if you want real music, one you have the right to use. Without one, a plain placeholder pad is made on your computer. It is fine for a draft, not for publishing.
- Trim your retakes first: ask Claude to cut them with ffmpeg (no editing app needed), or use any editor you like. The skill does not remove retakes or stutters yet.
- Long videos take long: a 40 second clip renders in about 1.5 to 7.5 minutes, so a 10 minute video can take an hour or more.
- The scorecard measures the recipe, not taste. Watch the draft before you post.
- The fonts are Instrument Serif and Poppins, under the SIL Open Font License. The code is MIT.
- Your video, words and pictures stay on your computer.

Made by Josh Pocock. More free skills and the step-by-step page: https://strideaiacademy.com/r/luxury-doc
