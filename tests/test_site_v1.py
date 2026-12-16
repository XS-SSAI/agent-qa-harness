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

    def test_openrouter_presets_one_per_family(self):
        got = S.judge_presets("claude", 3, ["or:anthropic/claude-haiku-4.5", "mimo", "or:xiaomi/mimo-v2.6-pro",
                                            "or:deepseek/deepseek-v4-flash", "or:google/gemini-2.5-flash-lite"])
        self.assertEqual(got, ["mimo", "or:deepseek/deepseek-v4-flash", "or:google/gemini-2.5-flash-lite"])

    def test_judges_are_cross_family_to_builder(self):
        from aqh.adapters.llm_api import PRESETS
        from aqh.families import family
        for p in S.judge_presets("claude", 3):
            self.assertNotEqual(family(PRESETS[p]["model"]), "anthropic")


class SiteWideTechSEO(unittest.TestCase):
    """Sitemap, robots.txt and page speed: once per build, findings on "(site)", a FAIL fails the run."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.site = self.tmp / "dist"
        shutil.copytree(CLEAN, self.site)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def gate(self, extra=""):
        rb = self.tmp / "rb.toml"
        rb.write_text(f'extends = "{RB.as_posix()}"\n{extra}')
        return S.run_site(str(self.site), BASE, str(rb), builder_session="b", checker_session="c")

    def site_fails(self, r, check):
        return [f["why"] for f in r["findings"] if f["check"] == check and f["status"] == "FAIL" and f["page"] == "(site)"]

    def write(self, name, text):
        (self.site / name).write_text(text)

    # ---- sitemap
    def test_clean_build_passes_all_three(self):
        r = self.gate()
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(set(r["site_files"]), {"robots.txt", "sitemap-index.xml", "sitemap-0.xml"})

    def test_missing_sitemap_and_robots_fail_the_run(self):
        (self.site / "sitemap-index.xml").unlink()
        (self.site / "sitemap-0.xml").unlink()
        (self.site / "robots.txt").unlink()
        r = self.gate()
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(self.site_fails(r, "sitemap"))
        self.assertIn("no robots.txt in the build", self.site_fails(r, "robots"))

    def test_sitemap_faults(self):
        self.write("sitemap-0.xml", """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://example.test/</loc></url>
          <url><loc>https://example.test/pricing</loc></url>
          <url><loc>/guides/</loc></url>
          <url><loc>https://other.test/guides/</loc></url>
          <url><loc>https://example.test/gone/</loc></url>
        </urlset>""")
        (self.site / "hidden").mkdir()
        (self.site / "hidden/index.html").write_text('<html lang="en"><head><title>Hidden page for staff only</title>'
                                                      '<meta name="robots" content="noindex"></head><body><h1>x</h1></body></html>')
        self.write("sitemap.xml", "")  # ignored: the index is found first
        txt = " | ".join(self.site_fails(self.gate(), "sitemap"))
        self.assertIn("/pricing is not the page's canonical URL", txt)
        self.assertIn("'/guides/' is not an absolute URL", txt)
        self.assertIn("https://other.test/guides/ is not on https://example.test", txt)
        self.assertIn("/gone/ is not in the build", txt)
        self.assertIn("indexable page /guides/ is not in the sitemap", txt)
        self.assertNotIn("/hidden/", txt)  # noindex pages are not owed a sitemap entry

    def test_noindex_url_in_sitemap_fails(self):
        (self.site / "hidden").mkdir()
        (self.site / "hidden/index.html").write_text('<html lang="en"><head><meta name="robots" content="noindex"></head><body></body></html>')
        sm = (self.site / "sitemap-0.xml").read_text().replace("</urlset>", "<url><loc>https://example.test/hidden/</loc></url></urlset>")
        self.write("sitemap-0.xml", sm)
        self.assertTrue(any("is noindex but listed" in w for w in self.site_fails(self.gate(), "sitemap")))

    def test_broken_xml_and_missing_child_sitemap(self):
        self.write("sitemap-0.xml", "<urlset><url><loc>https://example.test/</loc></url>")
        self.assertTrue(any("does not parse as XML" in w for w in self.site_fails(self.gate(), "sitemap")))
        (self.site / "sitemap-0.xml").unlink()
        self.assertTrue(any("sitemap-0.xml is not in the build" in w for w in self.site_fails(self.gate(), "sitemap")))

    # ---- robots.txt
    def robots(self, body, extra=""):
        self.write("robots.txt", body + "\nSitemap: https://example.test/sitemap-index.xml\n")
        return " | ".join(self.site_fails(self.gate(extra), "robots"))

    def test_robots_blocking_the_whole_site_fails(self):
        self.assertIn("blocks the whole site for every crawler", self.robots("User-agent: *\nDisallow: /"))

    def test_ai_crawlers_must_not_be_blocked(self):
        txt = self.robots("User-agent: *\nAllow: /\n\nUser-agent: GPTBot\nUser-agent: Google-Extended\nDisallow: /\n\n"
                          "User-agent: ClaudeBot\nDisallow: /pricing/\n\nUser-agent: PerplexityBot\nDisallow:")
        self.assertIn("whole site for GPTBot (an AI crawler the CITED method needs)", txt)
        self.assertIn("whole site for Google-Extended", txt)
        self.assertIn("for ClaudeBot, including money page(s) /pricing/", txt)
        self.assertNotIn("PerplexityBot", txt)  # empty Disallow allows everything

    def test_robots_matching_rules(self):
        from aqh.site_tech import parse_robots, robots_allows
        g, sm, _ = parse_robots("User-agent: *\nDisallow: /private/\nAllow: /private/ok$\nDisallow: /*.pdf$\n\n"
                                "User-agent: Googlebot\nDisallow: /tmp/\nSitemap: https://x.test/s.xml")
        self.assertFalse(robots_allows(g, "Bingbot", "/private/a"))
        self.assertTrue(robots_allows(g, "Bingbot", "/private/ok"))      # longer Allow wins
        self.assertFalse(robots_allows(g, "Bingbot", "/files/a.pdf"))
        self.assertTrue(robots_allows(g, "Googlebot", "/private/a"))     # its own group replaces *
        self.assertFalse(robots_allows(g, "Googlebot", "/tmp/x"))
        self.assertEqual(sm, ["https://x.test/s.xml"])

    def test_page_blocked_for_search_and_missing_sitemap_line(self):
        self.write("robots.txt", "User-agent: *\nDisallow: /guides/\n")
        txt = " | ".join(self.site_fails(self.gate(), "robots"))
        self.assertIn("blocks 1 indexable page(s) for every crawler", txt)
        self.assertIn("no Sitemap: line", txt)

    def test_ai_crawler_list_is_set_per_site(self):
        body = "User-agent: *\nAllow: /\nUser-agent: CCBot\nDisallow: /"
        self.assertEqual(self.robots(body), "")
        self.assertIn("CCBot", self.robots(body, '[robots]\nai_crawlers = ["CCBot"]\n'))

    # ---- page speed: offline weight
    def test_heavy_js_and_render_blocking_script_fail(self):
        (self.site / "app.js").write_text("x" * 400 * 1024)
        home = self.site / "index.html"
        home.write_text(home.read_text().replace("</head>", '<script src="/app.js"></script></head>', 1))
        txt = " | ".join(self.site_fails(self.gate(), "page_speed"))
        self.assertIn("/: JavaScript is 400 KB (limit 350 KB)", txt)
        self.assertIn("1 render-blocking script(s)", txt)
        self.assertEqual(self.site_fails(self.gate('[speed]\nmax_js_kb = 500\nmax_render_blocking_scripts = 1\n'), "page_speed"), [])

    def test_money_pages_come_from_the_rulebook(self):
        from aqh.site_tech import speed_pages
        r = self.gate('money_pages = ["/pricing/", "/book/"]\n')
        self.assertIn("money page /book/ (rulebook money_pages) is not in the build", " | ".join(self.site_fails(r, "page_speed")))
        rb = S.load_rulebook(RB)
        pages = {p.path: p for p in (S.Page.load(f, self.site) for f in self.site.rglob("*.html"))}
        self.assertEqual(speed_pages(pages, rb), ["/", "/pricing/"])  # auto: home + money-kind pages, guides left out

    def test_site_table_keeps_defaults_it_does_not_change(self):
        rb = S.load_rulebook(ROOT / "rulebooks/site-revenueagent.toml")
        self.assertEqual(rb["speed"]["min_performance"], 85)
        self.assertEqual(rb["speed"]["max_lcp_ms"], 4000)
        self.assertIn("GPTBot", rb["robots"]["ai_crawlers"])

    # ---- page speed: Lighthouse
    def lhr(self, perf, lcp=1800, cls=0.02, tbt=90):
        return {"categories": {"performance": {"score": perf}},
                "audits": {"largest-contentful-paint": {"numericValue": lcp}, "cumulative-layout-shift": {"numericValue": cls},
                           "total-blocking-time": {"numericValue": tbt}}}

    def test_no_chrome_is_error_not_fail(self):
        from aqh import site_tech as T
        with mock.patch.object(T, "find_chrome", return_value=None), mock.patch.object(T, "find_lighthouse", return_value=["lighthouse"]):
            r = self.gate("[speed]\nlighthouse = true\n")
        self.assertEqual(r["verdict"], "ERROR")
        self.assertTrue(any(f["check"] == "page_speed_ran" and "Chrome not found" in f["why"] for f in r["findings"]))

    def test_lighthouse_poor_scores_fail_and_good_scores_pass(self):
        from aqh import site_tech as T
        seen = []

        def fake(url, cmd, chrome, form):
            seen.append(url)
            urllib.request.urlopen(url, timeout=5).read()  # the build really is served on localhost
            return self.lhr(0.62, lcp=5200, cls=0.31) if url.endswith("/pricing/") else self.lhr(0.97)
        import urllib.request
        with mock.patch.object(T, "find_chrome", return_value="/bin/chrome"), mock.patch.object(T, "find_lighthouse", return_value=["lighthouse"]), \
                mock.patch.object(T, "run_lighthouse", side_effect=fake):
            r = self.gate("[speed]\nlighthouse = true\n")
        self.assertEqual([u.split("/", 3)[-1] for u in seen], ["", "pricing/"])
        txt = " | ".join(self.site_fails(r, "page_speed"))
        self.assertIn("/pricing/ (mobile): performance 62 (min 80); LCP 5.2 s (max 4.0 s); CLS 0.31 (max 0.25)", txt)
        self.assertNotIn("/ (mobile)", txt.replace("/pricing/ (mobile)", ""))
        self.assertEqual(r["speed_log"]["pages"]["/"]["performance"], 97)
        self.assertIn("## Page speed (Lighthouse, mobile)", S.report_md(r))

    def test_lighthouse_runtime_error_is_error(self):
        from aqh import site_tech as T
        with mock.patch.object(T, "find_chrome", return_value="/bin/chrome"), mock.patch.object(T, "find_lighthouse", return_value=["lighthouse"]), \
                mock.patch.object(T, "run_lighthouse", return_value={"runtimeError": {"message": "NO_FCP"}, "categories": {}}):
            r = self.gate("[speed]\nlighthouse = true\n")
        self.assertEqual(r["verdict"], "ERROR")
        self.assertTrue(any("NO_FCP" in f["why"] for f in r["findings"] if f["check"] == "page_speed_ran"))

    def test_lighthouse_command_runs_as_a_real_process(self):
        """A stand-in `lighthouse` CLI: fetches the served page and writes a report where --output-path says."""
        fake = self.tmp / "fake_lighthouse.py"
        fake.write_text("import json, sys, urllib.request\n"
                        "url = sys.argv[1]; out = [a.split('=', 1)[1] for a in sys.argv if a.startswith('--output-path=')][0]\n"
                        "assert '--only-categories=performance' in sys.argv and '--output=json' in sys.argv\n"
                        "urllib.request.urlopen(url, timeout=5).read()\n"
                        "json.dump({'categories': {'performance': {'score': 0.5}}, 'audits': {}}, open(out, 'w'))\n")
        with mock.patch.dict(os.environ, {"AQH_LIGHTHOUSE": f"{sys.executable} {fake}", "CHROME_PATH": sys.executable}):
            r = self.gate('money_pages = ["/pricing/"]\n[speed]\nlighthouse = true\n')
        self.assertEqual(r["speed_log"]["pages"], {"/": {"performance": 50, "lcp_ms": None, "cls": None, "tbt_ms": None},
                                                   "/pricing/": {"performance": 50, "lcp_ms": None, "cls": None, "tbt_ms": None}})
        self.assertEqual(len(self.site_fails(r, "page_speed")), 2)

    def test_verify_catches_a_changed_robots_txt(self):
        r = self.gate()
        rec = self.tmp / "receipt.json"
        rec.write_text(json.dumps({"verdict": r["verdict"], "pages": r["pages"], "site_files": r["site_files"]}))
        self.assertTrue(S.verify(str(self.site), str(rec))[0])
        self.write("robots.txt", "User-agent: *\nDisallow: /\n")
        ok, probs = S.verify(str(self.site), str(rec))
        self.assertFalse(ok)
        self.assertIn("robots.txt: changed after the gate ran", probs)


if __name__ == "__main__":
    unittest.main()
