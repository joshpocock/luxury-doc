#!/usr/bin/env python3
"""Step 2: pick one graphic per spoken line and show it as a one-page plan. Nothing renders yet.

  python scripts/plan.py JOB                  write JOB/plan.json and JOB/PLAN.md from JOB/words.json
  python scripts/plan.py JOB --set 7=face     change line 7 (any device from the menu), then re-plan
  python scripts/plan.py JOB --clear 7        give line 7 back to the planner
  python scripts/plan.py JOB --approve        you read PLAN.md and said yes: the build may start

The menu: face (just you), serif (a line types on beside you), list (items stack beside you),
stage (a dark stage with one glow and the line), number (chrome digits count up and land on the
last syllable), cards (glass cards with lit icons, the chapter device), window (a framed app
window typing), twin (your illustrated twin under a spotlight; needs pictures in JOB/twin/).
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import die, load_json, norm, save_json, say, settings  # noqa: E402

MENU = ["face", "serif", "list", "stage", "number", "cards", "window", "twin"]
FULL = {"stage", "number", "cards", "window", "twin"}


def full_set(s):
    """Devices that cover you. In a vertical video (9:16) the app window stacks above you instead,
    so it does not count as full screen and the A-roll cuts keep going under it."""
    w, h = [int(x) for x in s.get("size", [1920, 1080])]
    return FULL - {"window"} if h > w else FULL
INTRO = 180.0

SMALL = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                       "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALES = {"hundred": 100, "thousand": 1e3, "million": 1e6, "billion": 1e9}
ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
STOP = set("a an the and or but so to of in on at for with by from as is are was were be been it its this that "
           "these those then than between over under into about my your our their his her i you we they me "
           "us them just very really".split())
HONEST = re.compile(r"\b(honestly|to be honest|the truth|not going to lie|i promise|trust me|i'm \w+\.|my name is|"
                    r"i run\b|subscribe\b|link in|in the description|be straight|i'll be real)", re.I)
STEP = re.compile(r"\b(step|part|chapter|phase|stage|number)\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b", re.I)
ANNOUNCE = re.compile(r"\b(two|three|four|five|six|seven|\d)\s+(things|ways|steps|reasons|rules|mistakes|parts|tips|"
                      r"secrets|problems|lessons|questions|ideas)\b", re.I)
ENUM = re.compile(r"^((one|two|three|four|five|first|second|third|fourth|fifth)[,:.]|number \w+[,:.]?)\s", re.I)
TECH = re.compile(r"\b(app|apps|website|site|youtube|google|claude|chatgpt|gpt|search|searched|prompt|typed?|click|"
                  r"screen|upload|download|email|dashboard|browser|file|folder|code|terminal|link|software|tool|"
                  r"settings|account|inbox|chat|spreadsheet|instagram|tiktok)\b", re.I)
TWIN = re.compile(r"\b(imagine|picture this|you open|you sit|you scroll|you're stuck|you spend|every day|every morning|"
                  r"i made|i took|i spent|i was|i sat|i tried|i built|when you|you wake|you try|you've never)\b", re.I)
CLAIM = re.compile(r"\b(biggest|best|secret|difference|nobody|everyone|most people|never|always|the reason|"
                   r"here's|why|only|exactly|the problem|the truth|on purpose)\b|\?", re.I)
CALL = re.compile(r"\b(comment|type|search|reply|text|dm)\s+(?:me\s+)?[\"'\u201c]?([A-Za-z][\w'-]*)", re.I)
COLD = re.compile(r"\b(problem|stuck|never|can't|cannot|fail|failed|wrong|bad|lose|lost|broke|hard|nobody|no one|"
                  r"waste|worse|mistake|tired)\b", re.I)


# ---------------------------------------------------------------- numbers

def _tokens(words, i0, i1):
    """(word index, token) pairs; hyphenated number words split into parts that share the word index."""
    out = []
    for i in range(i0, i1 + 1):
        for part in words[i]["text"].replace("‑", "-").split("-"):
            raw = part.lower().strip()
            t = re.sub(r"[^a-z0-9%$.,x]", "", raw).strip(".,")
            if (re.match(r"^,\d{3}\b", raw) or re.match(r"^\.\d", raw)) and out and DIGITS.match(out[-1][1]):
                out[-1] = (i, out[-1][1] + raw[:4])          # "31" then ",000" from some transcribers
                continue
            if t:
                out.append((i, t))
    return out


COUNTED = set("views followers subscribers people customers clients users members students sales downloads videos "
              "episodes posts hours days weeks months years dollars bucks percent times stars likes leads calls".split())
DIGITS = re.compile(r"^(\$)?(\d[\d,]*(?:\.\d+)?)(%|x|k|m|b)?$")


def find_number(words, i0, i1):
    """The biggest stat-worthy number spoken in words[i0..i1], or None.
    Returns {value, prefix, suffix, first, last} where first/last are word indexes of the spoken number."""
    toks = _tokens(words, i0, i1)
    best, k = None, 0
    while k < len(toks):
        _, t = toks[k]
        if not (DIGITS.match(t) or t in SMALL or t in TENS or (t == "a" and k + 1 < len(toks) and toks[k + 1][1] in SCALES)):
            k += 1
            continue
        total, cur, prefix, suffix, scaled, half, j = 0.0, 0.0, "", "", False, False, k
        first = toks[k][0]
        last = first
        while j < len(toks):
            wi, t = toks[j]
            m = DIGITS.match(t)
            nxt = toks[j + 1][1] if j + 1 < len(toks) else ""
            if m:
                prefix = prefix or (m.group(1) or "")
                cur += float(m.group(2).replace(",", ""))
                unit = m.group(3) or ""
                if unit in ("k", "m", "b"):
                    cur *= {"k": 1e3, "m": 1e6, "b": 1e9}[unit]
                    scaled = True
                elif unit:
                    suffix = unit
            elif t in SMALL or t in TENS:
                cur += SMALL.get(t, TENS.get(t, 0))
            elif t == "a" and nxt in SCALES:
                cur = max(cur, 1)
            elif t == "hundred":
                cur = max(cur, 1) * 100
                scaled = True
            elif t in SCALES:
                cur = max(cur, 1) * SCALES[t] + (0.5 * SCALES[t] if half else 0)
                total, cur, half, scaled = total + cur, 0.0, False, True
            elif t == "and" and nxt == "a" and j + 2 < len(toks) and toks[j + 2][1] == "half":
                half, j = True, j + 2
                last = toks[j][0]
                j += 1
                continue
            elif t == "and" and (nxt in SMALL or nxt in TENS) and j > k and toks[j - 1][1] == "hundred":
                pass
            elif t == "%":
                suffix = "%"
            elif t in ("percent", "per"):
                suffix = "%"
                if t == "per" and nxt == "cent":
                    j += 1
            elif t in ("dollars", "bucks"):
                prefix = "$"
            elif t in ("times",) and (total + cur) < 100:
                suffix = "x"
            else:
                break
            last = wi
            j += 1
        value = total + cur
        if half and value:
            value += 0.5
        after = norm(words[last + 1]["text"]) if last + 1 <= i1 else ""
        worthy = suffix or prefix or scaled or value >= 100 or (value >= 10 and after in COUNTED)
        is_year = (1900 <= value <= 2100) and not (scaled or suffix or prefix)
        if worthy and not is_year and value > 0 and (best is None or value > best["value"]):
            best = {"value": value, "prefix": prefix, "suffix": suffix, "first": first, "last": last}
        k = max(j, k + 1)
    return best


def number_display(value, prefix="", suffix=""):
    """What the chrome digits land on, and how to count to it: (text, to, decimals, unit, separators)."""
    unit = ""
    if value >= 1e9:
        to, unit = value / 1e9, "B"
    elif value >= 1e6:
        to, unit = value / 1e6, "M"
    else:
        to = value
    dec = 0 if abs(to - round(to)) < 1e-9 else 1
    sep = to >= 10000
    body = ("{:,.%df}" % dec).format(to) if sep else ("{:.%df}" % dec).format(to)
    return prefix + body + unit + suffix, round(to, 3), dec, unit, sep


# ---------------------------------------------------------------- lines

def split_lines(words, max_words=18, pause=0.6):
    """Spoken lines: break at sentence ends, long pauses, and at a comma inside very long sentences."""
    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        end = w["text"][-1:] in ".?!"
        gap = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 0
        if end or gap >= pause or i == len(words) - 1:
            lines.append(cur)
            cur = []
    out = []

    def cut(ln):
        if len(ln) <= max_words:
            out.append(ln)
            return
        marks = [k for k in range(2, len(ln) - 3) if words[ln[k]]["text"][-1:] in ",;:"]
        if not marks:
            marks = [k for k in range(3, len(ln) - 3) if norm(words[ln[k + 1]]["text"]) in ("and", "but", "so", "because")
                     and not (norm(words[ln[k]]["text"]) in SMALL or norm(words[ln[k]]["text"]) in TENS
                              or norm(words[ln[k]]["text"]).replace(",", "").isdigit())]
        if not marks:
            out.append(ln)
            return
        k = min(marks, key=lambda c: abs(c - len(ln) / 2))
        cut(ln[:k + 1])
        cut(ln[k + 1:])
    for ln in lines:
        cut(ln)
    return [(ln[0], ln[-1]) for ln in out if ln]


def clean_text(words, i0, i1):
    t = " ".join(w["text"] for w in words[i0:i1 + 1]).strip()
    t = re.sub(r"^(and|so|but|then|or)\s+", "", t, flags=re.I)
    t = t.rstrip(",;:. ")
    return t[:1].upper() + t[1:] if t else t


def key_span(words, i0, i1, most=8):
    """The words worth showing: the whole line if short, else its fullest clause, cut to `most` words."""
    if i1 - i0 + 1 <= most:
        return i0, i1
    clauses, start = [], i0
    for i in range(i0, i1 + 1):
        if words[i]["text"][-1:] in ",;:" or i == i1:
            clauses.append((start, i))
            start = i + 1

    def weight(c):
        return sum(len(norm(words[i]["text"])) for i in range(c[0], c[1] + 1) if norm(words[i]["text"]) not in STOP)
    a, b = max(clauses, key=weight)
    while a < b and norm(words[a]["text"]) in ("and", "so", "but", "then", "or"):
        a += 1
    return a, min(b, a + most - 1)


def list_items(words, i0, i1):
    """Three or more short comma-separated items, as (first, last) word spans."""
    chunks, start = [], i0
    for i in range(i0, i1 + 1):
        if words[i]["text"][-1:] in ",;.!?" or i == i1:
            chunks.append((start, i))
            start = i + 1
    short = [c for c in chunks if 1 <= c[1] - c[0] + 1 <= 4]
    if len(short) >= 3 and len(short) >= len(chunks) - 1:
        return short[:5]
    return None


def classify(words, i0, i1, dur):
    """Candidate devices for one line, best first, with the reason a person would give."""
    text = " ".join(w["text"] for w in words[i0:i1 + 1])
    n = i1 - i0 + 1
    c = []
    if HONEST.search(text) or dur < 0.7:
        c.append(("face", 6, "an honest or personal line stays on your face"))
    num = find_number(words, i0, i1)
    if num:
        c.append(("number", 5, "a number gets its own moment"))
    if STEP.search(text):
        c.append(("cards", 4.6, "a new step: the chapter cards come back"))
    elif ANNOUNCE.search(text):
        c.append(("cards", 4.2, "you announce a count: one card per item"))
    if list_items(words, i0, i1):
        c.append(("list", 4.4, "a spoken list stacks beside you, one item per word"))
    if ENUM.match(text):
        c.append(("serif", 3.8, "a list item lands beside you"))
    if TECH.search(text):
        c.append(("window", 3.1, "you mention an app or a screen: a framed window"))
    if TWIN.search(text) and dur >= 1.4:
        c.append(("twin", 3.3, "a situation: your twin acts it out"))
    if CLAIM.search(text) and n >= 4:
        c.append(("stage", 2.7, "a big claim gets the dark stage"))
    if 3 <= n <= 14:
        c.append(("serif", 2.0, "a second voice types the key words"))
    c.append(("face", 1.0, "just you"))
    seen, out = set(), []
    for d in sorted(c, key=lambda x: -x[1]):
        if d[0] not in seen:
            seen.add(d[0])
            out.append(d)
    return out, num


def question_runs(lines, most_words=7):
    """Two or more short questions in a row ("Who is it? What are they wearing?") become one list.
    Returns {first index: last index} and {covered index: line number of the list}."""
    qrun, covered, k = {}, {}, 0
    while k < len(lines):
        j = k
        while j < len(lines) and lines[j]["text"].rstrip().endswith("?") and len(lines[j]["text"].split()) <= most_words:
            j += 1
        if j - k >= 2:
            qrun[k] = j - 1
            for m in range(k + 1, j):
                covered[m] = lines[k]["n"]
            k = j
        else:
            k += 1
    return qrun, covered


def window_span(words, i0, i1, most=6):
    """For an app window: start at the app's name (a capitalised word that is not the first word, or a
    tech word), not at the filler that opens the line."""
    for i in range(i0 + 1, i1 + 1):
        raw = words[i]["text"].strip(" ,.:;!?\"'")
        if (raw[:1].isupper() and raw not in ("I", "I'm", "I've", "I'll")) or TECH.fullmatch(raw.lower() or "-"):
            end = i
            while (end < min(i1, i + most - 1) and words[end]["text"][-1:] not in ".?!"
                   and norm(words[end + 1]["text"]) not in ("because", "and", "so", "but", "which", "that", "to")):
                end += 1
            return i, end
    return key_span(words, i0, i1, most)


def _score(cands, dev):
    return next((sc for d, sc, _ in cands if d == dev), 0)


def cut_at(t, fps, lead):
    """A cut that lands `lead` frames before time t, on a whole frame."""
    return max(0.0, (round(t * fps) - lead) / fps)


# ---------------------------------------------------------------- the one word to remember

def key_word(words, lines, s):
    """The one word people need to remember, and the moment the biggest camera push lands on it.
    A word you ask for in a call to action ("comment X", "search X", "type X") wins: it is the word the
    viewer has to act on, so the push lands on that last mention. Otherwise every content word is scored:
    +2 for each time it comes back, +3 for a name (a capital letter mid-sentence), +2 in the opening line,
    +1 in the closing line, +1 in a big-claim line; the push lands on its first mention.
    Returns {word, t, i, line, why} or None. settings key: auto, a word of your own, or off."""
    want = str(s.get("key", "auto") or "auto").strip()
    if want.lower() == "off" or not words:
        return None
    line_of = {}
    for ln in lines:
        for i in range(ln["w0"], ln["w1"] + 1):
            line_of[i] = ln["n"]

    def hit(i, why):
        return {"word": words[i]["text"].strip(" ,.:;!?\"'\u201c\u201d"), "t": round(words[i]["start"], 3), "i": i,
                "line": line_of.get(i, 1), "why": why}
    if want.lower() != "auto":
        k = norm(want)
        found = [i for i, w in enumerate(words) if norm(w["text"]).strip("'") == k]
        if not found:
            return None
        return hit(found[-1] if lines and line_of.get(found[-1]) == lines[-1]["n"] else found[0], "your choice")
    tail0 = lines[-2]["w0"] if len(lines) >= 2 else 0        # a call to action lives in the closing lines
    text = " ".join(w["text"] for w in words[tail0:])
    calls = [m for m in CALL.finditer(text) if norm(m.group(2)) not in STOP and norm(m.group(2)) not in ("for", "it", "up", "out")]
    if calls:
        target = norm(calls[-1].group(2)).strip("'")
        for i in range(len(words) - 1, tail0 - 1, -1):
            if norm(words[i]["text"]).strip("'") == target and i > 0 and norm(words[i - 1]["text"]) in (
                    "comment", "type", "search", "reply", "text", "dm", "me"):
                verb = norm(words[i - 1]["text"])
                return hit(i, "it is the word you ask people to %s" % ("send you" if verb == "me" else verb))

    def stem(x):
        x = norm(x).strip("'")
        for suf in ("ing", "ed", "s"):
            if x.endswith(suf) and len(x) - len(suf) >= 4:
                return x[:-len(suf)]
        return x
    first, last = (lines[0]["n"], lines[-1]["n"]) if lines else (1, 1)
    score, seen = {}, {}
    for i, w in enumerate(words):
        raw = w["text"].strip(" ,.:;!?\"'\u201c\u201d")
        k = stem(raw)
        if len(k) < 3 or norm(raw) in STOP or not k.isalpha():
            continue
        ln = line_of.get(i, first)
        name = raw[:1].isupper() and i > 0 and words[i - 1]["text"][-1:] not in ".?!" and raw not in ("I", "I'm", "I've", "I'll")
        sc = (3 if name else 0) + (2 if ln == first else 0) + (1 if ln == last else 0)
        ltext = next((x["text"] for x in lines if x["n"] == ln), "")
        sc += 1 if CLAIM.search(ltext) else 0
        if k in seen:
            score[k] += 2 + max(0, sc - score.get(k + "#best", 0))
            score[k + "#best"] = max(score.get(k + "#best", 0), sc)
        else:
            seen[k] = i
            score[k], score[k + "#best"] = sc, sc
    best = max((k for k in seen), key=lambda k: (score[k], -seen[k]), default=None)
    if best is None:
        return None
    return hit(seen[best], "comes back the most and carries the video (score %d)" % score[best])


# ---------------------------------------------------------------- the planner

def plan(words, duration, s, overrides=None, twin_plates=0):
    fps, lead = int(s["fps"]), int(s["lead_frames"])
    overrides = overrides or {}
    spans = split_lines(words)
    lines = []
    for n, (i0, i1) in enumerate(spans, 1):
        start = words[i0]["start"]
        nxt = words[spans[n][0]]["start"] if n < len(spans) else duration
        lines.append({"n": n, "w0": i0, "w1": i1, "start": round(start, 3), "end": round(words[i1]["end"], 3),
                      "cut": round(0.0 if n == 1 else cut_at(start, fps, lead), 4),
                      "next_cut": round(cut_at(nxt, fps, lead) if n < len(spans) else duration, 4),
                      "text": " ".join(w["text"] for w in words[i0:i1 + 1])})
    # step titles for the chapter cards, found across the whole video
    steps = []
    for ln in lines:
        m = STEP.search(ln["text"])
        if m:
            rest = ln["text"][m.end():].strip(" ,:.-")
            steps.append(" ".join(rest.split()[:4]).rstrip(",.:;") or m.group(0))
    twin_mode = s.get("twin", "some")
    twin_ok = twin_plates > 0 and twin_mode != "off"
    twin_cap = {"some": 0.17, "lots": 0.4}.get(twin_mode, 0)
    full_time = twin_time = 0.0
    last_full_type, run_full, step_k = None, 0.0, 0
    chosen = []
    qrun, covered = question_runs(lines)
    key = key_word(words, lines, s)
    FULL = full_set(s)
    for k, ln in enumerate(lines):
        dur = ln["next_cut"] - ln["cut"]
        cands, num = classify(words, ln["w0"], ln["w1"], dur)
        intro = ln["cut"] < INTRO
        if intro and ln["cut"] > 3 and full_time / max(ln["cut"], 1) < 0.34:
            # under the look's full-screen share: a dark stage or card beats one more line of text
            cands = sorted([(d, sc + (1.5 if d in FULL else 0), r) for d, sc, r in cands], key=lambda x: -x[1])
        share_cap = 0.48 if intro else 0.40
        # pace: about 9.5 graphics a minute in the first 3 minutes, about 6 after, a little front-loaded
        spent = sum(1 for c in chosen if c["device"] != "face")
        allowed = (9.5 * min(ln["next_cut"], INTRO) + 6.0 * max(0.0, ln["next_cut"] - INTRO)) / 60 + 1.2
        pick, why = None, ""
        forced = overrides.get(str(ln["n"]))
        if forced in MENU:
            pick, why = forced, "your choice"
            if forced == "twin" and not twin_ok:
                pick, why = "stage", "your choice was twin, but JOB/twin/ has no pictures, so a dark stage"
            if forced == "number" and not num:
                pick, why = "stage", "your choice was number, but no number is spoken here, so a dark stage"
        elif key and key["line"] == ln["n"]:
            pick, why = "face", 'stays on you: the one word "%s" gets the biggest camera push here' % key["word"]
        elif k in covered:
            pick, why = "face", "stacked in the question list on line %d" % covered[k]
        elif k in qrun:
            pick, why = "list", "short questions in a row stack beside you, one per question"
        elif ENUM.match(ln["text"]) and not HONEST.search(ln["text"]):
            pick, why = "serif", "a numbered item: every item in the list gets the same device"
        else:
            for dev, _, reason in cands:
                dur = ln["next_cut"] - ln["cut"]
                if dev == "number" and num and words[num["first"]]["start"] - ln["start"] > 1.5:
                    dur = ln["next_cut"] - cut_at(words[num["first"]]["start"], fps, lead)
                if dev in FULL:
                    if dur < 0.9:
                        continue
                    if dev == last_full_type and run_full > 0:
                        continue
                    if run_full + dur > 7.0:
                        continue
                    if (full_time + dur) / max(ln["next_cut"], 30.0) > share_cap:
                        continue
                    if dev == "twin" and (not twin_ok or (twin_time + dur) / max(min(ln["next_cut"], INTRO), 20) > twin_cap):
                        continue
                if dev != "face" and k > 0 and spent + 1 > allowed - (0.5 if _score(cands, dev) < 3 else 0):
                    continue
                pick, why = dev, reason
                break
            if pick is None:
                pick, why = "face", "just you (the graphics budget for this minute is spent)"
            # spend graphics up front: a long quiet stretch gets the second voice
            if pick == "face" and not HONEST.search(ln["text"]) and dur >= 1.2 and spent + 1 <= allowed:
                last_dev = max([c["end"] for c in chosen if c["device"] != "face"] or [0])
                if ln["cut"] - last_dev > (6.5 if intro else 12) and 3 <= ln["w1"] - ln["w0"] + 1:
                    pick, why = "serif", "a long stretch with nothing: the second voice keeps it moving"
        entry = {"n": ln["n"], "text": ln["text"], "device": pick, "why": why, "start": ln["cut"], "end": ln["next_cut"],
                 "said_from": ln["start"], "said_to": ln["end"]}
        if pick == "list" and k in qrun and str(ln["n"]) not in overrides:
            last = lines[qrun[k]]
            entry["end"] = last["next_cut"]
            entry["items"] = [[{"w": words[i]["text"].strip(), "t": round(words[i]["start"], 3)} for i in range(q["w0"], q["w1"] + 1)]
                              for q in lines[k:qrun[k] + 1]]
        else:
            entry.update(payload(pick, words, ln, num, steps, step_k, s, fps, lead, k, lines))
        if pick == "cards" and STEP.search(ln["text"]):
            step_k += 1
        chosen.append(entry)
        if pick in FULL:
            full_time += entry["end"] - entry["start"]
            twin_time += (entry["end"] - entry["start"]) if pick == "twin" else 0
            run_full = run_full + (entry["end"] - entry["start"]) if last_full_type else (entry["end"] - entry["start"])
            last_full_type = pick
        else:
            run_full, last_full_type = 0.0, None
    shots = aroll_shots(chosen, words, duration, s)
    if key:
        shots, key = hero_push(shots, key, chosen, s)
    sound, drops, leaks = sound_plan(chosen, duration, s)
    stats = summarise(chosen, shots, duration, FULL)
    return {"approved": False, "fps": fps, "lead_frames": lead, "size": s["size"], "duration": round(duration, 3),
            "lines": chosen, "shots": shots, "sound": sound, "drops": drops, "leaks": leaks, "stats": stats, "key": key}


def payload(dev, words, ln, num, steps, step_k, s, fps, lead, k, lines):
    """What the device shows, with the spoken time of every word it reveals."""
    i0, i1 = ln["w0"], ln["w1"]

    def timed(a, b):
        while a < b and norm(words[a]["text"]) in ("and", "so", "but", "then", "or"):
            a += 1
        return [{"w": words[i]["text"].strip(), "t": round(words[i]["start"], 3)} for i in range(a, b + 1)]
    p = {}
    if dev == "number" and num:
        text, to, dec, unit, sep = number_display(num["value"], num["prefix"], num["suffix"])
        label = []
        for i in range(num["last"] + 1, min(i1, num["last"] + 3) + 1):
            wn = norm(words[i]["text"])
            if not wn or wn in STOP or not wn.isalpha():
                break
            label.append(words[i]["text"].strip(",.;:!?"))
        land = words[num["last"]]["end"] - 1.5 / fps
        start = ln["cut"]
        if words[num["first"]]["start"] - ln["start"] > 1.5:     # the number comes late: cut in on it
            start = cut_at(words[num["first"]]["start"], fps, lead)
        p.update({"start": round(start, 4), "show": text, "to": to, "dec": dec, "unit": unit, "sep": sep,
                  "prefix": num["prefix"], "suffix": num["suffix"], "label": " ".join(label),
                  "count_from": round(max(start + 3 / fps, land - 1.1), 3), "land": round(land, 3)})
    elif dev == "cards":
        m = STEP.search(ln["text"])
        if m and steps:
            p.update({"items": steps[:6], "active": min(step_k, len(steps) - 1), "header": clean_text(words, i0, i1)})
        else:
            am = ANNOUNCE.search(ln["text"])
            count = 3
            if am:
                w = am.group(1).lower()
                count = int(w) if w.isdigit() else SMALL.get(w, 3)
            items = []
            for nxt in lines[k + 1:k + 1 + 8]:
                em = ENUM.match(nxt["text"])
                if em and len(items) < count:
                    rest = nxt["text"][em.end():].split()
                    items.append(" ".join(rest[:4]).rstrip(",.;:") or em.group(1).title())
            while len(items) < count:
                items.append(["One", "Two", "Three", "Four", "Five", "Six", "Seven"][len(items)])
            p.update({"items": items[:6], "active": -1, "header": clean_text(words, *key_span(words, i0, i1, 7))})
        p["glyph_at"] = round(ln["cut"] + 2 / fps, 3)
    elif dev == "list":
        p["items"] = [timed(a, b) for a, b in list_items(words, i0, i1)]
    elif dev in ("serif", "stage", "twin", "window"):
        a, b = (window_span(words, i0, i1) if dev == "window"
                else key_span(words, i0, i1, {"serif": 8, "stage": 9, "twin": 6}[dev]))
        p["words"] = timed(a, b)
        if dev == "twin":
            p["tone"] = "cold" if COLD.search(ln["text"]) else "warm"
            p["move"] = "push" if k % 2 == 0 else "pull"
        if dev == "stage":
            p["fg_glyph"] = k % 2 == 0
    return p


def aroll_shots(lines, words, duration, s):
    """Cut the A-roll between your wide frame and the closer crop. Shots stay 1.5 to 3 s in the first
    3 minutes (3 to 8 s after), every cut on a word, never inside a line of text."""
    fps, lead = int(s["fps"]), int(s["lead_frames"])
    inserts = sorted((ln["start"], ln["end"]) for ln in lines if ln["device"] in full_set(s))
    gaps, t = [], 0.0
    for a, b in inserts:
        if a - t > 1e-3:
            gaps.append((t, a))
        t = max(t, b)
    if duration - t > 1e-3:
        gaps.append((t, duration))
    overlays = [(ln["start"], ln["end"]) for ln in lines if ln["device"] in ("serif", "list")]
    cands = sorted({cut_at(w["start"], fps, lead) for k, w in enumerate(words)
                    if k == 0 or w["start"] - words[k - 1]["end"] >= 0.08 or words[k - 1]["text"][-1:] in ".,?!;:"})
    shots, wide = [], True
    for a, b in gaps:
        cur = a
        while True:
            intro = cur < INTRO
            lo, hi, aim = (1.5, 3.0, 2.2) if intro else (3.0, 8.0, 4.8)
            if b - cur <= hi + 0.3:
                break
            ok = [c for c in cands if cur + lo <= c <= min(cur + hi, b - lo * 0.6)
                  and not any(o0 + 1e-3 < c < o1 - 1e-3 for o0, o1 in overlays)]
            if not ok:
                ok = [c for c in cands if cur + lo <= c <= b - lo * 0.6
                      and not any(o0 + 1e-3 < c < o1 - 1e-3 for o0, o1 in overlays)][:1]
            if not ok:
                break
            c = min(ok, key=lambda x: abs(x - (cur + aim)))
            shots.append(_shot(cur, c, wide, s))
            wide, cur = not wide, c
        shots.append(_shot(cur, b, wide, s))
        wide = not wide
    return shots


def _shot(a, b, wide, s):
    z = 1.0 if wide else float(s["punch"])
    return {"start": round(a, 4), "end": round(b, 4), "framing": "wide" if wide else "close", "z0": z, "z1": round(z * 1.03, 4)}


def hero_push(shots, key, lines, s):
    """Save the biggest camera push of the video for the one word: a hard cut 2 frames before the word
    into the closer crop, then a fast push (0.45 s) to `hero_push`, held to the end of the shot (at most 2.6 s).
    Every other shot keeps its gentle 3% drift, so nothing else comes close."""
    fps, lead = int(s["fps"]), int(s["lead_frames"])
    c = cut_at(key["t"], fps, lead)
    host = next((x for x in shots if x["start"] - 1e-3 <= c < x["end"] - 1e-3), None)
    if host is None:
        return shots, dict(key, z=None, note="the word sits under a full-screen graphic, so no push")
    top = max([x["z1"] for x in shots] + [1.0])
    z = round(max(float(s.get("hero_push", 1.5)), top * 1.12), 3)
    out = []
    for x in shots:
        if x is not host:
            out.append(x)
            continue
        if c - x["start"] >= 0.4:
            out.append(dict(x, end=round(c, 4), z1=round(x["z0"] + (x["z1"] - x["z0"]) * (c - x["start"]) / max(1e-3, x["end"] - x["start"]), 4)))
        else:
            c = x["start"]
        end = min(x["end"], c + 2.6)
        out.append({"start": round(c, 4), "end": round(end, 4), "framing": "push", "z0": float(s["punch"]), "z1": z,
                    "ease": 0.45, "hero": True})
        if x["end"] - end > 1e-3:
            out.append(_shot(end, x["end"], True, s))
    return out, dict(key, z=z, cut=round(c, 4))


def sound_plan(lines, duration, s):
    """Silence is the default. One impact at the top, a music drop before the biggest reveal of each
    minute with a low boom on the reveal, a bell on the first chapter card. At most 1 in 4 graphics gets a sound."""
    if s.get("sound", "on") == "off":
        return [], [], []
    devs = [ln for ln in lines if ln["device"] != "face"]
    cap = max(1, int(len(devs) * 0.25 + 1e-9))
    sound, drops, leaks = [{"type": "impact", "t": 0.05}], [], []
    used = 0
    for m0 in range(0, int(duration // 60) + 1):
        pool = [ln for ln in devs if m0 * 60 <= ln["start"] < (m0 + 1) * 60 and ln["start"] >= 6
                and ln["device"] in ("number", "cards", "stage", "twin", "window")]
        if not pool or used >= cap:
            continue
        rank = {"number": 3, "cards": 2, "stage": 1, "twin": 1, "window": 0}
        best = max(pool, key=lambda ln: (rank[ln["device"]], ln.get("to", 0) * (1000 if ln.get("unit") == "M" else 1)))
        t = best["start"]
        a = max(t - 2.6, drops[-1][1] + 4 if drops else 0.5)
        if t - a >= 1.6:
            drops.append([round(a, 3), round(t, 3)])
        sound.append({"type": "boom", "t": round(t, 3), "line": best["n"]})
        used += 1
        if best["start"] < INTRO and len(leaks) < 2:
            leaks.append(round(t, 4))
    first_cards = next((ln for ln in devs if ln["device"] == "cards"), None)
    if first_cards and used < cap and not any(abs(x["t"] - first_cards["start"]) < 0.05 for x in sound):
        sound.append({"type": "bell", "t": round(first_cards["start"], 3), "line": first_cards["n"]})
    first_twin = next((ln for ln in devs if ln["device"] == "twin"), None)
    if first_twin and first_twin["start"] < INTRO and len(leaks) < 2 and first_twin["start"] not in leaks:
        leaks.append(round(first_twin["start"], 4))
    return sorted(sound, key=lambda x: x["t"]), drops, sorted(leaks)


def summarise(lines, shots, duration, FULL=FULL):
    intro_end = min(INTRO, duration)
    devs = [ln for ln in lines if ln["device"] != "face" and ln["start"] < intro_end]
    full = sum(min(ln["end"], intro_end) - ln["start"] for ln in lines if ln["device"] in FULL and ln["start"] < intro_end)
    counts = {}
    for ln in lines:
        counts[ln["device"]] = counts.get(ln["device"], 0) + 1
    return {"lines": len(lines), "graphics_per_min_intro": round(len(devs) / max(intro_end, 1) * 60, 2),
            "full_share_intro": round(full / max(intro_end, 1), 3), "aroll_shots": len(shots), "counts": counts}


def show(ln):
    d = ln["device"]
    if d == "number":
        return "chrome digits count to %s%s" % (ln.get("show", "?"), (" " + ln["label"]) if ln.get("label") else "")
    if d in ("serif", "stage", "twin", "window"):
        txt = " ".join(w["w"] for w in ln.get("words", [])).strip(" ,.")
        lead = {"serif": "types beside you", "stage": "dark stage, one glow", "twin": "your twin, %s light, %s in" %
                (ln.get("tone", "warm"), ln.get("move", "push")), "window": "app window types"}[d]
        return '%s: "%s"' % (lead, txt)
    if d == "list":
        return "stacks beside you: " + " / ".join(" ".join(w["w"] for w in it).strip(" ,.") for it in ln.get("items", []))
    if d == "cards":
        act = ln.get("active", -1)
        items = ", ".join(("[%s]" % x) if i == act else x for i, x in enumerate(ln.get("items", [])))
        return "glass cards: " + items
    return "just you"


def write_page(job, p):
    st = p["stats"]
    rows = ["# The plan (nothing is rendered yet)", "",
            "%d lines, %.1f s. First 3 minutes: %.1f graphics a minute (the look: about 9 to 10), %d%% of the time on a "
            "full-screen graphic (the look: 34 to 52%%). %d A-roll shots. %d sounds, %d music drop(s)." %
            (st["lines"], p["duration"], st["graphics_per_min_intro"], round(st["full_share_intro"] * 100),
             st["aroll_shots"], len(p["sound"]), len(p["drops"])), ""]
    k = p.get("key")
    if k:
        rows += ['The one word people need to remember: **%s** (line %d, %d:%04.1f). %s' % (
            k["word"], k["line"], int(k["t"] // 60), k["t"] % 60,
            ("The biggest camera push of the video (%.2fx, a hard cut 2 frames before the word) lands on it. Why this word: %s."
             % (k["z"], k["why"])) if k.get("z") else k.get("note", "")), ""]
    rows += [
            "| # | time | you say | it shows | why |", "|---|---|---|---|---|"]
    for ln in p["lines"]:
        said = ln["text"] if len(ln["text"]) <= 70 else ln["text"][:67] + "..."
        rows.append("| %d | %d:%04.1f | %s | **%s** %s | %s |" % (ln["n"], int(ln["said_from"] // 60), ln["said_from"] % 60,
                    said.replace("|", "/"), ln["device"], show(ln).replace("|", "/"), ln["why"]))
    rows += ["", "Change any line: `python scripts/plan.py %s --set 7=face` (menu: %s)." % (job.as_posix(), ", ".join(MENU)),
             "When it looks right: `python scripts/plan.py %s --approve`." % job.as_posix()]
    (job / "PLAN.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job")
    ap.add_argument("--set", dest="sets", action="append", default=[], help="LINE=DEVICE, for example 7=face")
    ap.add_argument("--clear", action="append", default=[], help="give a line back to the planner")
    ap.add_argument("--approve", action="store_true", help="mark the plan approved after you read PLAN.md")
    a = ap.parse_args()
    job = Path(a.job)
    if a.approve:
        if not (job / "plan.json").exists():
            die("no plan yet. Run: python scripts/plan.py %s" % job)
        p = load_json(job / "plan.json")
        p["approved"] = True
        save_json(job / "plan.json", p)
        say("plan approved. Next: python scripts/build.py %s" % job)
        return
    if not (job / "words.json").exists():
        die("no %s. Run transcribe.py first." % (job / "words.json"))
    ov_path = job / "overrides.json"
    ov = load_json(ov_path) if ov_path.exists() else {}
    for item in a.sets:
        n, _, dev = item.partition("=")
        if dev not in MENU or not n.isdigit():
            die("--set wants LINE=DEVICE with a device from: %s" % ", ".join(MENU))
        ov[n] = dev
    for n in a.clear:
        ov.pop(str(n), None)
    if a.sets or a.clear:
        save_json(ov_path, ov)
    w = load_json(job / "words.json")
    count = len(split_lines(w["words"]))
    for n in list(ov):
        if not (1 <= int(n) <= count):
            ov.pop(n)
            save_json(ov_path, ov)
            die("line %s is not in the plan: it has lines 1 to %d. Check PLAN.md for the number." % (n, count))
    twin_dir = job / "twin"
    plates = [x for x in twin_dir.glob("*") if x.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
              and "_blink" not in x.stem] if twin_dir.exists() else []
    p = plan(w["words"], w["duration"], settings(job), ov, len(plates))
    save_json(job / "plan.json", p)
    write_page(job, p)
    say("planned %d lines. Read %s, change anything, then approve it." % (len(p["lines"]), job / "PLAN.md"))
    if not plates and settings(job).get("twin") != "off":
        say("no twin pictures in %s, so story lines get the dark stage instead. See references/twin.md." % twin_dir)


if __name__ == "__main__":
    main()
