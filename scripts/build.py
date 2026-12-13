#!/usr/bin/env python3
"""Step 3: build the edit from the approved plan. Writes JOB/edit/ (a HyperFrames page) and JOB/audio/ (the sounds).

  python scripts/build.py JOB          needs JOB/plan.json with "approved": true (plan.py JOB --approve)

What it makes: a graded copy of your video (gentle grade, darker edges, your face is never relit or
reshaped), the cuts between your wide frame and the closer crop, every graphic in the plan, film grain,
the light-leak cuts, and three short sounds (an impact, a low boom with a swell, a chapter bell).
Needs ffmpeg. Nothing is uploaded.
"""
import argparse
import array
import html
import json
import math
import random
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import die, load_json, need, resolve_font, save_json, say, settings  # noqa: E402

LEAD_SEC_CHAR = 1.5   # frames per letter when text types on


# ---------------------------------------------------------------- sounds (standard library synthesis)

def _write_wav(path, samples, sr=48000):
    peak = max(1e-6, max(abs(v) for v in samples))
    w = wave.open(str(path), "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(array.array("h", [int(v / peak * 0.89 * 32767) for v in samples]).tobytes())
    w.close()


def _boom(sr, length, at, rnd):
    """A low boom: a falling sine (80 Hz down to about 38 Hz) with a soft click, starting `at` seconds in."""
    x = [0.0] * int(sr * length)
    i0, ph = int(at * sr), 0.0
    for k in range(int(sr * (length - at))):
        t = k / sr
        f = 38 + 42 * math.exp(-t * 7)
        ph += 2 * math.pi * f / sr
        env = math.exp(-t * 3.2) * min(1.0, t * 400)
        x[i0 + k] += math.sin(ph) * env + rnd.uniform(-1, 1) * math.exp(-t * 160) * 0.25
    return x


def make_sounds(folder, seed=7):
    """impact.wav (hits at 0 s), boom.wav (a 0.45 s swell, then the hit at 0.45 s), bell.wav (hit plus a bell)."""
    sr, rnd = 48000, random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    _write_wav(folder / "impact.wav", _boom(sr, 1.2, 0.0, rnd), sr)
    x = _boom(sr, 1.6, 0.45, rnd)
    lp = 0.0
    for k in range(int(sr * 0.45)):                     # the swell: filtered noise rising into the hit
        t = k / sr
        lp += 0.04 * (rnd.uniform(-1, 1) - lp)
        x[k] += lp * (t / 0.45) ** 2.2 * 2.2
    _write_wav(folder / "boom.wav", x, sr)
    x = _boom(sr, 2.0, 0.0, rnd)
    for k in range(int(sr * 2.0)):
        t = k / sr
        x[k] += 0.22 * math.exp(-t * 2.4) * (math.sin(2 * math.pi * 1480 * t) + 0.5 * math.sin(2 * math.pi * 1480 * 2.76 * t)
                                            + 0.25 * math.sin(2 * math.pi * 1480 * 5.4 * t))
    _write_wav(folder / "bell.wav", x, sr)
    return {"impact": 0.0, "boom": 0.45, "bell": 0.0}


# ---------------------------------------------------------------- pictures

def grade_filter(s, w, h, fps):
    vf = ["scale=%d:%d:force_original_aspect_ratio=increase" % (w, h), "crop=%d:%d" % (w, h), "fps=%d" % fps]
    if s.get("grade", "gentle") != "off":
        # never brighter: a touch more contrast, a little less colour, cool shadows under warm highlights,
        # and darker edges so the room falls away from you (edges "off" keeps your frame exactly as filmed).
        # No face tracking, no relighting, no reshaping.
        vf += [colour_filter(s)] + ([] if s.get("edges", "dark") == "off" else ["vignette=angle=PI/4.2"])
    return ",".join(vf + ["format=yuv420p"])


def colour_filter(s):
    """The colour part of the grade only (no resize, no vignette): what the .cube file holds."""
    return "eq=contrast=1.05:saturation=0.9:gamma=0.98,colorbalance=rs=-0.03:gs=-0.005:bs=0.03:rh=0.025:bh=-0.02"


def write_cube(path, level=6):
    """Run the grade over every colour of an identity table with ffmpeg, and save it as a .cube LUT
    (size level*level, 36 by default) for Premiere, Resolve, Final Cut or CapCut."""
    n = level * level
    raw = subprocess.run([need("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "haldclutsrc=%d" % level, "-frames:v", "1",
                          "-vf", colour_filter({}), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(raw) != n ** 3 * 3:
        die("ffmpeg could not make the grade table")
    lines = ["TITLE \"luxury-doc gentle grade\"", "# never brightens: a touch of contrast, a little less colour,",
             "# cool shadows, warm highlights. Add the dark edges (vignette) in your editor.", "LUT_3D_SIZE %d" % n]
    for i in range(n ** 3):                    # red changes fastest, as .cube expects
        r, g, b = raw[i * 3], raw[i * 3 + 1], raw[i * 3 + 2]
        lines.append("%.6f %.6f %.6f" % (r / 255.0, g / 255.0, b / 255.0))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def make_proxy(video, out, s, w, h, fps):
    cmd = [need("ffmpeg"), "-v", "error", "-y", "-i", str(video), "-vf", grade_filter(s, w, h, fps), "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", str(fps), str(out)]
    if subprocess.run(cmd).returncode != 0:
        die("ffmpeg could not make the graded copy of %s" % video)


def make_plate(video, t, out, w, h):
    """A dark, heavily blurred frame of your own room: the backdrop behind app windows."""
    vf = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,gblur=sigma=34,eq=brightness=-0.06:saturation=0.85" % (w // 2, h // 2, w // 2, h // 2)
    subprocess.run([need("ffmpeg"), "-v", "error", "-y", "-ss", "%.3f" % max(0, t), "-i", str(video), "-frames:v", "1",
                    "-vf", vf, "-q:v", "3", str(out)])


# ---------------------------------------------------------------- html pieces

def esc(x):
    return html.escape(str(x), quote=True)


def chars(words, fps, lead, start_floor=0.0, cls="ch"):
    """Spans, one per letter, each with the time it appears: on its spoken word, `lead` frames early."""
    out = []
    for wd in words:
        t0 = max(start_floor, wd["t"] - lead / fps)
        out.append('<span class="wd">')
        for i, c in enumerate(wd["w"]):
            out.append('<span class="%s" data-a="%.3f">%s</span>' % (cls, t0 + i * LEAD_SEC_CHAR / fps, esc(c)))
        out.append("</span> ")
    return "".join(out)


def typed(text, t0, rate, cls="ch"):
    return "".join('<span class="%s" data-a="%.3f">%s</span>' % (cls, t0 + i * rate, esc(c)) for i, c in enumerate(text))


SPARK = ('<svg class="spark" viewBox="-50 -50 100 100"><g>' + "".join(
    '<path transform="rotate(%d)" d="M0,-48 C5,-20 5,-8 0,0 C-5,-8 -5,-20 0,-48Z"/>' % a for a in (0, 60, 120, 180, 240, 300))
    + '<circle r="5"/></g></svg>')

ICONS = [
    '<path d="M-14,-18 L20,0 L-14,18Z"/>',                                                         # play
    '<rect x="-18" y="-18" width="36" height="10" rx="3"/><rect x="-18" y="-4" width="36" height="10" rx="3"/><rect x="-18" y="10" width="36" height="10" rx="3"/>',
    '<path d="M-20,16 L-20,4 L-8,4 L-8,16Z M-6,16 L-6,-6 L6,-6 L6,16Z M8,16 L8,-18 L20,-18 L20,16Z"/>',  # bars
    '<path d="M4,-22 L-14,4 L0,4 L-4,22 L14,-4 L0,-4Z"/>',                                         # bolt
    '<circle r="7"/><path d="M-24,0 C-14,-16 14,-16 24,0 C14,16 -14,16 -24,0Z" fill="none" stroke-width="4"/>',  # eye
    '<path d="M0,-20 L5,-6 L20,-6 L8,3 L12,18 L0,9 L-12,18 L-8,3 L-20,-6 L-5,-6Z"/>',             # star
]


def text_size(n_chars, col_w, col_h, lo=56, hi=96):
    return int(max(lo, min(hi, math.sqrt(0.45 * col_w * col_h / max(1, n_chars * 0.52)))))


def split_on(s):
    """Vertical video: windows and the second voice sit in a panel above you, your footage stays sharp below."""
    w, h = [int(x) for x in s["size"]]
    v = str(s.get("split", "auto")).lower()
    return h > w if v == "auto" else v in ("on", "true", "1", "yes")


SPLIT_KINDS = ("window", "serif", "list")


def device_html(i, d, p, s, W, H, fps, lead, cols, assets):
    kind, sid = d["device"], "d%d" % i
    a, b = d["start"], d["end"]
    split = split_on(s) and kind in SPLIT_KINDS
    head = '<div class="dev k-%s%s" id="%s" data-s="%.4f" data-e="%.4f">' % (kind, " split" if split else "", sid, a, b)
    if split:
        ph = float(s.get("panel", 0.38)) * H
        if kind in ("serif", "list"):
            cw, chh = 0.86 * W, ph - 0.15 * H
            if kind == "serif":
                n = sum(len(w["w"]) + 1 for w in d["words"])
                fs = text_size(n, cw, chh, 64, 110)
                body = '<div class="glyph">%s</div><div class="line">%s</div>' % (SPARK, chars(d["words"], fps, lead, a))
            else:
                items = d["items"]
                n = max(sum(len(w["w"]) + 1 for w in it) for it in items)
                fs = int(max(64, min(96, cw / max(1, n * 0.46), chh / (len(items) * 1.3))))
                body = "".join('<div class="item"><span class="bul" data-a="%.3f">%s</span><span class="line">%s</span></div>'
                               % (max(a, it[0]["t"] - lead / fps), SPARK, chars(it, fps, lead, a)) for it in items)
            return head + '<div class="panel"><div class="glow"></div><div class="push"><div class="col pc" style="font-size:%dpx">%s</div></div></div></div>\n' % (fs, body)
        if assets.get("screen_%d" % i):
            return (head + '<div class="panel"><div class="glow"></div><div class="push"><div class="win pw">'
                    '<div class="bar"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i></div>'
                    '<div class="wbody"><img class="shot" src="%s"></div></div></div></div></div>\n' % assets["screen_%d" % i])
        txt = " ".join(w["w"] for w in d["words"]).strip(" ,.")
        t0 = a + 8 / fps
        rate = min(1.5 / fps, max(0.5 / fps, (b - a - 1.1) / max(1, len(txt))))
        sent = t0 + rate * len(txt) + 0.12
        return (head + '<div class="panel"><div class="glow"></div><div class="push"><div class="win pw">'
                '<div class="bar"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i></div>'
                '<div class="wbody"><div class="main"><div class="mhead"><span class="spark-s">%s</span><i></i></div>'
                '<div class="ans" data-a="%.3f"><b style="width:82%%"></b><b style="width:64%%"></b></div>'
                '<div class="input"><span class="spark-s">%s</span><span class="tx">%s</span><span class="caret" data-a="%.3f"></span>'
                '<span class="send" data-a="%.3f"></span></div></div></div></div></div></div></div>\n'
                % (SPARK, sent + 0.25, SPARK, typed(txt, t0, rate), sent, sent))
    if kind in ("serif", "list"):
        x0, x1 = cols
        cw, ch = (x1 - x0) * W, 0.62 * H
        if kind == "serif":
            n = sum(len(w["w"]) + 1 for w in d["words"])
            fs = text_size(n, cw, ch)
            body = '<div class="glyph">%s</div><div class="line">%s</div>' % (SPARK, chars(d["words"], fps, lead, a))
        else:
            items = d["items"]
            n = max(sum(len(w["w"]) + 1 for w in it) for it in items)
            fs = int(max(48, min(84, cw / max(1, n * 0.46), ch / (len(items) * 1.45))))
            body = "".join('<div class="item"><span class="bul" data-a="%.3f">%s</span><span class="line">%s</span></div>'
                           % (max(a, it[0]["t"] - lead / fps), SPARK, chars(it, fps, lead, a)) for it in items)
        left = x0 < 0.5
        scrim = '<div class="scrim %s" style="width:%dpx"></div>' % ("left" if left else "right", (x1 + 0.08) * W if left else (1.08 - x0) * W)
        return head + scrim + '<div class="col" style="left:%dpx;width:%dpx;font-size:%dpx">%s</div></div>\n' % (x0 * W, cw, fs, body)
    if kind == "stage":
        n = sum(len(w["w"]) + 1 for w in d["words"])
        fs = text_size(n, 0.62 * W, 0.6 * H, 72, 132)
        fg = '<div class="fgglyph">%s</div>' % SPARK if d.get("fg_glyph") else ""
        return (head + '<div class="stage"><div class="glow"></div><div class="push">'
                '<div class="big" style="font-size:%dpx"><span class="lead">%s</span>%s</div></div>%s<div class="svig"></div></div></div>\n'
                % (fs, SPARK, chars(d["words"], fps, lead, a), fg))
    if kind == "number":
        n = len(d["show"])
        fs = int(min(300, 800 / max(1, n * 0.64)))
        return (head + '<div class="stage"><div class="glow"></div><div class="push">'
                '<svg class="ring" viewBox="0 0 200 200"><circle class="track" cx="100" cy="100" r="88"/>'
                '<circle class="fill" cx="100" cy="100" r="88"/></svg>'
                '<div class="numwrap"><div class="num" style="font-size:%dpx">%s</div>'
                '<div class="num refl" style="font-size:%dpx">%s</div></div>'
                '<div class="nlabel">%s</div></div><div class="svig"></div></div></div>\n'
                % (fs, esc(d["show"]), fs, esc(d["show"]), esc(d.get("label", ""))))
    if kind == "cards":
        items = d["items"][:6]
        n = len(items)
        cw = min(360, int((W * 0.82 - (n - 1) * 36) / max(n, 1)))
        stagger = max(4 / fps, min(30 / fps, (b - a - 0.5) / max(n, 1)))
        first_in = min(0.5, max(0.12, (b - a) * 0.15))
        cards = []
        for k, it in enumerate(items):
            t_in = a + first_in + k * stagger
            lit = d.get("active", -1) == k or d.get("active", -1) < 0
            cards.append('<div class="card%s" data-a="%.3f" style="width:%dpx"><div class="tile"><svg viewBox="-30 -30 60 60">%s</svg></div>'
                         '<div class="ctitle">%s</div><div class="rate">%s%s%s</div><div class="cnum">%02d</div></div>'
                         % ("" if lit else " dim", t_in, cw, ICONS[k % len(ICONS)], esc(it), SPARK, SPARK, SPARK, k + 1))
        hdr = [{"w": w, "t": a + 0.25 + k * 0.12} for k, w in enumerate(d.get("header", "").split())]
        return (head + '<div class="stage"><div class="glow"></div><div class="push">'
                '<div class="chead"><span class="lead">%s</span>%s</div>'
                '<div class="tilt"><div class="row">%s</div></div></div><div class="fgglyph small">%s</div><div class="svig"></div></div></div>\n'
                % (SPARK, chars(hdr, fps, 0, a), "".join(cards), SPARK))
    if kind == "window" and assets.get("screen_%d" % i):
        # your own screenshot of the real app, framed in the window, with the slow pull-out
        return (head + '<img class="plate" src="%s"><div class="push"><div class="win">'
                '<div class="bar"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i></div>'
                '<div class="wbody"><img class="shot" src="%s"></div></div></div><div class="svig"></div></div>\n'
                % (assets["plate_%d" % i], assets["screen_%d" % i]))
    if kind == "window":
        txt = " ".join(w["w"] for w in d["words"]).strip(" ,.")
        t0 = a + 8 / fps
        rate = min(1.5 / fps, max(0.5 / fps, (b - a - 1.1) / max(1, len(txt))))
        sent = t0 + rate * len(txt) + 0.12
        return (head + '<img class="plate" src="%s"><div class="push"><div class="win">'
                '<div class="bar"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i>'
                '<div class="wtitle"></div></div><div class="wbody"><div class="side"><b class="hi"></b><b></b><b></b><b></b><b></b><b></b></div>'
                '<div class="main"><div class="mhead"><span class="spark-s">%s</span><i></i></div><div class="ans" data-a="%.3f"><b style="width:82%%"></b><b style="width:91%%"></b><b style="width:64%%"></b></div>'
                '<div class="input"><span class="spark-s">%s</span><span class="tx">%s</span><span class="caret" data-a="%.3f"></span>'
                '<span class="send" data-a="%.3f"></span></div></div></div></div></div>'
                '<svg class="cursor" data-a="%.3f" viewBox="0 0 24 24"><path d="M3,2 L3,20 L8,15 L11,22 L14,21 L11,14 L18,14Z"/></svg>'
                '<div class="svig"></div></div>\n'
                % (assets["plate_%d" % i], SPARK, sent + 0.25, SPARK, typed(txt, t0, rate), sent, sent, sent - 0.5))
    if kind == "twin":
        img = assets["twin_%d" % i]
        blink = assets.get("blink_%d" % i, "")
        chat = ""
        if d.get("chat"):
            txt = " ".join(w["w"] for w in d["words"]).strip(" ,.")
            chat = ('<div class="chat"><span class="spark-s">%s</span><span class="tx">%s</span></div>'
                    % (SPARK, typed(txt, a + 0.3, min(1.5 / fps, max(0.5 / fps, (b - a - 0.8) / max(1, len(txt)))))))
        dust = "".join('<i class="dust" style="left:%.1f%%;top:%.1f%%;width:%dpx;height:%dpx" data-v="%.3f" data-p="%.3f"></i>'
                       % (x, y, z, z, v, ph) for x, y, z, v, ph in p["dust"])
        return (head + '<div class="tcam" data-move="%s"><img class="plate2" src="%s">%s</div>'
                '<div class="spot %s"></div>%s%s<div class="svig hard"></div></div>\n'
                % (d.get("move", "push"), img, ('<img class="plate2 blink" src="%s">' % blink) if blink else "",
                   d.get("tone", "warm"), dust, chat))
    return ""


CSS = r"""
@font-face { font-family: "LDSerif"; src: url("assets/fonts/serif__SERIFEXT__"); font-display: block; }
@font-face { font-family: "LDSans"; src: url("assets/fonts/sans__SANSEXT__"); font-display: block; }
@font-face { font-family: "LDNum"; src: url("assets/fonts/num__NUMEXT__"); font-display: block; }
:root { --accent: __ACCENT__; --accent-l: __ACCENTL__; --stage: __STAGE__; --ink: __INK__; --glow: __GLOW__; }
html, body { margin: 0; background: #000; }
#main { position: relative; width: __W__px; height: __H__px; overflow: hidden; background: #000; }
#cam { position: absolute; inset: 0; transform-origin: __FX__px __FY__px; }
#aroll { position: absolute; left: 0; top: 0; width: 100%; height: 100%; display: block; }
#avig { position: absolute; inset: 0; background: radial-gradient(ellipse at __FXP__% __FYP__%, transparent 42%, rgba(0,0,0,.34) 100%); }
.dev { position: absolute; inset: 0; display: none; }
.k-serif, .k-list { z-index: 5; }
.scrim { position: absolute; top: 0; bottom: 0; }
.scrim.left { left: 0; background: linear-gradient(90deg, rgba(0,0,0,.74) 0%, rgba(0,0,0,.55) 60%, rgba(0,0,0,0) 100%); }
.scrim.right { right: 0; background: linear-gradient(270deg, rgba(0,0,0,.74) 0%, rgba(0,0,0,.55) 60%, rgba(0,0,0,0) 100%); }
.k-stage, .k-number, .k-cards, .k-window, .k-twin { z-index: 10; background: var(--stage); overflow: hidden; }
.spark { width: 1em; height: 1em; display: inline-block; vertical-align: middle; }
.spark path, .spark circle { fill: var(--accent-l); }
.col { position: absolute; top: 19%; height: 62%; display: flex; flex-direction: column; justify-content: center;
       font-family: "LDSerif", serif; font-style: italic; color: var(--ink); line-height: 1.08;
       text-shadow: 0 0 22px rgba(0,0,0,.55), 0 0 26px var(--glow); }
.col .glyph { font-size: .5em; margin-bottom: .25em; filter: drop-shadow(0 0 10px var(--accent)); }
.col .item { display: flex; align-items: baseline; margin: .12em 0; }
.col .bul { font-size: .42em; margin-right: .45em; filter: drop-shadow(0 0 8px var(--accent)); }
.ch { opacity: 0; }
.wd { white-space: nowrap; }
.stage { position: absolute; inset: 0; background: var(--stage); }
.glow { position: absolute; left: 50%; top: 52%; width: 120%; height: 120%; transform: translate(-50%,-50%);
        background: radial-gradient(ellipse at center, var(--glow) 0%, rgba(0,0,0,0) 46%); }
.push { position: absolute; inset: 0; transform-origin: 50% 50%; }
.svig { position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 50%, transparent 40%, rgba(0,0,0,.72) 100%); pointer-events: none; }
.svig.hard { background: radial-gradient(ellipse at 50% 45%, transparent 34%, rgba(0,0,0,.85) 100%); }
.big { position: absolute; left: 12%; right: 14%; top: 50%; transform: translateY(-50%); font-family: "LDSerif", serif; font-style: italic;
       color: var(--ink); line-height: 1.04; text-shadow: 0 0 34px var(--glow); }
.big .lead { font-size: .42em; margin-right: .35em; vertical-align: .55em; filter: drop-shadow(0 0 12px var(--accent)); }
.fgglyph { position: absolute; right: -14%; top: -40%; width: 1px; height: 1px; font-size: 2600px; filter: blur(26px); opacity: .55; }
.fgglyph.small { font-size: 1500px; right: -8%; top: -22%; opacity: .35; }
.fgglyph .spark path, .fgglyph .spark circle { fill: var(--accent); }
.ring { position: absolute; left: 50%; top: 47%; width: 860px; height: 860px; margin: -430px 0 0 -430px; transform: rotate(-90deg); }
.ring circle { fill: none; stroke-width: 2.4; }
.ring .track { stroke: rgba(255,255,255,.08); }
.ring .fill { stroke: var(--accent-l); stroke-linecap: round; filter: drop-shadow(0 0 6px var(--accent)); }
.numwrap { position: absolute; left: 0; right: 0; top: 47%; height: 0; text-align: center; }
.numwrap .num:first-child { transform: translateY(-62%); }
.num { font-family: "LDNum", sans-serif; font-weight: 700; letter-spacing: -.02em; line-height: 1; font-variant-numeric: tabular-nums;
       background: linear-gradient(180deg, #ffffff 0%, #f1f1f1 36%, #8e8e8e 50%, #ededed 66%, #a3a3a3 100%);
       -webkit-background-clip: text; background-clip: text; color: transparent;
       filter: drop-shadow(0 10px 22px rgba(0,0,0,.7)) drop-shadow(0 0 30px var(--glow)); }
.num.refl { transform: translateY(-58%) scaleY(-1); opacity: .13; margin-top: -.02em; -webkit-mask-image: linear-gradient(180deg, transparent 45%, #000 100%); mask-image: linear-gradient(180deg, transparent 45%, #000 100%); filter: blur(3px); }
.nlabel { position: absolute; left: 0; right: 0; top: 67%; text-align: center; font-family: "LDSerif", serif; font-style: italic; font-size: 64px; color: var(--ink); opacity: .9; }
.chead { position: absolute; left: 9%; right: 9%; top: 11%; font-family: "LDSerif", serif; font-style: italic; font-size: 76px; color: var(--ink); text-shadow: 0 0 30px var(--glow); }
.chead .lead { font-size: .5em; margin-right: .35em; vertical-align: .4em; }
.tilt { position: absolute; left: 0; right: 0; top: 33%; perspective: 1700px; }
.row { display: flex; justify-content: center; gap: 36px; transform: rotateX(16deg) rotateY(-9deg); transform-style: preserve-3d; }
.card { position: relative; height: 470px; border-radius: 26px; opacity: 0; box-sizing: border-box; padding: 34px 30px;
        background: linear-gradient(0deg, rgba(186,153,38,.26) 0%, rgba(40,36,30,.55) 42%, rgba(255,255,255,.04) 100%);
        border: 1px solid rgba(255,255,255,.12); border-top-color: rgba(255,255,255,.36);
        box-shadow: 0 40px 70px rgba(0,0,0,.65), inset 0 1px 0 rgba(255,255,255,.18); }
.card.dim { filter: saturate(.4) brightness(.62); }
.tile { width: 132px; height: 132px; border-radius: 30px; position: relative;
        background: radial-gradient(circle at 34% 26%, rgba(255,255,255,.55) 0%, rgba(255,255,255,.08) 34%, rgba(0,0,0,.2) 70%),
                    linear-gradient(160deg, var(--accent-l), var(--accent) 55%, #2a2210);
        box-shadow: 0 26px 30px -12px rgba(0,0,0,.8), inset 0 2px 6px rgba(255,255,255,.5), inset 0 -10px 22px rgba(0,0,0,.45), 0 0 40px var(--glow); }
.tile::after { content: ""; position: absolute; left: 12%; right: 12%; bottom: -26px; height: 16px; border-radius: 50%; background: rgba(0,0,0,.55); filter: blur(6px); }
.tile svg { position: absolute; inset: 20%; width: 60%; height: 60%; }
.tile svg * { fill: #fffaf0; stroke: #fffaf0; filter: drop-shadow(0 0 4px rgba(255,255,255,.8)); }
.ctitle { margin-top: 62px; font-family: "LDSerif", serif; font-style: italic; font-size: 50px; line-height: 1.05; color: var(--ink); }
.rate { position: absolute; left: 30px; bottom: 32px; font-size: 26px; letter-spacing: 6px; opacity: .85; }
.cnum { position: absolute; right: 28px; top: 30px; font-family: "LDSans", sans-serif; font-size: 24px; color: rgba(255,255,255,.4); }
.plate { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.win { position: absolute; left: 15%; right: 15%; top: 13%; bottom: 13%; border-radius: 22px; overflow: hidden;
       background: #161618; border: 1px solid rgba(255,255,255,.12); box-shadow: 0 50px 120px rgba(0,0,0,.75), 0 0 60px var(--glow); }
.bar { height: 54px; background: #1f1f22; display: flex; align-items: center; padding-left: 22px; gap: 10px; border-bottom: 1px solid rgba(255,255,255,.06); }
.bar i { width: 14px; height: 14px; border-radius: 50%; display: block; }
.wbody { position: absolute; top: 54px; left: 0; right: 0; bottom: 0; display: flex; }
.side { width: 21%; background: #131315; padding: 34px 24px; box-sizing: border-box; }
.side b, .ans b { display: block; height: 14px; border-radius: 7px; background: rgba(255,255,255,.08); margin-bottom: 22px; }
.main { flex: 1; position: relative; }
.shot { width: 100%; height: 100%; object-fit: cover; object-position: 50% 0%; display: block; }
.mhead { position: absolute; left: 9%; top: 9%; display: flex; align-items: center; gap: 18px; font-size: 40px; }
.mhead i { display: block; width: 360px; height: 22px; border-radius: 11px; background: rgba(255,255,255,.16); }
.side b.hi { background: rgba(255,255,255,.2); width: 70%; }
.ans { position: absolute; left: 9%; right: 12%; top: 26%; opacity: 0; }
.ans b { height: 18px; margin-bottom: 26px; background: rgba(255,255,255,.13); }
.input { position: absolute; left: 7%; right: 7%; bottom: 12%; height: 104px; border-radius: 26px; background: #1d1d20;
         border: 1px solid rgba(255,255,255,.14); display: flex; align-items: center; padding: 0 34px; box-sizing: border-box;
         font-family: "LDSans", sans-serif; font-size: 38px; color: #f2efe9; }
.spark-s { font-size: 34px; margin-right: 20px; }
.caret { width: 3px; height: 44px; background: var(--accent-l); margin-left: 4px; }
.send { position: absolute; right: 20px; width: 64px; height: 64px; border-radius: 50%; background: rgba(255,255,255,.12); }
.send.on { background: var(--accent-l); box-shadow: 0 0 30px var(--accent); }
.cursor { position: absolute; width: 46px; height: 46px; left: 0; top: 0; opacity: 0; filter: drop-shadow(0 4px 6px rgba(0,0,0,.6)); }
.cursor path { fill: #fff; stroke: #111; stroke-width: 1.2; }
.tcam { position: absolute; inset: 0; transform-origin: 50% 46%; }
.plate2 { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.blink { opacity: 0; }
.spot { position: absolute; inset: 0; mix-blend-mode: screen; pointer-events: none; }
.spot.warm { background: radial-gradient(ellipse 38% 70% at 50% -6%, rgba(255,214,150,.42) 0%, rgba(255,190,120,.10) 55%, transparent 75%); }
.spot.cold { background: radial-gradient(ellipse 38% 70% at 50% -6%, rgba(160,200,255,.36) 0%, rgba(120,160,230,.08) 55%, transparent 75%); }
.dust { position: absolute; border-radius: 50%; background: rgba(255,236,200,.7); box-shadow: 0 0 3px rgba(255,236,200,.6); }
.chat { position: absolute; left: 22%; right: 22%; bottom: 9%; height: 92px; border-radius: 46px; display: flex; align-items: center; padding: 0 34px;
        background: rgba(20,20,22,.62); border: 1px solid rgba(255,255,255,.22); backdrop-filter: blur(8px);
        font-family: "LDSans", sans-serif; font-size: 34px; color: #f6f2ea; box-shadow: 0 0 40px var(--glow); }
#leak { position: absolute; inset: 0; z-index: 40; opacity: 0; pointer-events: none;
        background: radial-gradient(ellipse at 30% 40%, rgba(255,250,235,1) 0%, rgba(255,214,150,.9) 40%, rgba(255,170,90,.5) 75%, rgba(255,140,60,.2) 100%); }
#grain { position: absolute; inset: -160px; z-index: 50; opacity: .07; mix-blend-mode: overlay; pointer-events: none;
         background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }
.warm-up { position: absolute; left: -9999px; top: 0; }
.dev.split { z-index: 12; background: transparent; }
.panel { position: absolute; left: 0; top: 0; width: 100%; height: __PANEL__px; background: var(--stage); overflow: hidden; }
.panel::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 6px;
                background: linear-gradient(90deg, rgba(0,0,0,0), var(--accent) 25%, var(--accent-l) 50%, var(--accent) 75%, rgba(0,0,0,0)); }
.panel .glow { top: 60%; }
.win.pw { left: 6%; right: 6%; top: __SAFETOP__px; bottom: 7%; }
.win.pw .bar { height: 40px; }
.win.pw .wbody { top: 40px; }
.win.pw .input { height: 150px; font-size: 64px; bottom: 10%; }
.win.pw .mhead { top: 12%; }
.win.pw .ans { top: 30%; }
.col.pc { left: 7%; width: 86%; top: __SAFETOP__px; height: calc(100% - __SAFETOP__px - 4%); }
"""

JS = r"""
(function () {
  var F = __FPS__, SHOTS = __SHOTS__, LEAKS = __LEAKS__, DROP = __DROP__, camZ = 1;
  function cl(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function camEase(p) { return 1 - Math.pow(1 - cl(p, 0, 1), 2.2); }          // half the move done at about 27%
  function outExpo(p) { p = cl(p, 0, 1); return p >= 1 ? 1 : 1 - Math.pow(2, -9 * p); }
  function h(a, b) { var x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x); }
  var cam = document.getElementById("cam"), leak = document.getElementById("leak"), grain = document.getElementById("grain");
  var devs = [].slice.call(document.querySelectorAll(".dev")).map(function (el) {
    return { el: el, s: +el.dataset.s, e: +el.dataset.e, k: el.className.replace(/.*k-/, "").split(" ")[0],
             timed: [].slice.call(el.querySelectorAll("[data-a]")), push: el.querySelector(".push"), num: el.querySelectorAll(".num"),
             fill: el.querySelector(".ring .fill"), tcam: el.querySelector(".tcam"), dust: [].slice.call(el.querySelectorAll(".dust")),
             blink: el.querySelector(".blink"), spot: el.querySelector(".spot"), cursor: el.querySelector(".cursor"),
             row: el.querySelector(".row"), split: el.classList.contains("split"), data: window.__LD[el.id] || {} };
  });
  function fmt(v, d) {
    var s = v.toFixed(d.dec);
    if (d.sep) { var parts = s.split("."); parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ","); s = parts.join("."); }
    return (d.prefix || "") + s + (d.unit || "") + (d.suffix || "");
  }
  function drawDev(d, t, f) {
    var lt = t - d.s, span = Math.max(0.2, d.e - d.s), p = lt / span;
    for (var i = 0; i < d.timed.length; i++) {
      var el = d.timed[i], a = +el.dataset.a, on = t >= a - 1e-4;
      if (el.classList.contains("card")) {
        var q = cl((t - a) / (14 / F), 0, 1);
        el.style.opacity = q.toFixed(3);
        el.style.transform = "translateY(" + ((1 - q) * 26).toFixed(1) + "px)";
      } else if (el.classList.contains("ans")) { el.style.opacity = cl((t - a) / (8 / F), 0, 1).toFixed(3); }
      else if (el.classList.contains("send")) { el.classList.toggle("on", on); }
      else if (el.classList.contains("caret")) { el.style.opacity = (!on && Math.floor(f / 8) % 2 === 0) || on ? 1 : 0; }
      else if (!el.classList.contains("cursor")) { el.style.opacity = on ? 1 : 0; }
    }
    if (d.push) {
      var z = d.k === "window" ? 1.08 - 0.08 * camEase(p) : (d.k === "number" ? 1.1 - 0.1 * camEase(p) : 1 + 0.05 * camEase(p));
      var px = d.k === "cards" ? (40 - 80 * camEase(p)) : 0;
      d.push.style.transform = "translateX(" + px.toFixed(2) + "px) scale(" + z.toFixed(4) + ")";
    }
    if (d.k === "number") {
      var c = d.data, q = outExpo((t - c.count_from) / Math.max(0.1, c.land - c.count_from));
      var txt = fmt(c.to * q, c);
      for (var j = 0; j < d.num.length; j++) d.num[j].textContent = txt;
      if (d.fill) { var C = 2 * Math.PI * 88; d.fill.style.strokeDasharray = C.toFixed(1); d.fill.style.strokeDashoffset = (C * (1 - 0.86 * q)).toFixed(1); }
    }
    if (d.tcam) {
      var mv = d.tcam.dataset.move, zz = mv === "pull" ? 1.16 - 0.16 * camEase(p) : 1 + 0.12 * camEase(p);
      d.tcam.style.transform = "scale(" + zz.toFixed(4) + ")";
      var f2 = Math.floor(f / 2) * 2, l2 = f2 / F - d.s;                       // the twin lives on 2s
      for (var k = 0; k < d.dust.length; k++) {
        var du = d.dust[k], v = +du.dataset.v, ph = +du.dataset.p;
        du.style.transform = "translate(" + (Math.sin(l2 * 0.7 + ph) * 18).toFixed(1) + "px," + (-l2 * v * 40).toFixed(1) + "px)";
        du.style.opacity = (0.35 + 0.5 * h(f2, k)).toFixed(2);
      }
      if (d.blink) { var bf = Math.floor(lt * F) % 76; d.blink.style.opacity = (bf >= 38 && bf < 42) ? 1 : 0; }
      if (d.spot) d.spot.style.opacity = (0.86 + 0.14 * Math.sin(l2 * 2.1)).toFixed(3);
    }
    if (d.cursor) {
      var ca = +d.cursor.dataset.a, cq = camEase((t - ca) / 0.45);
      d.cursor.style.opacity = t >= ca - 0.3 ? 1 : 0;
      var x0 = 1260, y0 = 940, x1 = 1500, y1 = 790;
      d.cursor.style.transform = "translate(" + (x0 + (x1 - x0) * cq).toFixed(1) + "px," + (y0 + (y1 - y0) * cq).toFixed(1) + "px)";
      d.cursor.style.filter = (cq > 0.05 && cq < 0.9) ? "blur(1.6px) drop-shadow(0 4px 6px rgba(0,0,0,.6))" : "drop-shadow(0 4px 6px rgba(0,0,0,.6))";
    }
  }
  function draw(t) {
    var f = Math.floor(t * F + 1e-4);
    var sh = null;
    for (var i = 0; i < SHOTS.length; i++) if (t >= SHOTS[i][0] - 1e-4 && t < SHOTS[i][1] - 1e-4) { sh = SHOTS[i]; break; }
    if (sh && cam) {
      var p = (t - sh[0]) / Math.max(0.1, sh[1] - sh[0]);
      if (sh[4] > 0) p = camEase((t - sh[0]) / sh[4]);               // the one big push: fast in, then it holds
      camZ = sh[2] + (sh[3] - sh[2]) * p;
    }
    var up = false;
    for (var u = 0; u < devs.length; u++) if (devs[u].split && t >= devs[u].s - 1e-4 && t < devs[u].e - 1e-4) up = true;
    if (cam) cam.style.transform = "translateY(" + (up ? DROP : 0) + "px) scale(" + camZ.toFixed(4) + ")";
    for (var j = 0; j < devs.length; j++) {
      var d = devs[j], on = t >= d.s - 1e-4 && t < d.e - 1e-4;
      d.el.style.display = on ? "block" : "none";
      if (on) drawDev(d, t, f);
    }
    var lk = 0, curve = [0.25, 0.7, 1, 0.78, 0.42, 0.15];
    for (var m = 0; m < LEAKS.length; m++) { var df = f - Math.round(LEAKS[m] * F) + 2; if (df >= 0 && df < curve.length) lk = Math.max(lk, curve[df]); }
    leak.style.opacity = lk;
    if (grain) grain.style.transform = "translate(" + Math.round(h(f, 1) * 150 - 75) + "px," + Math.round(h(f, 2) * 150 - 75) + "px)";
  }
  window.addEventListener("hf-seek", function (e) { draw(e.detail.time); });
  draw(0);
})();
"""


def hex_rgba(hx, a):
    hx = hx.lstrip("#")
    r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
    return "rgba(%d,%d,%d,%.2f)" % (r, g, b, a)


def text_columns(s):
    """Where the second voice goes: the empty side of the frame, clear of the face even in the close crop."""
    fx, z = float(s["face_x"]), float(s["punch"])
    side = s.get("side", "auto")
    if side == "auto":
        side = "right" if fx < 0.42 else "left"
    half = 0.13 * z                       # about half a face width, at the closer crop
    if side == "left":
        return 0.045, max(0.24, min(0.46, fx - half - 0.03))
    return min(0.76, max(0.54, fx + half + 0.03)), 0.955


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", nargs="?")
    ap.add_argument("--yes", action="store_true", help="build even if the plan is not marked approved")
    ap.add_argument("--cube", help="only write the grade as a .cube LUT to this path (for your own editor)")
    a = ap.parse_args()
    if a.cube:
        say("wrote %s" % write_cube(a.cube))
        return
    if not a.job:
        die("tell me the JOB folder")
    job = Path(a.job).resolve()
    if not (job / "plan.json").exists():
        die("no plan yet. Run: python scripts/plan.py %s" % job)
    p = load_json(job / "plan.json")
    if not p.get("approved") and not a.yes:
        die("the plan is not approved. Read %s, then run: python scripts/plan.py %s --approve" % (job / "PLAN.md", job))
    s = settings(job)
    video = Path(s.get("video", ""))
    if not video.exists():
        die("the video in %s is missing: %s" % (job / "settings.json", video))
    W, H = [int(x) for x in s["size"]]
    fps, lead = int(p["fps"]), int(p["lead_frames"])
    edit = job / "edit"
    (edit / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    exts = {}
    for key, name in (("serif_font", "serif"), ("sans_font", "sans"), ("number_font", "num")):
        src = resolve_font(s[key])
        if not src.exists():
            die("font not found: %s (setting %s)" % (src, key))
        exts[name] = src.suffix.lower()
        shutil.copy(src, edit / "assets" / "fonts" / (name + src.suffix.lower()))
    say("grading a copy of your video (this is the slow part of the build)")
    proxy = edit / "assets" / "aroll.mp4"
    make_proxy(video, proxy, s, W, H, fps)
    assets, data = {}, {}
    twin_dir = job / "twin"
    plates = sorted(x for x in twin_dir.glob("*") if x.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
                    and "_blink" not in x.stem) if twin_dir.exists() else []
    rnd = random.Random(11)
    cols = text_columns(s)
    twin_k = 0
    parts = []
    for i, d in enumerate(p["lines"]):
        extra = {}
        if d["device"] == "window":
            if not split_on(s):
                name = "plate_%d.jpg" % i
                make_plate(video, d["start"], edit / "assets" / name, W, H)
                assets["plate_%d" % i] = "assets/" + name
            for ext in (".png", ".jpg", ".jpeg", ".webp"):
                shot = job / "screens" / ("line%d%s" % (d["n"], ext))
                if shot.exists():
                    shutil.copy(shot, edit / "assets" / ("screen_%d%s" % (i, ext)))
                    assets["screen_%d" % i] = "assets/screen_%d%s" % (i, ext)
                    break
        if d["device"] == "twin":
            if not plates:
                die("line %d is a twin scene but %s has no pictures. Add them or run plan.py again." % (d["n"], twin_dir))
            src = plates[twin_k % len(plates)]
            shutil.copy(src, edit / "assets" / ("twin_%d%s" % (i, src.suffix.lower())))
            assets["twin_%d" % i] = "assets/twin_%d%s" % (i, src.suffix.lower())
            bl = src.with_name(src.stem + "_blink" + src.suffix)
            if bl.exists():
                shutil.copy(bl, edit / "assets" / ("blink_%d%s" % (i, bl.suffix.lower())))
                assets["blink_%d" % i] = "assets/blink_%d%s" % (i, bl.suffix.lower())
            d["chat"] = twin_k % 3 == 2
            twin_k += 1
            extra["dust"] = [(rnd.uniform(15, 85), rnd.uniform(5, 80), rnd.choice((2, 3, 3, 4, 6)), rnd.uniform(0.2, 0.9),
                              rnd.uniform(0, 6.28)) for _ in range(34)]
        if d["device"] == "number":
            data["d%d" % i] = {k: d[k] for k in ("to", "dec", "unit", "sep", "prefix", "suffix", "count_from", "land")}
        parts.append(device_html(i, d, extra, s, W, H, fps, lead, cols, assets))
    shots = [[x["start"], x["end"], x["z0"], x["z1"], x.get("ease", 0)] for x in p["shots"]]
    fx, fy = float(s["face_x"]) * W, float(s["face_y"]) * H
    css = (CSS.replace("__W__", str(W)).replace("__H__", str(H)).replace("__ACCENT__", s["accent"])
           .replace("__ACCENTL__", s["accent_light"]).replace("__STAGE__", s["stage"]).replace("__INK__", s["ink"])
           .replace("__GLOW__", hex_rgba(s["accent"], 0.34)).replace("__FX__", "%.0f" % fx).replace("__FY__", "%.0f" % fy)
           .replace("__FXP__", "%.0f" % (float(s["face_x"]) * 100)).replace("__FYP__", "%.0f" % (float(s["face_y"]) * 100))
           .replace("__PANEL__", "%.0f" % (float(s.get("panel", 0.38)) * H)).replace("__SAFETOP__", "%.0f" % (0.13 * H)).replace("__SERIFEXT__", exts["serif"]).replace("__SANSEXT__", exts["sans"]).replace("__NUMEXT__", exts["num"]))
    css = css.replace("rgba(186,153,38,.26)", hex_rgba(s["accent"], 0.26))
    js = JS.replace("__DROP__", "%.0f" % (float(s.get("drop", 0.21)) * H if split_on(s) else 0)).replace("__FPS__", str(fps)).replace("__SHOTS__", json.dumps(shots)).replace("__LEAKS__", json.dumps(p["leaks"]))
    dur = p["duration"]
    page = ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"UTF-8\" />\n"
            "<meta name=\"viewport\" content=\"width=%d, height=%d\" />\n<title>luxury-doc edit</title>\n<style>%s</style></head>\n<body>\n"
            "<div id=\"main\" data-composition-id=\"main\" data-start=\"0\" data-width=\"%d\" data-height=\"%d\" data-duration=\"%.3f\" data-no-timeline>\n"
            "<div class=\"warm-up\" aria-hidden=\"true\"><span style=\"font-family:LDSerif\">a</span><span style=\"font-family:LDSans\">a</span>"
            "<span style=\"font-family:LDNum\">1</span></div>\n"
            "<div id=\"cam\"><video id=\"aroll\" class=\"clip\" src=\"assets/aroll.mp4\" muted playsinline data-start=\"0\" "
            "data-duration=\"%.3f\" data-track-index=\"0\"></video>%s</div>\n%s"
            "<div id=\"leak\"></div><div id=\"grain\"></div>\n</div>\n<script>window.__LD = %s;</script>\n<script>%s</script>\n</body></html>\n"
            % (W, H, css, W, H, dur, dur, "" if s.get("edges", "dark") == "off" else '<div id="avig"></div>', "".join(parts),
               json.dumps(data), js))
    (edit / "index.html").write_text(page, encoding="utf-8")
    # the same graphics on a see-through page, for render.py --overlays (your own editor, your own A-roll)
    cam_start = page.index('<div id="cam">')
    cam_end = page.index("</video>", cam_start) + len("</video>")
    cam_end = page.index("</div>\n", cam_end + (len('<div id="avig"></div>') if page.startswith('<div id="avig">', cam_end) else 0)) + len("</div>")
    ov = page[:cam_start] + page[cam_end:]
    ov = ov.replace('<div id="grain"></div>', "").replace("html, body { margin: 0; background: #000; }",
                                                         "html, body { margin: 0; background: transparent; }")
    ov = ov.replace("overflow: hidden; background: #000; }", "overflow: hidden; background: transparent; }", 1)
    (edit / "overlay.html").write_text(ov, encoding="utf-8")
    offsets = make_sounds(job / "audio")
    save_json(job / "audio" / "offsets.json", offsets)
    counts = {}
    for d in p["lines"]:
        counts[d["device"]] = counts.get(d["device"], 0) + 1
    say("built %s: %s, %d A-roll shots, %.1f s" % (edit / "index.html", ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items())),
                                                  len(shots), dur))
    say("next: python scripts/render.py %s   (a draft first; it tells you how long before it starts)" % job)


if __name__ == "__main__":
    main()
