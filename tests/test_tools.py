import re
import sys
import tempfile
import unittest
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import _common  # noqa: E402
import build  # noqa: E402
import check  # noqa: E402
import plan as plan_mod  # noqa: E402
import render  # noqa: E402
import selftest  # noqa: E402
import transcribe  # noqa: E402
import make  # noqa: E402
import io
import contextlib
import json as _json

EM = chr(0x2014)

SCRIPT = ("Most people film their videos the hard way. I spent three weeks fixing that. "
          "Step one: the room. You open the app and you freeze, every single time. "
          "Here's the truth about lighting. Lamps, candles, windows, practicals. "
          "One channel grew to thirty-one thousand subscribers in a year. "
          "Another passed six and a half million views. Honestly, I did not expect that. "
          "Step two: the camera. Search for a better phone and you get nothing useful. "
          "Three things matter here. One, the lens. Two, the height. Three, the distance. "
          "That is the whole idea, and it works on any video you film at home.")


def timed(text=SCRIPT, wps=2.7, pause_every=7):
    out, t = [], 0.1
    for k, w in enumerate(text.split()):
        d = 0.18 + 0.035 * len(w)
        out.append({"text": w, "start": round(t, 3), "end": round(t + d, 3)})
        t += 1.0 / wps + (0.25 if w[-1] in ".?!" else 0) + (0.13 if k % pause_every == 6 else 0)
    return out


def make_plan(overrides=None, plates=0, **s):
    st = dict(_common.DEFAULTS)
    st.update(s)
    w = timed()
    return w, plan_mod.plan(w, w[-1]["end"] + 0.4, st, overrides or {}, plates)


class TranscribeTest(unittest.TestCase):
    def test_shapes_and_merges(self):
        seg = {"segments": [{"words": [{"word": " 31", "start": 1, "end": 1.2}, {"word": ",000", "start": 1.2, "end": 1.5},
                                       {"word": "100", "start": 2, "end": 2.2}, {"word": "%", "start": 2.2, "end": 2.3}]}]}
        out = transcribe.normalise(seg)
        self.assertEqual([w["text"] for w in out], ["31,000", "100%"])
        self.assertEqual(out[0]["end"], 1.5)
        flat = transcribe.normalise([{"text": "hi", "start": 0, "end": 0.2}, {"text": " ", "type": "spacing", "start": 0.2, "end": 0.3}])
        self.assertEqual(len(flat), 1)


