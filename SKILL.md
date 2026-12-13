---
name: luxury-doc
description: Edit your own talking-head video in the luxury-doc look, the dark, gold, documentary style of premium YouTube edits. Hard cuts that land a hair before the word, an italic serif second voice beside you, near-black stages with one glow, chrome numbers that count up and land on the last syllable, glass cards, framed app windows, an optional illustrated twin of you, a music bed that drops out before reveals, mastered to -14 LUFS, then a scorecard. Use when someone says "edit my video in the luxury doc style", "make my talking head look like a documentary", "edit this video like a premium YouTuber", "luxury doc edit", "run luxury-doc on my video", "score my edit" or "/luxury-doc".
---

# Luxury Doc

Edits the user's own talking-head video in the luxury-doc look. Claude never posts or uploads
anything. Nothing renders until the user approves a one-page plan. The video is a file on their computer.

The tools actually run: `scripts/plan.py`, `build.py`, `render.py`, `check.py` and `make.py` are
standard-library Python. `transcribe.py` uses faster-whisper on the user's own computer (free, no key).
Rendering uses the public HyperFrames npm package (pinned) and ffmpeg. Setup for Windows and macOS:
[references/setup.md](references/setup.md). If code cannot run here, say so, and still do steps 3 and
5 by hand from [references/look.md](references/look.md).

## Steps

1. **Check the computer, once:** `python scripts/doctor.py` (Python, ffmpeg, Node.js 20+, faster-whisper,
   the pinned HyperFrames, free disk; it prints the one-line fix for anything missing), then
   `python scripts/selftest.py` (a 10 s test card, no footage, through every step; ends in one
   SELFTEST PASS line). Open the contact sheet it prints (`selftest-sheet.jpg`) and check it shows
   colour bars, a dark stage with text and chrome digits. Then **ask once:** which video of theirs to edit (a path), where their face
   sits (left, middle or right), whether they have twin pictures ([references/twin.md](references/twin.md))
   or screenshots of an app they talk about (`JOB/screens/line7.png` puts it in line 7's window), and
   their own colour or font. Defaults: gold `#BA9926` on near black, Instrument Serif Italic, Poppins.
2. **Transcribe and plan:** `python scripts/make.py JOB --video their-take.mp4 [--face-x 0.6]`
   (JOB is a new folder in their project, for example `edits/first`). It writes `JOB/words.json`,
   `JOB/plan.json` and the one-page `JOB/PLAN.md`, then stops. The plan also names the one word people
   need to remember (the word a call to action asks for, or the word that keeps coming back) and saves the
   biggest camera push of the video for that exact moment. `"key"` in `JOB/settings.json` picks your own word.
3. **Show the plan.** Paste PLAN.md into the chat: every spoken line, the graphic chosen for it and
   why, plus graphics a minute and time on full-screen graphics against the look's numbers. Ask what
   to change. Apply changes with `python scripts/plan.py JOB --set 7=face` (menu: face, serif, list,
   stage, number, cards, window, twin). Run `python scripts/plan.py JOB --approve` only after the
   user says yes to this plan.
4. **Build and draft:** `python scripts/make.py JOB --go`. It builds the page, prints how long the
   render will take, and stops if it is over 10 minutes. Ask before adding `--yes`. To test a piece
   first: `python scripts/render.py JOB --start 0 --end 30`.
5. **Read the scorecard out loud.** `python scripts/check.py JOB` measures the rendered file: cut
   lead before the word, shot length, graphics a minute, stage black level, loudness and true peak,
   sounds per graphic, the user's pauses. Rows it cannot measure say "not measured". Report fails
   plainly; never call a fail a pass.
6. **Look before handing it over.** Pull 6 frames with ffmpeg and check: no text over the face, no
   word cut off, numbers readable, the twin looks like them. Fix in `plan.py` (or `settings.json`),
   rebuild, re-render. Final quality only on their yes: `python scripts/render.py JOB --final --yes`. To finish in their own
   editor instead: `render.py JOB --overlays` (graphics with a see-through background, ProRes 4444,
   plus an .srt of the serif lines) and the grade as a LUT in `kit/luxury-doc-grade.cube`.

## Hard rules

- Never relight, brighten, smooth or reshape the user's face. The grade is gentle and global, and it
  only darkens. No cutouts and no green screen: the real room stays, darkened at the edges
  (`"edges": "off"` keeps the frame exactly as filmed).
- Only the user's own face. The twin is made from their own photos, or a character they own. Never a
  celebrity or another real person, and never another creator's footage, frames or music.
- No fades between shots. Hard cuts, landing 1 to 3 frames before the word.
- Music must be a file the user has the right to use. Never download music for them. Without one,
  the skill uses a plain placeholder pad and says so.
- Nothing is uploaded, posted or sent. No paid API is needed. Do not add one without asking.
- A long render or anything that costs money needs the user's yes first.

## What to hand back

The path to the video, its length and render time, the scorecard (rows passed of rows measured, and
the not-measured rows), which lines the user changed, and the three things the edit cannot fix if
they apply (the room, the camera, the delivery; see GUIDE.md).
End with one question: **"Want the full-quality render, or should I change any lines first?"**
