#!/usr/bin/env python3
"""Step 4: render the built edit to an mp4, with your voice, the music bed and the few sounds, mastered to -14 LUFS.

  python scripts/render.py JOB                       a draft of the whole video (it asks first if it will take long)
  python scripts/render.py JOB --start 0 --end 30    a draft of the first 30 seconds only
  python scripts/render.py JOB --final --yes         full quality, after you liked the draft
  python scripts/render.py JOB --overlays            only the graphics, see-through (ProRes 4444 .mov), plus
                                                     an .srt of the serif lines, to finish in your own editor

Writes JOB/renders/draft.mp4 (or final.mp4). Music: the file in settings.json "music" if you set one
(a track you have the right to use), otherwise a plain placeholder pad made on your computer.
Before the biggest reveal of each minute the music drops out, and comes back on the reveal.
Needs Node.js (for `npx hyperframes render`) and ffmpeg. Nothing is uploaded.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import HF, die, load_json, need, npx, say, settings  # noqa: E402

SEC_PER_SEC = {"draft": 3.0, "final": 6.0}    # rough render seconds per second of video on a normal laptop
ASK_OVER_MIN = 10


def estimate(seconds, quality):
    return seconds * SEC_PER_SEC[quality] / 60.0


def pad_expr(switch_at):
    """A plain placeholder bed: a minor pad with a soft pulse at 120 a minute; a new chord on the first reveal."""
    c = "lt(t,%.3f)" % switch_at
    f = lambda a, b: "(%s*%s+(1-%s)*%s)" % (c, a, c, b)
    pad = ("0.11*(sin(2*PI*%s*t)+0.8*sin(2*PI*%s*t)+0.55*sin(2*PI*%s*t)+0.35*sin(2*PI*%s*t))*(0.78+0.22*sin(2*PI*0.07*t))"
           % (f(110, 87.31), f(164.81, 130.81), f(261.63, 220), f(440, 349.23)))
    pluck = "0.07*sin(2*PI*%s*t)*exp(-9*mod(t,0.5))" % f(659.25, 523.25)
    return pad + "+" + pluck


def music_gain_expr(drops, offset):
    """1 normally, 0 inside each drop-out, with a 0.3 s fall in and a quick return on the reveal."""
    terms = []
    for a, b in drops:
        a, b = a - offset, b - offset
        terms.append("max(0,min(1,max((%.3f-t)/0.3,(t-%.3f)/0.03)))" % (a, b))
    return "*".join(terms) if terms else "1"


def loudnorm_two_pass(src, dst, video_codec_copy=True):
    """Master to -14 LUFS integrated, -1.5 dBTP, measured first so the second pass is exact and linear."""
    r = subprocess.run([need("ffmpeg"), "-hide_banner", "-nostats", "-i", str(src), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        die("could not measure loudness:\n" + r.stderr[-800:])
    j = json.loads(m.group(0))
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
          % (j["input_i"], j["input_tp"], j["input_lra"], j["input_thresh"], j["target_offset"]))
    cmd = [need("ffmpeg"), "-v", "error", "-y", "-i", str(src), "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "256k"]
    cmd += ["-c:v", "copy"] if video_codec_copy else []
    cmd += ["-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


def srt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def write_srt(plan, path):
    """One cue per serif, list or stage line: the words that type on, from the cut to the next cut."""
    cues = []
    for ln in plan["lines"]:
        if ln["device"] in ("serif", "stage"):
            text = " ".join(w["w"] for w in ln.get("words", []))
        elif ln["device"] == "list":
            text = "\n".join(" ".join(w["w"] for w in it) for it in ln.get("items", []))
        else:
            continue
        cues.append("%d\n%s --> %s\n%s\n" % (len(cues) + 1, srt_time(ln["start"]), srt_time(ln["end"]), text.strip()))
    Path(path).write_text("\n".join(cues), encoding="utf-8")
    return len(cues)


def overlays(job, p, a):
    out_dir = job / "renders"
    out_dir.mkdir(exist_ok=True)
    if not (job / "edit" / "overlay.html").exists():
        die("run build.py again: this build has no overlay page")
    mins = p["duration"] * 4.0 / 60
    say("see-through graphics render of %.1f s: roughly %.0f minute(s); ProRes 4444 is big (about 12 MB a second)."
        % (p["duration"], max(1, mins)))
    if mins > ASK_OVER_MIN and not a.yes:
        say("That is long, so I stopped here. Say yes and run it again with --yes.")
        sys.exit(2)
    mov = out_dir / "overlays.mov"
    r = subprocess.run([npx(), "--prefer-offline", "-y", HF, "render", str(job / "edit"), "-c", "overlay.html", "-o", str(mov), "--format", "mov",
                        "--fps", str(p["fps"]), "--workers", str(a.workers)], cwd=str(job / "edit"))
    if r.returncode != 0 or not mov.exists():
        die("the overlay render failed. Read the lines above.")
    n = write_srt(p, out_dir / "second-voice.srt")
    say("done: %s (see-through graphics) and %s (%d serif lines)" % (mov, out_dir / "second-voice.srt", n))
    say("In your editor: your graded A-roll on track 1, overlays.mov on track 2. The grade as a LUT: kit/luxury-doc-grade.cube")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job")
    ap.add_argument("--final", action="store_true", help="full quality (slower); the default is a draft")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--workers", default="2", help="parallel browser workers (default 2; 'auto' uses more of the computer)")
    ap.add_argument("--yes", action="store_true", help="you already agreed to a long render")
    ap.add_argument("--overlays", action="store_true", help="only the graphics with a see-through background, plus an .srt")
    a = ap.parse_args()
    job = Path(a.job).resolve()
    if not (job / "edit" / "index.html").exists():
        die("nothing built yet. Run: python scripts/build.py %s" % job)
    p = load_json(job / "plan.json")
    if not p.get("approved"):
        die("the plan is not approved. Run: python scripts/plan.py %s --approve" % job)
    s = settings(job)
    if a.overlays:
        overlays(job, p, a)
        return
    quality = "final" if a.final else "draft"
    t0_s, t1_s = max(0.0, a.start), min(p["duration"], a.end or p["duration"])
    length = t1_s - t0_s
    mins = estimate(length, quality)
    say("%s render of %.1f s of video: roughly %.0f minute(s) on a normal laptop." % (quality, length, max(1, mins)))
    if mins > ASK_OVER_MIN and not a.yes:
        say("That is long, so I stopped here. Say yes and run it again with --yes, or render a piece first with --start/--end.")
        sys.exit(2)
    need("ffmpeg")
    out_dir = job / "renders"
    out_dir.mkdir(exist_ok=True)
    silent = out_dir / "silent.mp4"
    cmd = [npx(), "--prefer-offline", "-y", HF, "render", str(job / "edit"), "-o", str(silent), "--quality", "draft" if quality == "draft" else "delivery",
           "--fps", str(p["fps"]), "--workers", str(a.workers)]
    if t0_s > 0 or t1_s < p["duration"] - 1e-3:
        cmd += ["--start", "%.3f" % t0_s, "--end", "%.3f" % t1_s]
    started = time.time()
    r = subprocess.run(cmd, cwd=str(job / "edit"))
    if r.returncode != 0 or not silent.exists():
        die("the render failed. Read the lines above, and see references/setup.md.")
    render_s = time.time() - started
    # ---- the sound
    video = s["video"]
    ins = ["-i", str(silent), "-ss", "%.3f" % t0_s, "-t", "%.3f" % length, "-i", video]
    music = s.get("music") or ""
    if music and not Path(music).exists():
        die("the music file in settings.json is missing: %s" % music)
    reveal = p["drops"][0][1] if p["drops"] else p["duration"] + 1
    if music:
        ins += ["-stream_loop", "-1", "-i", music]
    else:
        ins += ["-f", "lavfi", "-t", "%.3f" % length, "-i",
                "aevalsrc=exprs='%s|%s':s=48000:d=%.3f" % (pad_expr(reveal - t0_s), pad_expr(reveal - t0_s), length)]
    offsets = load_json(job / "audio" / "offsets.json") if (job / "audio" / "offsets.json").exists() else {}
    cues = [c for c in p["sound"] if t0_s - 1 <= c["t"] < t1_s]
    for c in cues:
        ins += ["-i", str(job / "audio" / ("%s.wav" % c["type"]))]
    fil = ["[1:a]aresample=48000,highpass=f=70,aformat=channel_layouts=stereo,asplit=2[v][key]",
           "[2:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:%.3f,asetpts=N/SR/TB,loudnorm=I=-37:TP=-9:LRA=7,"
           "volume='%s':eval=frame,afade=t=out:st=%.3f:d=0.8[m0]" % (length, music_gain_expr(p["drops"], t0_s), max(0, length - 0.8)),
           "[m0][key]sidechaincompress=threshold=0.04:ratio=3.5:attack=25:release=320[m]"]
    labels = ["[v]", "[m]"]
    for k, c in enumerate(cues):
        ms = max(0, int(round((c["t"] - t0_s - offsets.get(c["type"], 0)) * 1000)))
        vol = 0.5 if c["type"] == "impact" else 0.62
        fil.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo,adelay=%d|%d,volume=%.2f[s%d]" % (3 + k, ms, ms, vol, k))
        labels.append("[s%d]" % k)
    fil.append("".join(labels) + "amix=inputs=%d:duration=first:normalize=0[a]" % len(labels))
    mixed = out_dir / "mixed.mkv"
    cmd = [need("ffmpeg"), "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(fil), "-map", "0:v", "-map", "[a]",
                                                         "-t", "%.3f" % length, "-c:v", "copy", "-c:a", "pcm_s16le", str(mixed)]
    if subprocess.run(cmd).returncode != 0:
        die("the sound mix failed (see the ffmpeg message above)")
    final = out_dir / ("%s.mp4" % quality)
    loudnorm_two_pass(mixed, final)
    for x in (silent, mixed):
        try:
            os.remove(x)
        except OSError:
            pass
    say("done: %s (%.1f s of video, rendered in %.0f s)" % (final, length, render_s))
    say("next: python scripts/check.py %s" % job)


if __name__ == "__main__":
    main()
