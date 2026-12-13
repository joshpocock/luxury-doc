# Setup and settings

Nothing here needs an account or a key. Tested from a clean install on Windows 11 and macOS 26.3
(Apple silicon, Homebrew tools): doctor and selftest pass on both. Real clips with transcription:
Windows so far. On a Mac with Homebrew, make sure `/opt/homebrew/bin` is on your PATH.

## Install once

| Thing | Windows | macOS | Check it |
|---|---|---|---|
| Python 3.8 or newer | `winget install Python.Python.3.12` | `brew install python` | `python --version` (`python3` on a Mac) |
| ffmpeg | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `ffmpeg -version` |
| Node.js 20 or newer | `winget install OpenJS.NodeJS.LTS` | `brew install node` | `node --version` |
| faster-whisper (word timings, local) | `pip install faster-whisper` | `pip3 install faster-whisper` | `python -c "import faster_whisper"` |

On a Mac, type `python3` wherever these pages say `python`.

The first render downloads HyperFrames (pinned to one version) and a browser for it, once. The first
transcription downloads the speech model once (about 150 MB for `base`). After that it all runs offline.

Already have word timings from another tool? Skip faster-whisper:
`python scripts/transcribe.py JOB --video take.mp4 --from words.json`.

## settings.json (in your JOB folder)

Every key is optional. Unset keys use these defaults.

```json
{
  "accent": "#BA9926",
  "accent_light": "#D9B53A",
  "stage": "#121113",
  "ink": "#EBE1E2",
  "serif_font": "kit/fonts/InstrumentSerif-Italic.ttf",
  "sans_font": "kit/fonts/Poppins-Medium.ttf",
  "number_font": "kit/fonts/Poppins-Bold.ttf",
  "fps": 25,
  "size": [1920, 1080],
  "side": "auto",
  "face_x": 0.5,
  "face_y": 0.38,
  "punch": 1.3,
  "lead_frames": 2,
  "twin": "some",
  "grade": "gentle",
  "music": "",
  "sound": "on"
}
```

- `accent`, `accent_light`, `stage`, `ink`: the glow, the highlights, the stage, the serif text.
- Fonts: a path to any `.ttf`, `.otf` or `.woff2` you have the right to use (relative paths are read
  from the skill folder, absolute paths from anywhere).
- `face_x`, `face_y`: where your face is, 0 to 1. The serif text goes on the other side. `side`
  forces `"left"` or `"right"`.
- `punch`: how much closer the second angle is. Use 1.15 if you filmed close, 1.3 to 1.4 for a 4K
  medium shot.
- `lead_frames`: how early cuts land (1 to 3).
- `twin`: `"off"`, `"some"` or `"lots"`.
- `grade`: `"gentle"` (a touch of contrast, cooler shadows, darker edges, never brighter) or `"off"`.
- `music`: a path to a track you have the right to use. Empty uses the placeholder pad.
- `sound`: `"off"` removes the impact, booms and bell.

After changing settings, run `plan.py` again (and approve), then `build.py` and `render.py`.

## The JOB folder

```
JOB/
  settings.json     which video, and your settings
  words.json        every word and when you said it
  plan.json         the plan (safe to edit by hand; run plan.py --approve after)
  PLAN.md           the one-page plan
  overrides.json    the lines you changed with --set
  twin/             your twin pictures (optional)
  edit/             the HyperFrames page and its assets (a graded copy of your video)
  audio/            the impact, boom and bell
  renders/          draft.mp4, final.mp4
  scorecard.json, SCORECARD.md
```

Fonts in `kit/fonts/` are Instrument Serif and Poppins, both under the SIL Open Font License.
