#!/usr/bin/env python3
"""One command, in two halves, with your yes in the middle.

  python scripts/make.py JOB --video my-take.mp4      transcribe, plan, then STOP and show you PLAN.md
  python scripts/make.py JOB --go                     after you approved the plan: build, draft render, scorecard

Options for the first half: --model small (better word timing), --accent "#2E7DFF", --twin off|some|lots,
--music bed.mp3, --face-x 0.62 (where your face is, 0 left to 1 right).
The second half stops before a long render and tells you how long it will take; add --yes to go ahead.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _common import load_json, write_settings  # noqa: E402


def run(script, *args):
    r = subprocess.run([sys.executable, str(HERE / script)] + [str(x) for x in args])
    if r.returncode != 0:
        print("stopped at %s" % script)
        sys.exit(r.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job")
    ap.add_argument("--video")
    ap.add_argument("--go", action="store_true", help="the plan is approved: build, render a draft, score it")
    ap.add_argument("--yes", action="store_true", help="you agreed to a long render")
    ap.add_argument("--model", default="base")
    ap.add_argument("--accent")
    ap.add_argument("--twin", choices=["off", "some", "lots"])
    ap.add_argument("--music")
    ap.add_argument("--face-x", type=float)
    a = ap.parse_args()
    job = Path(a.job)
    t0 = time.time()
    if not a.go:
        if not a.video:
            print("ERROR: tell me which video of yours to edit: --video path/to/take.mp4")
            sys.exit(1)
        if not Path(a.video).exists():
            print("ERROR: cannot find %s. Check the path to your video." % a.video)
            sys.exit(1)
        if a.music and not Path(a.music).exists():
            print("ERROR: cannot find %s (your music file)." % a.music)
            sys.exit(1)
        job.mkdir(parents=True, exist_ok=True)
        write_settings(job, accent=a.accent, twin=a.twin, music=str(Path(a.music).resolve()) if a.music else None,
                       face_x=a.face_x)
        run("transcribe.py", job, "--video", a.video, "--model", a.model)
        run("plan.py", job)
        print("\nRead %s. Change lines with plan.py --set, then approve with:" % (job / "PLAN.md"))
        print("  python scripts/plan.py %s --approve" % job)
        print("  python scripts/make.py %s --go" % job)
        return
    if not (job / "plan.json").exists():
        print("ERROR: no plan in %s yet. Run the first half: python scripts/make.py %s --video your-take.mp4" % (job, job))
        sys.exit(1)
    if not load_json(job / "plan.json").get("approved"):
        print("ERROR: approve the plan first: python scripts/plan.py %s --approve" % job)
        sys.exit(1)
    run("build.py", job)
    run("render.py", job, *(["--yes"] if a.yes else []))
    run("check.py", job)
    print("all steps finished in %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
