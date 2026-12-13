#!/usr/bin/env python3
"""Prove the whole pipeline works on this computer, with no footage of anyone.

  python scripts/selftest.py                 makes a 10 s test card with a tone, then plan, approve, build,
                                             draft render and scorecard, in a temporary folder, and saves
                                             selftest-sheet.jpg (six frames of the result) there
  python scripts/selftest.py --keep DIR      keep the test job in DIR so you can watch DIR/renders/draft.mp4

The words are written into the test, so no transcription and no download of a speech model.
Takes about a minute after the first HyperFrames download. Ends with one line: SELFTEST PASS or SELFTEST FAIL.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _common import load_json, need, save_json  # noqa: E402

LINES = ["Most people film their videos the hard way.",
         "This channel grew to thirty-one thousand subscribers.",
         "Step one: open the app."]


def words(lines, start=0.3, wps=2.6):
    out, t = [], start
    for ln in lines:
        for w in ln.split():
            d = min(0.34, 0.16 + 0.03 * len(w))
            out.append({"text": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += 1.0 / wps
        t += 0.2
    return out


def step(name, *args):
    t0 = time.time()
    r = subprocess.run([sys.executable, str(HERE / name)] + [str(x) for x in args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    print("  %-14s %s  (%.0f s)  %s" % (name, "ok" if r.returncode == 0 else "FAILED", time.time() - t0, tail[0][:110]), flush=True)
    if r.returncode != 0:
        print((r.stdout + r.stderr)[-1500:])
        print("SELFTEST FAIL: %s did not finish" % name)
        sys.exit(1)
    return r.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", help="a folder to keep the test job in")
    a = ap.parse_args()
    t_all = time.time()
    job = Path(a.keep).resolve() if a.keep else Path(tempfile.mkdtemp(prefix="luxury-doc-selftest-"))
    if job.exists() and a.keep:
        shutil.rmtree(job / "renders", ignore_errors=True)
    job.mkdir(parents=True, exist_ok=True)
    clip = job / "testcard.mp4"
    print("making a 10 s test card with a tone in %s" % job, flush=True)
    r = subprocess.run([need("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "smptehdbars=s=1920x1080:r=25:d=10",
                        "-f", "lavfi", "-i", "sine=frequency=196:sample_rate=48000:duration=10",
                        "-af", "volume=0.25", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(clip)])
    if r.returncode != 0 or not clip.exists():
        print("SELFTEST FAIL: ffmpeg could not make the test card")
        sys.exit(1)
    w = words(LINES)
    save_json(job / "heard.json", w)
    save_json(job / "settings.json", {"twin": "off"})
    step("transcribe.py", job, "--video", clip, "--from", job / "heard.json")
    step("plan.py", job)
    step("plan.py", job, "--approve")
    step("build.py", job)
    step("render.py", job, "--yes")
    step("check.py", job)
    card = load_json(job / "scorecard.json")
    rows = {r["row"]: r for r in card["rows"]}
    plan = load_json(job / "plan.json")
    out = job / "renders" / "draft.mp4"
    dur = float(subprocess.run([need("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                               capture_output=True, text=True).stdout.strip() or 0)
    must = {
        "video length": abs(dur - plan["duration"]) < 0.3,
        "graphics planned": any(ln["device"] != "face" for ln in plan["lines"]),
        "loudness": rows.get("loudness (LUFS integrated)", {}).get("status") == "PASS",
        "true peak": rows.get("true peak (dBTP)", {}).get("status") == "PASS",
        "cut timing": rows.get("cuts land before the word (frames, median)", {}).get("status") == "PASS",
    }
    bad = [k for k, v in must.items() if not v]
    devs = sorted({ln["device"] for ln in plan["lines"]})
    sheet = job / "selftest-sheet.jpg"
    subprocess.run([need("ffmpeg"), "-v", "error", "-y", "-i", str(out), "-vf",
                    "fps=6/%.2f,scale=480:-1,tile=3x2" % max(1.0, dur), "-frames:v", "1", str(sheet)])
    shutil.rmtree(job / "edit", ignore_errors=True)          # the big part; the video and the sheet stay
    if sheet.exists():
        print("contact sheet (open it and check it): %s" % sheet)
        print("the test video: %s" % out)
    else:
        bad.append("contact sheet")
    if bad:
        print("SELFTEST FAIL: %s (scorecard: %s)" % (", ".join(bad), json.dumps({k: rows[k]["value"] for k in rows if rows[k]["status"] == "FAIL"})))
        sys.exit(1)
    print("SELFTEST PASS: %.1f s video, devices %s, %d of %d scorecard rows, %.0f s total" %
          (dur, "/".join(devs), card["passed"], card["measured"], time.time() - t_all))


if __name__ == "__main__":
    main()
