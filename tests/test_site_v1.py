"""Site gate v1: code checks on built pages, ERROR kept apart from FAIL, receipts, rubric judge voting."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aqh import site as S

ROOT = Path(__file__).resolve().parents[1]
BAD, CLEAN, RB = ROOT / "suites/site/traps/bad", ROOT / "suites/site/traps/clean", ROOT / "suites/site/traps/test.toml"
BASE = "https://example.test"


def run(d, **kw):
    kw.setdefault("builder_session", "builder")
    kw.setdefault("checker_session", "checker")
    return S.run_site(str(d), BASE, str(RB), **kw)


def checks(r, page=None, status="FAIL"):
    return {f["check"] for f in r["findings"] if f["status"] == status and (page is None or f["page"] == page)}


class CodeChecks(unittest.TestCase):
    def test_bad_page_catches_every_planted_fault(self):
        r = run(BAD)
        self.assertEqual(r["verdict"], "FAIL")
        want = {"placeholder", "fake_client", "initials_badge", "unsourced_stat", "contradicts_offer", "broken_link",
                "meta_title", "meta_description", "html_lang", "one_h1", "canonical", "open_graph", "schema", "img_alt"}
        self.assertEqual(want - checks(r, "/"), set())

    def test_contradiction_found_in_schema_too(self):
        r = run(BAD)
        self.assertTrue(any(f["check"] == "contradicts_offer" and f["where"] == "schema" for f in r["findings"] if f["page"] == "/pricing/"))
        self.assertIn("broken_link", checks(r, "/pricing/"))  # /#nope anchor

    def test_clean_control_passes(self):
        r = run(CLEAN)
        self.assertEqual(r["verdict"], "PASS", [f for f in r["findings"] if f["status"] != "NOTE"])

    def test_template_class_and_scripts_are_not_placeholders(self):
        r = run(CLEAN)
        self.assertNotIn("placeholder", checks(r))

    def test_sourced_stat_passes_unsourced_fails(self):
        self.assertNotIn("unsourced_stat", checks(run(CLEAN)))
        self.assertIn("unsourced_stat", checks(run(BAD), "/"))

    def test_lines_point_at_the_html(self):
        r = run(BAD)
        f = next(f for f in r["findings"] if f["check"] == "initials_badge")
        self.assertEqual(f["line"], 11)
        self.assertEqual(f["snippet"], "EP")


class ErrorIsNotFail(unittest.TestCase):
    def test_builder_checking_own_pages_is_error(self):
        r = run(CLEAN, builder_session="same", checker_session="same")
        self.assertEqual(r["verdict"], "ERROR")
        self.assertEqual(set(v["verdict"] for v in r["pages"].values()), {"ERROR"})

    def test_missing_session_ids_is_error(self):
        self.assertEqual(run(CLEAN, builder_session="", checker_session="")["verdict"], "ERROR")

    def test_real_fail_still_shows_under_error(self):
        r = run(BAD, builder_session="x", checker_session="x")
        self.assertEqual(r["pages"]["/"]["verdict"], "FAIL")

    def test_judge_without_key_is_error_not_fail(self):
        env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.dict(os.environ, {"AQH_JUDGE_BACKOFF": "0"}):
            r = run(CLEAN, rubric=str(ROOT / "rulebooks/site-rubric.json"), judges=1)
        self.assertEqual(r["verdict"], "ERROR")
        self.assertIn("judge_ran", checks(r, status="ERROR"))
        self.assertEqual(checks(r), set())

    def test_external_network_error_is_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("no route")):
            fs = S.check_external({"https://x.test/": [("/", 3, "x")]})
        self.assertEqual([f.status for f in fs], ["ERROR"])


class Receipt(unittest.TestCase):
    def test_verify_catches_a_changed_page(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            site = tmp / "dist"
            shutil.copytree(CLEAN, site)
            r = run(site)
            rec = tmp / "receipt.json"
            rec.write_text(json.dumps({"verdict": r["verdict"], "pages": r["pages"]}))
            self.assertTrue(S.verify(str(site), str(rec))[0])
            p = site / "pricing/index.html"
            p.write_text(p.read_text().replace("$99", "$199"))
            ok, probs = S.verify(str(site), str(rec))
            self.assertFalse(ok)
            self.assertTrue(any("changed after" in x for x in probs))
            (site / "new").mkdir()
            (site / "new/index.html").write_text("<html></html>")
            self.assertTrue(any("not checked" in x for x in S.verify(str(site), str(rec))[1]))
        finally:
            shutil.rmtree(tmp)


class RubricVoting(unittest.TestCase):
    RUBRIC = {"items": [{"id": "PB-01", "rule": "answer first", "applies_to": "all"},
                        {"id": "PB-02", "rule": "named author", "applies_to": "guide"}]}

    def _fake(self, answers):
        calls = iter(answers)

        def chat(preset, system, user, **kw):
            self.assertNotIn("PB-02", user)  # guide-only item not sent for a money page
            return json.dumps(next(calls)), {"usd": 0.001}
        return chat

    def test_majority_fail_fails_page(self):
        pg = S.Page.load(CLEAN / "pricing/index.html", CLEAN)
        ans = [{"items": [{"id": "PB-01", "pass": False, "why": "no answer up top"}]},
               {"items": [{"id": "PB-01", "pass": False, "why": "buried"}]},
               {"items": [{"id": "PB-01", "pass": True, "why": "ok"}]}]
        with mock.patch("aqh.adapters.llm_api.chat", self._fake(ans)), mock.patch.object(S, "judge_presets", return_value=["a", "b", "c"]):
            fs, log = S.run_judges([pg], self.RUBRIC, S.load_rulebook(RB), 3)
        self.assertEqual([(f.check, f.status) for f in fs], [("rubric:PB-01", "FAIL")])

    def test_minority_fail_passes(self):
        pg = S.Page.load(CLEAN / "pricing/index.html", CLEAN)
        ans = [{"items": [{"id": "PB-01", "pass": False, "why": "x"}]}, {"items": [{"id": "PB-01", "pass": True}]},
               {"items": [{"id": "PB-01", "pass": True}]}]
        with mock.patch("aqh.adapters.llm_api.chat", self._fake(ans)), mock.patch.object(S, "judge_presets", return_value=["a", "b", "c"]):
            fs, _ = S.run_judges([pg], self.RUBRIC, S.load_rulebook(RB), 3)
        self.assertEqual(fs, [])

    def test_gate_without_required_judges_is_error_not_pass(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            rb = tmp / "rb.toml"
            rb.write_text(RB.read_text().replace("judges_required = 0", "judges_required = 3").replace("../../../", str(ROOT) + "/"))
            r = S.run_site(str(CLEAN), BASE, str(rb), builder_session="builder", checker_session="checker")
            self.assertEqual(r["verdict"], "ERROR")
            self.assertIn("judges_required", {f["check"] for f in r["findings"] if f["status"] == "ERROR"})
        finally:
            shutil.rmtree(tmp)

    def test_items_apply_only_where_they_fit(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            short = "<html><body><h1>Short guide</h1><p>" + "word " * 200 + "</p></body></html>"
            longer = ("<html><body><h1>Long guide</h1><p>" + "word " * 1600 + "</p>"
                      "<img src='/a.webp' alt='Map pack with three listings'><img src='/dec.svg' alt=''></body></html>")
            for path, html in (("guides/short/index.html", short), ("guides/long/index.html", longer)):
                (tmp / path).parent.mkdir(parents=True)
                (tmp / path).write_text(html)
            rb = S.load_rulebook(ROOT / "rulebooks/site-default.toml")
            items = {it["id"]: it for it in json.load(open(ROOT / "rulebooks/site-rubric.json"))["items"]}
            sh, lg = S.Page.load(tmp / "guides/short/index.html", tmp), S.Page.load(tmp / "guides/long/index.html", tmp)
            fits = lambda iid, pg: S.item_fits(items[iid], pg, S.page_kind(pg.path, rb))
            self.assertFalse(fits("PB-15", sh))   # no content images: alt-text item not asked
            self.assertTrue(fits("PB-15", lg))
            self.assertFalse(fits("PB-23", sh))   # under 1,500 words: chart item not asked
            self.assertTrue(fits("PB-23", lg))
            self.assertFalse(fits("GAP-12", lg))  # not a location page
            self.assertEqual(S.page_kind("/plumbers-in-madrid/", rb), "location")
            self.assertEqual(len(S.content_images(lg)), 1)  # empty alt = decorative
            self.assertIn("Map pack with three listings", S.page_for_judge(lg))
        finally:
            shutil.rmtree(tmp)

    def test_rubric_adjust_owner_decisions(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "guides/cost").mkdir(parents=True)
            (tmp / "guides/cost/index.html").write_text("<html><body><h1>Cost</h1><p>" + "word " * 300 + "</p></body></html>")
            (tmp / "guides/other").mkdir(parents=True)
            (tmp / "guides/other/index.html").write_text("<html><body><h1>Other</h1><p>" + "word " * 300 + "</p></body></html>")
            cost, other = S.Page.load(tmp / "guides/cost/index.html", tmp), S.Page.load(tmp / "guides/other/index.html", tmp)
            item = {"id": "X-1", "rule": "States a price range."}
            rb = {"rubric_adjust": [
                {"id": "X-1", "not_applicable": True, "paths": ["^/guides/cost/"], "why": "owner: no public prices (16 Dec 2026)"},
                {"id": "X-2", "rule": "Has pros and cons.", "why": "owner: no pricing table (16 Dec 2026)"},
                {"id": "X-3", "not_applicable": True},
            ]}
            self.assertIsNone(S.adjusted_item(item, cost, rb))
            self.assertEqual(S.adjusted_item(item, other, rb), item)
            self.assertEqual(S.adjusted_item({"id": "X-2", "rule": "Pricing table and pros and cons."}, other, rb)["rule"], "Has pros and cons.")
            ok, bad = S.rubric_adjustments(rb)
            self.assertEqual([a["id"] for a in ok], ["X-1", "X-2"])
            self.assertEqual(len(bad), 1)  # no why: reported, never applied
            self.assertEqual(S.adjusted_item({"id": "X-3", "rule": "r"}, other, rb)["id"], "X-3")
        finally:
            shutil.rmtree(tmp)

    def test_revenueagent_proof_waiver(self):
        # César, 17 Dec 2026: proof rules waived until real clients exist; other rules stay judged.
        rb = S.load_rulebook(Path(__file__).resolve().parents[1] / "rulebooks" / "site-revenueagent.toml")
        ok, bad = S.rubric_adjustments(rb)
        self.assertEqual(bad, [])
        waived = {a["id"] for a in ok if a.get("not_applicable")}
        self.assertEqual(waived, {"CITED-T2", "GAP-01"})
        self.assertTrue(all("17 Dec 2026" in a["why"] for a in ok))

    def test_openrouter_presets_one_per_family(self):
        got = S.judge_presets("claude", 3, ["or:anthropic/claude-haiku-4.5", "mimo", "or:xiaomi/mimo-v2.6-pro",
                                            "or:deepseek/deepseek-v4-flash", "or:google/gemini-2.5-flash-lite"])
        self.assertEqual(got, ["mimo", "or:deepseek/deepseek-v4-flash", "or:google/gemini-2.5-flash-lite"])

    def test_judges_are_cross_family_to_builder(self):
        from aqh.adapters.llm_api import PRESETS
        from aqh.families import family
        for p in S.judge_presets("claude", 3):
            self.assertNotEqual(family(PRESETS[p]["model"]), "anthropic")


if __name__ == "__main__":
    unittest.main()
