#!/usr/bin/env python3
"""Step 1: when every word is spoken. Writes JOB/words.json and remembers which video to edit.

  python scripts/transcribe.py JOB --video my-take.mp4                  free and local (faster-whisper)
  python scripts/transcribe.py JOB --video my-take.mp4 --model small    bigger model, better timing, slower
  python scripts/transcribe.py JOB --video my-take.mp4 --from words.json  use word times you already have

Works offline after the first run (the model downloads once, about 150 MB for "base", 480 MB for "small").
Needs ffmpeg, and `pip install faster-whisper` unless you pass --from. Nothing is uploaded.
--from accepts a list of {"text" or "word", "start", "end"}, or {"words": [...]}, or {"segments": [{"words": [...]}]}.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import die, load_json, probe, save_json, say, write_settings  # noqa: E402


def normalise(data):
    """Any common word-timing JSON shape to [{"text", "start", "end"}], in time order."""
    if isinstance(data, dict):
        if "words" in data:
            data = data["words"]
        elif "segments" in data:
            data = [w for seg in data["segments"] for w in seg.get("words", [])]
    out = []
    for w in data or []:
        text = (w.get("text") or w.get("word") or "").strip()
        if not text or w.get("type") in ("spacing", "audio_event"):
            continue
        try:
            s, e = float(w["start"]), float(w["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if out and (text == "%" or re.match(r"^,\d{3}", text) or (re.match(r"^\.\d", text) and out[-1]["text"][-1:].isdigit())):   # "100" "%", "31" ",000" or "6" ".5" from some transcribers
            out[-1]["text"] += text
            out[-1]["end"] = round(max(e, out[-1]["end"]), 3)
            continue
        out.append({"text": text, "start": round(s, 3), "end": round(max(e, s + 0.02), 3)})
    out.sort(key=lambda x: x["start"])
    return out


def whisper_words(video, model_name, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("faster-whisper is not installed. Run: pip install faster-whisper\n"
            "Or get word times from any tool you like and pass them with --from words.json")
    say("transcribing on this computer with faster-whisper (%s). The first run downloads the model once." % model_name)
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(video), word_timestamps=True, language=language or None, vad_filter=False)
    words = []
    for seg in segments:
        for w in seg.words or []:
            words.append({"text": w.word.strip(), "start": w.start, "end": w.end})
    return normalise(words)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", help="a folder for this edit, for example edits/my-first")
    ap.add_argument("--video", help="your talking-head video (any format ffmpeg reads)")
    ap.add_argument("--from", dest="src", help="word timings you already have (JSON)")
    ap.add_argument("--model", default="base", help="faster-whisper model: tiny, base, small, medium (default base)")
    ap.add_argument("--language", default="", help="for example en; empty = detect")
    a = ap.parse_args()
    job = Path(a.job)
    job.mkdir(parents=True, exist_ok=True)
    s_path = job / "settings.json"
    video = Path(a.video).resolve() if a.video else None
    if video is None and s_path.exists():
        v = load_json(s_path).get("video")
        video = Path(v) if v else None
    if video is None:
        die("tell me which video to edit: --video path/to/your-take.mp4")
    if not video.exists():
        die("cannot find %s. Check the path to your video." % video)
    if a.src and not Path(a.src).exists():
        die("cannot find %s (the word timings you passed with --from)." % a.src)
    info = probe(video)
    if not info["width"]:
        die("ffmpeg could not read a picture from %s" % video)
    if not info["audio"] and not a.src:
        die("%s has no sound, so there is nothing to transcribe" % video)
    words = normalise(load_json(a.src)) if a.src else whisper_words(video, a.model, a.language)
    if not words:
        die("no words found. Is the sound on the video your voice?")
    write_settings(job, video=str(video))
    save_json(job / "words.json", {"video": str(video), "duration": info["duration"], "width": info["width"],
                                   "height": info["height"], "source_fps": info["fps"], "words": words})
    talk = words[-1]["end"] - words[0]["start"]
    say("%d words over %.1f s (%.0f words a minute). Saved %s" % (len(words), info["duration"],
                                                                 len(words) / max(talk, 1) * 60, job / "words.json"))
    say("next: python scripts/plan.py %s" % job)


if __name__ == "__main__":
    main()