class NumberTest(unittest.TestCase):
    def num(self, text):
        w = [{"text": x, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, x in enumerate(text.split())]
        return plan_mod.find_number(w, 0, len(w) - 1)

    def test_spoken_numbers(self):
        self.assertEqual(self.num("grew to thirty-one thousand subscribers")["value"], 31000)
        self.assertEqual(self.num("passed six and a half million views")["value"], 6.5e6)
        self.assertEqual(self.num("it was 100% faceless")["suffix"], "%")
        self.assertEqual(self.num("a hundred and twenty people")["value"], 120)
        self.assertEqual(self.num("over 23 million views")["value"], 23e6)

    def test_not_worth_a_beat(self):
        self.assertIsNone(self.num("two things stood out"))
        self.assertIsNone(self.num("back in 2019 I started"))

    def test_display(self):
        self.assertEqual(plan_mod.number_display(6.5e6)[0], "6.5M")
        self.assertEqual(plan_mod.number_display(31000)[0], "31,000")
        self.assertEqual(plan_mod.number_display(20, "$")[0], "$20")
        self.assertEqual(plan_mod.number_display(100, "", "%")[0], "100%")


class PlanTest(unittest.TestCase):
    def test_lines_break_at_sentences_and_never_inside_a_number(self):
        w = timed("one vegetable episode grew past six and a half million views and kept on going for weeks and weeks "
                  "with nobody watching it at all.")
        for a, b in plan_mod.split_lines(w):
            self.assertLessEqual(b - a + 1, 18)
        ends = [w[b]["text"] for a, b in plan_mod.split_lines(w)]
        self.assertNotIn("six", ends)

    def test_cuts_land_before_the_word(self):
        w, p = make_plan()
        fps, lead = p["fps"], p["lead_frames"]
        for ln in p["lines"][1:]:
            if ln["device"] != "number":
                self.assertAlmostEqual(ln["start"], (round(ln["said_from"] * fps) - lead) / fps, places=3)

    def test_menu_pace_and_honesty(self):
        w, p = make_plan()
        self.assertFalse(p["approved"])
        for ln in p["lines"]:
            self.assertIn(ln["device"], plan_mod.MENU)
            if ln["text"].lower().startswith("honestly"):
                self.assertEqual(ln["device"], "face")
        self.assertLessEqual(p["stats"]["graphics_per_min_intro"], 12.5)
        self.assertGreater(p["stats"]["graphics_per_min_intro"], 5)
        self.assertTrue(any(ln["device"] == "number" for ln in p["lines"]))
        self.assertTrue(any(ln["device"] == "cards" for ln in p["lines"]))

    def test_no_twin_without_pictures_and_overrides_win(self):
        w, p = make_plan({"3": "twin", "5": "face"}, plates=0)
        self.assertFalse(any(ln["device"] == "twin" for ln in p["lines"]))
        self.assertEqual(p["lines"][2]["device"], "stage")
        self.assertEqual(p["lines"][4]["device"], "face")
        w, p = make_plan({"3": "twin"}, plates=2)
        self.assertEqual(p["lines"][2]["device"], "twin")

    def test_sound_is_sparse(self):
        w, p = make_plan()
        devs = [ln for ln in p["lines"] if ln["device"] != "face"]
        sounds = [c for c in p["sound"] if c["type"] != "impact"]
        self.assertLessEqual(len(sounds), max(1, int(len(devs) * 0.25)))
        self.assertEqual(p["sound"][0]["type"], "impact")
        w, p = make_plan(sound="off")
        self.assertEqual(p["sound"], [])

    def test_shots_cover_the_aroll_and_never_split_a_text_line(self):
        w, p = make_plan()
        overlays = [(ln["start"], ln["end"]) for ln in p["lines"] if ln["device"] in ("serif", "list")]
        for sh in p["shots"]:
            self.assertGreater(sh["end"], sh["start"])
            for a, b in overlays:
                self.assertFalse(a + 1e-3 < sh["start"] < b - 1e-3)
        framings = [sh["framing"] for sh in p["shots"]]
        self.assertIn("wide", framings)
        self.assertIn("close", framings)


class BuildTest(unittest.TestCase):
    def test_every_device_builds(self):
        w, p = make_plan({"2": "stage", "3": "twin", "4": "window", "6": "list"}, plates=1)
        s = dict(_common.DEFAULTS)
        cols = build.text_columns(s)
        assets = {}
        for i, d in enumerate(p["lines"]):
            assets["plate_%d" % i] = "assets/p.jpg"
            assets["twin_%d" % i] = "assets/t.png"
            extra = {"dust": [(50, 50, 3, 0.5, 1.0)]}
            html = build.device_html(i, d, extra, s, 1920, 1080, 25, 2, cols, assets)
            if d["device"] != "face":
                self.assertIn('class="dev k-%s"' % d["device"], html)
            self.assertNotIn(EM, html)

    def test_text_stays_off_the_face(self):
        for fx in (0.3, 0.5, 0.7):
            s = dict(_common.DEFAULTS, face_x=fx, punch=1.35)
            x0, x1 = build.text_columns(s)
            half = 0.13 * 1.35
            self.assertTrue(x1 <= fx - half or x0 >= fx + half, (fx, x0, x1))

    def test_grade_never_brightens(self):
        vf = build.grade_filter(_common.DEFAULTS, 1920, 1080, 25)
        self.assertNotIn("brightness=", vf)
        g = float(re.search(r"gamma=([\d.]+)", vf).group(1))
        self.assertLessEqual(g, 1.0)

    def test_sounds(self):
        with tempfile.TemporaryDirectory() as d:
            off = build.make_sounds(Path(d))
            for name in ("impact", "boom", "bell"):
                with wave.open(str(Path(d) / (name + ".wav"))) as wf:
                    self.assertEqual(wf.getframerate(), 48000)
                    self.assertGreater(wf.getnframes(), 40000)
            self.assertAlmostEqual(off["boom"], 0.45)


class CheckTest(unittest.TestCase):
    def test_cut_finding_and_lead(self):
        diffs = [1.0] * 200
        for f in (50, 120):
            diffs[f] = 40.0
        cuts = check.find_cuts(diffs)
        self.assertEqual(cuts, [50, 120])
        onsets = [52 / 25, 122 / 25]
        self.assertEqual(check.cut_leads(cuts, onsets, 25), [2, 2])

    def test_scorecard_says_not_measured(self):
        w, p = make_plan()
        diffs = [1.0] * int(p["duration"] * 25)
        rows, _ = check.scorecard(p, w, diffs, 25, 0.0, -14.1, -1.6, 0.01, p["duration"])
        names = {r["row"]: r for r in rows}
        self.assertEqual(names["loudness (LUFS integrated)"]["status"], "PASS")
        self.assertTrue(any(r["value"] == "not measured" for r in rows))
        text, passed, total = check.print_card(rows)
        self.assertIn("measured rows pass", text)


class RenderTest(unittest.TestCase):
    def test_gate_and_expressions(self):
        self.assertGreater(render.estimate(600, "final"), render.ASK_OVER_MIN)
        self.assertLess(render.estimate(30, "draft"), render.ASK_OVER_MIN)
        e = render.music_gain_expr([[10, 12.5]], 0)
        self.assertIn("10.000", e)
        self.assertEqual(render.music_gain_expr([], 0), "1")
        self.assertIn("lt(t,", render.pad_expr(12))


class ExtrasTest(unittest.TestCase):
    def test_srt_of_the_second_voice(self):
        w, p = make_plan({"2": "serif"})
        with tempfile.TemporaryDirectory() as d:
            n = render.write_srt(p, Path(d) / "a.srt")
            text = (Path(d) / "a.srt").read_text(encoding="utf-8")
        self.assertGreaterEqual(n, 1)
        self.assertIn(" --> ", text)
        self.assertEqual(render.srt_time(3723.5), "01:02:03,500")

    def test_your_own_screenshot_goes_in_the_window(self):
        w, p = make_plan({"4": "window"})
        d = p["lines"][3]
        s = dict(_common.DEFAULTS)
        html = build.device_html(3, d, {}, s, 1920, 1080, 25, 2, build.text_columns(s),
                                 {"plate_3": "assets/p.jpg", "screen_3": "assets/screen_3.png"})
        self.assertIn('class="shot" src="assets/screen_3.png"', html)

    def test_selftest_words_are_ordered(self):
        w = selftest.words(selftest.LINES)
        self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(w, w[1:])))
        self.assertLess(w[-1]["end"], 10.0)


