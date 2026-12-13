#!/usr/bin/env python3
"""Check this computer has everything the skill needs, and say the one line to fix anything missing.

  python scripts/doctor.py              all checks (the first run downloads the pinned HyperFrames once)
  python scripts/doctor.py --offline    skip the HyperFrames download check

Checks: Python 3.8+, ffmpeg and ffprobe, Node.js 20+, npx, faster-whisper (optional), the pinned
HyperFrames version, and free disk space. Ends with one line: DOCTOR PASS or DOCTOR FAIL.
"""
import argparse
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import HF, npx  # noqa: E402

MAC = platform.system() == "Darwin"
FIX = {
    "python": "brew install python" if MAC else "winget install Python.Python.3.12",
    "ffmpeg": "brew install ffmpeg" if MAC else "winget install Gyan.FFmpeg",
    "node": "brew install node" if MAC else "winget install OpenJS.NodeJS.LTS",
    "whisper": ("pip3" if MAC else "pip") + " install faster-whisper",
}


def run(cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="skip the HyperFrames check (it may download once)")
    a = ap.parse_args()
    rows = []

    def row(status, name, detail, fix=""):
        rows.append(status)
        print("%-4s  %-16s %s%s" % (status, name, detail, ("   fix: " + fix) if fix and status != "OK" else ""), flush=True)

    v = sys.version_info
    row("OK" if v >= (3, 8) else "FAIL", "python", "%d.%d.%d" % (v[0], v[1], v[2]), FIX["python"])
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool):
            _, out = run([tool, "-version"])
            row("OK", tool, out.splitlines()[0][:60] if out else "found")
        else:
            row("FAIL", tool, "not found", FIX["ffmpeg"])
    if shutil.which("node"):
        _, out = run(["node", "--version"])
        m = re.search(r"v(\d+)", out)
        major = int(m.group(1)) if m else 0
        row("OK" if major >= 20 else "FAIL", "node", out.strip() or "?", FIX["node"])
    else:
        row("FAIL", "node", "not found", FIX["node"])
    row("OK" if shutil.which(npx()) else "FAIL", "npx", "found" if shutil.which(npx()) else "not found", FIX["node"])
    try:
        import faster_whisper  # noqa: F401
        row("OK", "faster-whisper", getattr(faster_whisper, "__version__", "found"))
    except ImportError:
        row("WARN", "faster-whisper", "not installed (only needed to transcribe; --from words.json works without it)", FIX["whisper"])
    if a.offline:
        row("WARN", "hyperframes", "skipped (--offline)")
    elif shutil.which(npx()):
        print("      checking %s (the first time downloads it, about a minute)" % HF, flush=True)
        code, out = run([npx(), "--prefer-offline", "-y", HF, "--version"], timeout=600)
        ver = HF.split("@")[1]
        row("OK" if code == 0 and ver in out else "FAIL", "hyperframes", (ver if code == 0 else out.strip()[-120:]),
            "check your internet for the first download, then run doctor again")
    free = shutil.disk_usage(tempfile.gettempdir()).free / 1e9
    here = shutil.disk_usage(str(Path.cwd())).free / 1e9
    low = min(free, here)
    row("OK" if low >= 5 else ("WARN" if low >= 2 else "FAIL"), "free disk",
        "%.0f GB here, %.0f GB in temp (a first render needs about 2 to 5 GB)" % (here, free), "free some space or work on another drive")
    ok = "FAIL" not in rows
    print("DOCTOR %s: %d ok, %d warning(s), %d problem(s)" % ("PASS" if ok else "FAIL", rows.count("OK"), rows.count("WARN"), rows.count("FAIL")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
