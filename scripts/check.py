#!/usr/bin/env python3
"""Step 5: score the rendered video against the measured look. Prints a pass/fail scorecard.

  python scripts/check.py JOB                         scores JOB/renders/final.mp4, else draft.mp4
  python scripts/check.py JOB --file other.mp4 --offset 30   a piece rendered with --start 30

Measured on the video file itself: where the cuts are and how early they land before your words,
how long shots last, how dark the stages are, loudness and true peak. Read from the plan: graphics a
minute, time on full-screen graphics, music drops, how many graphics get a sound. Read from your words:
pauses a minute. Things it cannot measure are printed as "not measured", never guessed.
Writes JOB/scorecard.json and JOB/SCORECARD.md. Standard library plus ffmpeg.
"""
import argparse
import json
import operator
import re
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import die, load_json, need, probe, save_json, say  # noqa: E402

FULL = {"stage", "number", "cards", "window", "twin"}
INTRO = 180.0
TW, TH = 64, 36


def frame_diffs(path):
    """Mean absolute luma change between consecutive frames, on 64x36 grey copies (0 to 255)."""
    raw = subprocess.run([need("ffmpeg"), "-v", "error", "-i", str(path), "-vf", "scale=%d:%d,format=gray" % (TW, TH),
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = TW * TH
    frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    diffs = [0.0]
    for a, b in zip(frames, frames[1:]):
        diffs.append(sum(map(abs, map(operator.sub, a, b))) / n)
    return diffs


def find_cuts(diffs, floor=9.0, ratio=3.0):
    """Frames where the picture jumps: well above the local level and above a floor. Bursts merge."""
    cuts = []
    for i in range(1, len(diffs)):
        local = sorted(diffs[max(1, i - 6):i] + diffs[i + 1:i + 7]) or [0]
        med = local[len(local) // 2]
        if diffs[i] >= floor and diffs[i] >= ratio * max(med, 1.0):
            if cuts and i - cuts[-1] <= 3:
                continue
            cuts.append(i)
    return cuts


def cut_leads(cuts, onsets, fps, offset=0.0):
    """For every cut, how many frames before the next spoken word it lands (positive = early)."""
    out = []
    for c in cuts:
        tc = c / fps + offset
        nxt = [o for o in onsets if tc - 1.5 / fps <= o <= tc + 0.5]
        if nxt:
            out.append(round((nxt[0] - tc) * fps))
    return out


def loudness(path):
    r = subprocess.run([need("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    tail = r[r.rfind("Summary:"):] if "Summary:" in r else r
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (float(i.group(1)) if i else None), (float(tp.group(1)) if tp else None)


def stage_black(path, times):
    """Darkest 1% of pixels on the dark stages (0 = black, 1 = white), averaged over the stages."""
    vals = []
    for t in times:
        raw = subprocess.run([need("ffmpeg"), "-v", "error", "-ss", "%.3f" % t, "-i", str(path), "-frames:v", "1",
                              "-vf", "scale=160:90,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
        if raw:
            px = sorted(raw)
            vals.append(px[max(0, len(px) // 100 - 1)] / 255.0)
    return round(sum(vals) / len(vals), 3) if vals else None


def row(rows, status, name, value, want):
    rows.append({"status": status, "row": name, "value": value, "want": want})


def scorecard(plan, words, diffs, fps, offset, lufs, tp, black, video_len):
    rows = []
    onsets = [w["start"] for w in words]
    cuts = find_cuts(diffs)
    cuts = [c for c in cuts if c > 1]
    leads = cut_leads(cuts, onsets, fps, offset)
    if leads:
        med = statistics.median(leads)
        share = sum(1 for x in leads if 1 <= x <= 3) / len(leads)
        row(rows, "PASS" if 1 <= med <= 3 and share >= 0.6 else "FAIL", "cuts land before the word (frames, median)",
            "%g (%d%% of %d cuts in 1 to 3)" % (med, round(share * 100), len(leads)), "1 to 3, most cuts")
    else:
        row(rows, "FAIL", "cuts land before the word (frames, median)", "no cuts found", "1 to 3")
    planned = sorted({round(x["start"] * fps) for x in plan["shots"][1:]} | {round(x["start"] * fps) for x in plan["lines"]
                     if x["device"] in FULL} | {round(x["end"] * fps) for x in plan["lines"] if x["device"] in FULL})
    planned = [f - round(offset * fps) for f in planned if 1 < f - round(offset * fps) < len(diffs) - 1]
    found = sum(1 for f in planned if any(abs(f - c) <= 2 for c in cuts))
    if planned:
        row(rows, "PASS" if found / len(planned) >= 0.8 else "FAIL", "planned cuts visible in the render",
            "%d of %d" % (found, len(planned)), "80% or more")
    intro_cuts = [0] + [c for c in cuts if (c / fps + offset) < INTRO] + [min(len(diffs), int(INTRO * fps))]
    lens = [(b - a) / fps for a, b in zip(intro_cuts, intro_cuts[1:]) if b > a]
    if len(lens) >= 3:
        med = statistics.median(lens)
        row(rows, "PASS" if 1.5 <= med <= 3.0 else "FAIL", "median shot length, first 3 min (s)", round(med, 2), "1.5 to 3.0")
    st = plan["stats"]
    window = min(plan["duration"], INTRO)
    gpm = st["graphics_per_min_intro"]
    row(rows, "PASS" if 8.0 <= gpm <= 11.5 else "FAIL", "graphics a minute, first 3 min", gpm, "8.7 to 10 (8 to 11.5 passes)")
    share = st["full_share_intro"]
    row(rows, "PASS" if 0.30 <= share <= 0.55 else "FAIL", "time on full-screen graphics, first 3 min", "%d%%" % round(share * 100), "34 to 52% (30 to 55 passes)")
    if black is not None:
        row(rows, "PASS" if black <= 0.04 else "FAIL", "darkest 1% on the dark stages (0 to 1)", black, "0.04 or darker")
    else:
        row(rows, "NOTE", "darkest 1% on the dark stages (0 to 1)", "no dark stage in this piece", "0.04 or darker")
    if lufs is not None:
        row(rows, "PASS" if abs(lufs + 14) <= 1.0 else "FAIL", "loudness (LUFS integrated)", lufs, "-14, within 1")
    if tp is not None:
        row(rows, "PASS" if tp <= -1.0 else "FAIL", "true peak (dBTP)", tp, "-1.5 (-1.0 or lower passes)")
    devs = [x for x in plan["lines"] if x["device"] != "face"]
    sounded = len([c for c in plan["sound"] if c["type"] != "impact"])
    sh = sounded / max(1, len(devs))
    row(rows, "PASS" if sh <= 0.26 else "FAIL", "graphics that get a sound", "%d of %d" % (sounded, len(devs)), "1 in 4 or fewer")
    need_drops = 1 if plan["duration"] >= 20 else 0
    row(rows, "PASS" if len(plan["drops"]) >= need_drops else "FAIL", "music drops before a reveal (planned)",
        len(plan["drops"]), "1 or more in a video of 20 s or longer")
    if len(words) > 3:
        gaps = sum(1 for a, b in zip(words, words[1:]) if b["start"] - a["end"] >= 0.12)
        talk = max(1.0, words[-1]["end"] - words[0]["start"]) / 60
        gpm2 = gaps / talk
        row(rows, "PASS" if gpm2 < 20 else "FAIL", "your pauses a minute (0.12 s or longer)", round(gpm2, 1), "under 20")
        row(rows, "NOTE", "your words a minute", round(len(words) / talk), "the look runs 208 to 238 after the cut")
    for name in ("sound effects compared with the reference (hidden under the voice there)",
                 "the exact typefaces of the reference", "motion blur and depth of field",
                 "the twin's likeness and acting", "your room, light and camera", "whether the music fits the story"):
        row(rows, "----", name, "not measured", "")
    return rows, cuts


def print_card(rows):
    w = max(len(r["row"]) for r in rows) + 2
    out = []
    for r in rows:
        out.append("%-5s %-*s %-26s %s" % (r["status"], w, r["row"], str(r["value"]), ("want " + r["want"]) if r["want"] else ""))
    measured = [r for r in rows if r["status"] in ("PASS", "FAIL")]
    passed = sum(1 for r in measured if r["status"] == "PASS")
    not_m = sum(1 for r in rows if r["status"] == "----")
    out.append("")
    out.append("%d of %d measured rows pass, %d not measured" % (passed, len(measured), not_m))
    return "\n".join(out), passed, len(measured)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job")
    ap.add_argument("--file", help="the video to score (default: JOB/renders/final.mp4, else draft.mp4)")
    ap.add_argument("--offset", type=float, default=0.0, help="where in the plan this file starts (for pieces)")
    a = ap.parse_args()
    job = Path(a.job).resolve()
    if not (job / "plan.json").exists() or not (job / "words.json").exists():
        die("no plan in %s. Run transcribe.py and plan.py first (or make.py), then render, then check." % job)
    plan = load_json(job / "plan.json")
    words = load_json(job / "words.json")["words"]
    f = Path(a.file) if a.file else next((job / "renders" / n for n in ("final.mp4", "draft.mp4")
                                          if (job / "renders" / n).exists()), None)
    if not f or not f.exists():
        die("no rendered video found. Run render.py first, or pass --file")
    info = probe(f)
    fps = round(info["fps"]) or plan["fps"]
    say("measuring %s (%.1f s at %d fps)" % (f, info["duration"], fps))
    diffs = frame_diffs(f)
    lufs, tp = loudness(f)
    stage_times = [((x["start"] + x["end"]) / 2 - a.offset) for x in plan["lines"]
                   if x["device"] in ("stage", "number", "cards") and 0 <= (x["start"] + x["end"]) / 2 - a.offset < info["duration"]]
    black = stage_black(f, stage_times[:12])
    rows, cuts = scorecard(plan, words, diffs, fps, a.offset, lufs, tp, black, info["duration"])
    text, passed, total = print_card(rows)
    print(text)
    save_json(job / "scorecard.json", {"file": str(f), "rows": rows, "passed": passed, "measured": total,
                                       "cuts": [round(c / fps + a.offset, 3) for c in cuts]})
    (job / "SCORECARD.md").write_text("# Scorecard\n\n```\n%s\n```\n" % text, encoding="utf-8")


if __name__ == "__main__":
    main()