def run_main(mod, *argv):
    old = sys.argv
    sys.argv = [mod.__name__ + ".py"] + [str(x) for x in argv]
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            mod.main()
        return 0, out.getvalue()
    except SystemExit as e:
        return e.code, out.getvalue()
    finally:
        sys.argv = old


class BadInputTest(unittest.TestCase):
    def test_set_past_the_plan_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            w = timed()
            Path(d, "words.json").write_text(_json.dumps({"duration": w[-1]["end"] + 0.4, "words": w}), encoding="utf-8")
            code, out = run_main(plan_mod, d, "--set", "999=face")
            self.assertEqual(code, 1)
            self.assertIn("not in the plan", out)
            self.assertFalse(Path(d, "plan.json").exists())
            code, out = run_main(plan_mod, d, "--set", "2=face")
            self.assertIn(code, (0, None))

    def test_missing_files_say_cannot_find(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = run_main(transcribe, Path(d, "job"), "--video", Path(d, "nope.mp4"))
            self.assertEqual(code, 1)
            self.assertIn("cannot find", out)
            code, out = run_main(make, Path(d, "job2"), "--video", Path(d, "nope.mp4"))
            self.assertEqual(code, 1)
            self.assertIn("cannot find", out)

    def test_check_without_a_plan(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = run_main(check, d)
            self.assertEqual(code, 1)
            self.assertIn("no plan", out)


class PlannerRulesTest(unittest.TestCase):
    def test_short_questions_become_one_list_and_items_match(self):
        text = ("A good prompt answers five questions. Who is it? What are they wearing? Where are they? "
                "Three things matter. One, the lens is wide. Two, the height is low. Three, the distance is short.")
        w = timed(text)
        p = plan_mod.plan(w, w[-1]["end"] + 0.4, dict(_common.DEFAULTS), {}, 0)
        qs = [ln for ln in p["lines"] if ln["text"].endswith("?")]
        self.assertEqual(qs[0]["device"], "list")
        self.assertEqual(len(qs[0]["items"]), 3)
        self.assertTrue(all(ln["device"] == "face" for ln in qs[1:]))
        enum = [ln["device"] for ln in p["lines"] if re.match(r"^(One|Two|Three),", ln["text"])]
        self.assertEqual(len(set(enum)), 1, enum)

    def test_window_caption_starts_at_the_app(self):
        w = timed("For a character, I'm using GPT Image Flair because it follows a description.")
        a, b = plan_mod.window_span(w, 0, len(w) - 1)
        self.assertEqual(w[a]["text"], "GPT")


class RepoTest(unittest.TestCase):
    def test_no_em_dashes_and_pinned_renderer(self):
        for f in list(REPO.rglob("*.md")) + list(REPO.rglob("*.py")):
            if any(part in ("page", "launch") for part in f.parts):
                continue
            self.assertNotIn(EM, f.read_text(encoding="utf-8"), f)
        self.assertRegex(_common.HF, r"^hyperframes@\d+\.\d+\.\d+$")


class KeyWordTest(unittest.TestCase):
    """The one word people need to remember gets the biggest camera push of the video."""
    CTA = ("Claude can now edit your videos like Iman Gadzhi. His style is one of the most copied on YouTube. "
           "It planned every cut and every zoom, then cut the final footage for me. "
           "I put together a free guide that shows you how to use it. Follow and comment Iman and I'll send it over.")

    def test_call_to_action_word_wins_and_gets_the_biggest_push(self):
        st = dict(_common.DEFAULTS)
        w = timed(self.CTA)
        p = plan_mod.plan(w, w[-1]["end"] + 0.4, st, {}, 0)
        k = p["key"]
        self.assertEqual(k["word"], "Iman")
        self.assertEqual(k["why"], "it is the word you ask people to comment")
        self.assertEqual(k["i"], max(i for i, x in enumerate(w) if x["text"].startswith("Iman")))   # the last mention
        hero = [x for x in p["shots"] if x.get("hero")]
        self.assertEqual(len(hero), 1)
        self.assertEqual(hero[0]["z1"], max(x["z1"] for x in p["shots"]))
        self.assertGreater(hero[0]["z1"], max(x["z1"] for x in p["shots"] if not x.get("hero")) * 1.1)
        self.assertAlmostEqual(hero[0]["start"], plan_mod.cut_at(k["t"], st["fps"], st["lead_frames"]), places=3)
        line = next(x for x in p["lines"] if x["n"] == k["line"])
        self.assertEqual(line["device"], "face")

    def test_auto_choice_without_a_call_to_action(self):
        w, p = make_plan()
        k = p["key"]
        self.assertIsNotNone(k)
        self.assertTrue(k["word"].isalpha())
        self.assertIn("score", k["why"])

    def test_your_own_word_and_off(self):
        _, p = make_plan(key="lighting")
        self.assertEqual(p["key"]["word"].lower(), "lighting")
        self.assertEqual(p["key"]["why"], "your choice")
        _, p = make_plan(key="off")
        self.assertIsNone(p["key"])
        self.assertFalse(any(x.get("hero") for x in p["shots"]))

    def test_plan_page_names_the_word(self):
        w, p = make_plan()
        with tempfile.TemporaryDirectory() as d:
            plan_mod.write_page(Path(d), p)
            page = (Path(d) / "PLAN.md").read_text(encoding="utf-8")
        self.assertIn("The one word people need to remember", page)
        self.assertNotIn(EM, page)

    def test_edges_off_keeps_the_frame_as_filmed(self):
        st = dict(_common.DEFAULTS)
        self.assertIn("vignette", build.grade_filter(st, 1920, 1080, 25))
        st["edges"] = "off"
        self.assertNotIn("vignette", build.grade_filter(st, 1920, 1080, 25))


class VerticalTest(unittest.TestCase):
    def test_window_stacks_above_you_in_9x16(self):
        self.assertIn("window", plan_mod.full_set(dict(_common.DEFAULTS)))
        self.assertNotIn("window", plan_mod.full_set(dict(_common.DEFAULTS, size=[1080, 1920])))
        w, p = make_plan({"3": "window"}, size=[1080, 1920], fps=30)
        win = next(x for x in p["lines"] if x["n"] == 3)
        self.assertTrue(any(sh["start"] < win["end"] and sh["end"] > win["start"] for sh in p["shots"]))

    def test_window_builds_in_a_panel_above_you_in_9x16(self):
        st = dict(_common.DEFAULTS, size=[1080, 1920], fps=30)
        self.assertTrue(build.split_on(st))
        self.assertFalse(build.split_on(dict(_common.DEFAULTS)))
        self.assertFalse(build.split_on(dict(st, split="off")))
        w, p = make_plan({"3": "window", "5": "serif"}, size=[1080, 1920], fps=30)
        for n, kind in ((3, "window"), (5, "serif")):
            i, d = next((k, x) for k, x in enumerate(p["lines"]) if x["n"] == n)
            out = build.device_html(i, d, {}, st, 1080, 1920, 30, 2, (0.05, 0.4), {"screen_%d" % i: "assets/s.jpg"})
            self.assertIn("split", out.split(">")[0])
            self.assertIn('class="panel"', out)
            self.assertNotIn('class="plate"', out)


if __name__ == "__main__":
    unittest.main()
