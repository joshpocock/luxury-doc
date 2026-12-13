"""Shared helpers for the luxury-doc tools (standard library only)."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HF = "hyperframes@0.8.222"   # pinned: an unpinned npx looks for a newer version on every run

DEFAULTS = {
    "accent": "#BA9926",        # the one glow colour
    "accent_light": "#D9B53A",  # highlights, the spark, the gauge
    "stage": "#121113",         # near black for the dark stages
    "ink": "#EBE1E2",           # the serif second voice
    "serif_font": "kit/fonts/InstrumentSerif-Italic.ttf",
    "sans_font": "kit/fonts/Poppins-Medium.ttf",
    "number_font": "kit/fonts/Poppins-Bold.ttf",
    "fps": 25,
    "size": [1920, 1080],
    "side": "auto",             # where the serif text sits: auto, left or right
    "face_x": 0.5,              # where your face is, 0 = left edge, 1 = right edge
    "face_y": 0.38,             # 0 = top, 1 = bottom
    "punch": 1.3,               # the fake second angle: a crop this much closer
    "lead_frames": 2,           # cuts land this many frames before the word (the look wants 1 to 3)
    "twin": "some",             # off, some or lots
    "grade": "gentle",          # gentle or off. Never brightens or reshapes the face.
    "music": "",                # a music file you have the right to use; empty = the built-in placeholder pad
    "sound": "on",              # on or off: the few low booms and the chapter bell
    "key": "auto",              # the one word people need to remember: auto, a word you choose, or off
    "hero_push": 1.5,           # the biggest camera push of the video, saved for that one word
    "edges": "dark",            # dark (the look's darker edges on your footage) or off (your frame exactly as filmed)
    "split": "auto",            # vertical video: windows and text stack in a panel above you (auto = on for 9:16), or off
    "panel": 0.38,              # split: panel height, share of the frame
    "drop": 0.21,               # split: how far your footage moves down while the panel is up, share of the frame
}


def die(msg):
    print("ERROR: " + msg)
    sys.exit(1)


def say(msg):
    print(msg, flush=True)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, data):
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def settings(job):
    """The defaults, with JOB/settings.json on top. Unknown keys are kept, so you can add notes."""
    s = dict(DEFAULTS)
    p = Path(job) / "settings.json"
    if p.exists():
        s.update(load_json(p))
    return s


def write_settings(job, **changes):
    p = Path(job) / "settings.json"
    cur = load_json(p) if p.exists() else {}
    cur.update({k: v for k, v in changes.items() if v is not None})
    save_json(p, cur)
    return cur


def norm(word):
    return re.sub(r"[^a-z0-9%$']", "", word.lower().replace("’", "'"))


def need(tool):
    if shutil.which(tool) is None:
        die("%s is not installed or not on PATH. See references/setup.md." % tool)
    return tool


def probe(path):
    """Duration, width, height and frame rate of a video file."""
    out = subprocess.run([need("ffprobe"), "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path)],
                         capture_output=True, text=True).stdout
    d = json.loads(out or "{}")
    info = {"duration": float(d.get("format", {}).get("duration", 0) or 0), "width": 0, "height": 0, "fps": 30.0,
            "audio": False}
    for st in d.get("streams", []):
        if st.get("codec_type") == "video" and not info["width"]:
            info["width"], info["height"] = st.get("width", 0), st.get("height", 0)
            num, _, den = st.get("r_frame_rate", "30/1").partition("/")
            try:
                info["fps"] = float(num) / float(den or 1)
            except (ValueError, ZeroDivisionError):
                pass
        if st.get("codec_type") == "audio":
            info["audio"] = True
    return info


def npx():
    return "npx.cmd" if os.name == "nt" else "npx"


def resolve_font(value):
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


def frames(t, fps):
    return int(round(t * fps))
