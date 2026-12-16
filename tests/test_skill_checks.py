"""Skill checks: a required design skill counts as used only when the built site follows that skill's own rules."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aqh import site as S
from aqh import skill_checks as K

ROOT = Path(__file__).resolve().parents[1]
TRAPS = ROOT / "suites/site/traps"
SKILLS = ["premium-site-design-standard", "anti-slop-frontend-design", "frontend-design", "21st-dev-components",
          "ui-ux-pro-max", "impeccable", "design-taste-frontend", "landing-page-conversion-simplification",
          "ux-readability-and-page-length"]


class _Base:
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.rb = self.tmp / "rb.toml"
        self.write_rb(SKILLS)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write_rb(self, skills, extra=""):
        self.rb.write_text(f'extends = "{(TRAPS / "test.toml").as_posix()}"\n'
                           '[design_proof]\nrequired = true\nfile = "design-proof.json"\nrequire_skill_events = true\n'
                           f"required_skills = {json.dumps(skills)}\n" + extra)

    def run_(self, name, site=None, src=None):
        return S.run_site(str(site or TRAPS / name / "site"), "https://example.test", str(self.rb), builder_session="b",
                          checker_session="c", src=str(src or TRAPS / name / "src"))

    def fails(self, r, prefix="skill:"):
        return {f["check"] for f in r["findings"] if f["status"] == "FAIL" and f["check"].startswith(prefix)}


class CleanTrap(_Base, unittest.TestCase):
    def test_clean_site_passes_and_every_skill_is_used(self):
        r = self.run_("skills-clean")
        self.assertEqual(r["verdict"], "PASS", [f for f in r["findings"] if f["status"] != "NOTE"])
        self.assertEqual(set(r["skills"]), set(SKILLS))
        self.assertTrue(all(v["used"] for v in r["skills"].values()), r["skills"])
        self.assertIn("| impeccable | yes | none of 5 |", S.report_md(r))

    def test_every_skill_has_three_to_five_checks_with_a_section(self):
        for sk in SKILLS:
            mine = [c for c in K.CHECKS if c[0] == sk]
            self.assertTrue(3 <= len(mine) <= 5, (sk, len(mine)))
            self.assertTrue(all(c[2] for c in mine))

    def test_called_but_not_followed_is_not_used(self):
        r = self.run_("skills-bad")
        self.assertTrue(all(v["event"] for v in r["skills"].values()))
        self.assertFalse(any(v["used"] for v in r["skills"].values()))

    def test_not_called_is_not_used(self):
        src = self.tmp / "src"
        shutil.copytree(TRAPS / "skills-clean/src", src)
        doc = json.loads((src / "design-proof.json").read_text())
        doc["skills_evidence"][0]["skill_calls"] = [c for c in doc["skills_evidence"][0]["skill_calls"] if c["skill"] != "impeccable"]
        (src / "design-proof.json").write_text(json.dumps(doc))
        r = self.run_("skills-clean", src=src)
        self.assertFalse(r["skills"]["impeccable"]["used"])
        self.assertTrue(r["skills"]["frontend-design"]["used"])


class BadTrap(_Base, unittest.TestCase):
    def test_bad_site_catches_every_planted_fault(self):
        r = self.run_("skills-bad")
        self.assertEqual(r["verdict"], "FAIL")
        want = {
            "21st-dev-components": {"no_demo_content", "reduced_motion"},
            "ux-readability-and-page-length": {"paragraph_length", "sentence_length", "h1_and_h2s", "home_sections", "integrity_markers"},
            "premium-site-design-standard": {"font_families", "font_display_swap", "hover_in_media", "h2_claim_not_label", "image_dimensions"},
            "anti-slop-frontend-design": {"gradient_text", "stock_indigo", "transition_all", "side_stripe", "vague_copy"},
            "frontend-design": {"arrow_on_cta", "middot_meta", "fake_numbering"},
            "impeccable": {"letter_spacing", "z_index", "reveal_gates_content", "side_stripe", "gradient_text"},
            "ui-ux-pro-max": {"zoom_allowed", "heading_order", "form_labels", "emoji_icons", "lazy_images"},
            "design-taste-frontend": {"no_em_dash", "no_pure_black", "banned_default_serif", "filler_words"},
            "landing-page-conversion-simplification": {"cta_above_first_h2", "no_placeholder_labels", "button_names_outcome", "no_fake_urgency"},
        }
        got = self.fails(r)
        missing = {f"skill:{sk}:{c}" for sk, cs in want.items() for c in cs} - got
        self.assertEqual(missing, set())

    def test_slide_numbers_fail(self):
        r = self.run_("skills-bad")
        snips = {f["snippet"] for f in r["findings"] if f["check"] == "skill:frontend-design:fake_numbering"}
        self.assertIn("Slide 1/7", snips)
        self.assertIn("01", snips)

    def test_fails_cite_the_skill_section(self):
        r = self.run_("skills-bad")
        f = next(f for f in r["findings"] if f["check"] == "skill:ux-readability-and-page-length:paragraph_length")
        self.assertIn("(ux-readability-and-page-length §1 R1)", f["why"])

    def test_waive_turns_one_check_off(self):
        self.write_rb(SKILLS, '[skill_checks]\nwaive = ["skill:impeccable:z_index"]\n')
        r = self.run_("skills-bad")
        self.assertNotIn("skill:impeccable:z_index", self.fails(r))
        self.assertIn("skill:impeccable:letter_spacing", self.fails(r))


class OnlyRequiredSkills(_Base, unittest.TestCase):
    def test_only_listed_skills_are_checked(self):
        self.write_rb(["impeccable"])
        r = self.run_("skills-bad")
        self.assertEqual({c.split(":")[1] for c in self.fails(r)}, {"impeccable"})
        self.assertEqual(list(r["skills"]), ["impeccable"])

    def test_off_without_required_skills(self):
        r = S.run_site(str(TRAPS / "clean"), "https://example.test", str(TRAPS / "test.toml"), builder_session="b", checker_session="c")
        self.assertFalse(any(f["check"].startswith("skill") for f in r["findings"]))
        self.assertEqual(r["skills"], {})

    def test_unknown_skill_is_error(self):
        self.write_rb(SKILLS + ["made-up-skill"])
        r = self.run_("skills-clean")
        self.assertTrue(any(f["check"] == "skill_checks" and f["status"] == "ERROR" for f in r["findings"]))
        self.assertNotEqual(r["verdict"], "PASS")

    def test_judge_items_follow_required_skills(self):
        rb = S.load_rulebook(str(self.rb))
        self.assertEqual({it["skill"] for it in K.judge_items(rb)},
                         {"premium-site-design-standard", "ux-readability-and-page-length", "landing-page-conversion-simplification"})
        self.write_rb(["impeccable"])
        self.assertEqual(K.judge_items(S.load_rulebook(str(self.rb))), [])

    def test_revenueagent_rulebook_requires_all_nine(self):
        rb = S.load_rulebook(str(ROOT / "rulebooks/site-revenueagent.toml"))
        self.assertEqual(set(K.skills_for(rb)), set(SKILLS))


class ElementTokens(_Base, unittest.TestCase):
    """His ask, 15 Dec: borrowed 21st.dev and Mobbin elements use the site's own fonts and colors."""

    def tok(self, r):
        return [f for f in r["findings"] if f["check"] == "design_proof_tokens" and f["status"] == "FAIL"]

    def test_clean_element_on_tokens_passes(self):
        self.assertEqual(self.tok(self.run_("skills-clean")), [])

    def test_pasted_element_fails_with_file_and_values(self):
        fs = self.tok(self.run_("skills-bad"))
        src = next(f for f in fs if "Steps.astro" in f["why"])
        for v in ("#6366f1", "bg-indigo-500", "text-slate-50", "inter"):
            self.assertIn(v, src["why"])
        self.assertEqual(src["snippet"], "steps")
        self.assertTrue(any("built /" in f["why"] for f in fs))

    def test_site_token_value_and_mobbin_vendor(self):
        src = self.tmp / "src"
        shutil.copytree(TRAPS / "skills-clean/src", src)
        (src / "src/components/Card.astro").write_text('<div data-ref="mobbin:klarna-card" style="color:#1f6f5c;background:#ff00aa;font-family:\'Comic Sans MS\'"></div>')
        doc = json.loads((src / "design-proof.json").read_text())
        doc["items"].append({"id": "card", "vendor": "mobbin", "files": [{"path": "src/components/Card.astro"}],
                             "pages": ["/"], "markers": ['data-ref="mobbin:klarna-card"']})
        (src / "design-proof.json").write_text(json.dumps(doc))
        site = self.tmp / "site"
        shutil.copytree(TRAPS / "skills-clean/site", site)
        r = self.run_("skills-clean", site=site, src=src)
        fs = self.tok(r)
        self.assertEqual(len(fs), 1, fs)
        self.assertIn("#ff00aa", fs[0]["why"])
        self.assertIn("comic sans ms", fs[0]["why"])
        self.assertNotIn("#1f6f5c", fs[0]["why"])   # the site's own --accent value

    def _site_with_css(self, extra_css):
        site = self.tmp / "site"
        shutil.copytree(TRAPS / "skills-clean/site", site)
        css = site / "_astro/site.css"
        css.write_text(css.read_text() + extra_css)
        return site

    def test_mask_only_variable_is_not_pure_black(self):
        """privacitas.com, 16 Dec: --mask:#000 used only in mask-image isn't pure black and isn't a palette color."""
        site = self._site_with_css(":root{--mask:#000}.hero img{mask-image:linear-gradient(var(--mask),transparent);"
                                   "-webkit-mask-image:linear-gradient(var(--mask) 60%,transparent)}")
        r = self.run_("skills-clean", site=site)
        self.assertNotIn("skill:design-taste-frontend:no_pure_black", self.fails(r))

    def test_variable_used_outside_masks_is_still_pure_black(self):
        site = self._site_with_css(":root{--mask:#000}.hero img{mask-image:linear-gradient(var(--mask),transparent)}"
                                   ".note{color:var(--mask)}")
        r = self.run_("skills-clean", site=site)
        self.assertIn("skill:design-taste-frontend:no_pure_black", self.fails(r))

    def test_mask_only_variable_is_not_a_palette_color(self):
        """--mask:#000 doesn't make #000 a theme color: a borrowed element that paints #000 is still off-token."""
        site = self._site_with_css(":root{--mask:#000}.hero img{mask-image:linear-gradient(var(--mask),transparent)}")
        src = self.tmp / "src"
        shutil.copytree(TRAPS / "skills-clean/src", src)
        (src / "src/components/Card.astro").write_text('<div class="card" data-ref="21st:1"></div><style>.card{color:#000}</style>')
        doc = json.loads((src / "design-proof.json").read_text())
        doc["items"].append({"id": "card", "vendor": "21st", "files": [{"path": "src/components/Card.astro"}],
                             "pages": ["/"], "markers": ['data-ref="21st:1"']})
        (src / "design-proof.json").write_text(json.dumps(doc))
        fs = self.tok(self.run_("skills-clean", site=site, src=src))
        self.assertTrue(fs and "#000" in fs[0]["why"], fs)

    def _element(self, css):
        src = self.tmp / "src"
        shutil.copytree(TRAPS / "skills-clean/src", src)
        (src / "src/components/Shade.astro").write_text(f'<div class="shade" data-ref="21st:2"></div><style>{css}</style>')
        doc = json.loads((src / "design-proof.json").read_text())
        doc["items"].append({"id": "shade", "vendor": "21st", "files": [{"path": "src/components/Shade.astro"}],
                             "pages": ["/"], "markers": ['data-ref="21st:2"']})
        (src / "design-proof.json").write_text(json.dumps(doc))
        return self.tok(self.run_("skills-clean", src=src))

    def test_palette_color_at_any_alpha_is_on_palette(self):
        """privacitas.com, 16 Dec: rgba(15,26,46,.08) is --navy-2 (#0F1A2E) with transparency, so it's a palette color."""
        # --ink is #14161a = 20,22,26 and --paper is #fbfaf7 = 251,250,247 in the skills-clean trap
        fs = self._element(".shade{background:linear-gradient(rgba(20,22,26,.55),rgba(20, 22, 26, 0));"
                           "box-shadow:0 1px 2px rgb(20 22 26 / 8%);border-color:#14161a80;color:rgba(251,250,247,.9)}")
        self.assertEqual(fs, [])

    def test_other_rgba_still_fails(self):
        fs = self._element(".shade{box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 16px rgba(20,22,26,.1);color:rgba(10,16,30,.5)}")
        self.assertEqual(len(fs), 1, fs)
        self.assertIn("rgba(0,0,0,.04)", fs[0]["why"])
        self.assertIn("rgba(10,16,30,.5)", fs[0]["why"])
        self.assertNotIn("rgba(20,22,26,.1)", fs[0]["why"])

    def test_mask_colors_are_not_theme_colors(self):
        """privacitas.com, 16 Dec: a canvas fade mask (black to transparent stops) and CSS mask-image aren't off-token."""
        src = self.tmp / "src"
        shutil.copytree(TRAPS / "skills-clean/src", src)
        (src / "src/components/Waves.astro").write_text(
            '<canvas class="waves" data-ref="21st:39083"></canvas><style>.waves{-webkit-mask-image:linear-gradient(90deg,#000 80%,transparent);'
            'mask-image:linear-gradient(#000,rgba(0,0,0,0))}</style><script>const g = ctx.createLinearGradient(0, 0, w, 0);'
            "g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(Math.min(.49, fadeW / w), '#000'); g.addColorStop(1, 'rgba(0, 0, 0, 0)');"
            "const h = ctx.createLinearGradient(0, 0, w, 0); h.addColorStop(0, '#ff00aa');</script>")
        doc = json.loads((src / "design-proof.json").read_text())
        doc["items"].append({"id": "waves", "vendor": "21st", "files": [{"path": "src/components/Waves.astro"}],
                             "pages": ["/"], "markers": ['data-ref="21st:39083"']})
        (src / "design-proof.json").write_text(json.dumps(doc))
        site = self.tmp / "site"
        shutil.copytree(TRAPS / "skills-clean/site", site)
        fs = self.tok(self.run_("skills-clean", site=site, src=src))
        self.assertEqual(len(fs), 1, fs)
        self.assertIn("#ff00aa", fs[0]["why"])          # a real color stop still fails
        for v in ("#000", "rgba(0,0,0,0)", "rgba(0, 0, 0, 0)"):
            self.assertNotIn(v, fs[0]["why"])

    def test_runs_without_skills_listed(self):
        self.write_rb([])
        self.assertTrue(self.tok(self.run_("skills-bad")))


class Css(unittest.TestCase):
    def test_parser_keeps_media_context(self):
        rules = K.parse_css("@media (hover:hover){.a:hover{color:red}} .b:hover{color:blue} @font-face{font-family:X;font-display:swap}")
        hov = [r for r in rules if ":hover" in r.sel]
        self.assertEqual([K._hover_ok(r) for r in hov], [True, False])
        self.assertTrue(any(r.sel == "@font-face" and dict(r.decls)["font-display"] == "swap" for r in rules))

    def test_ai_palette_and_viewport(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "index.html").write_text('<html><head><style>:root{--a:#F4F1EA;--b:#D97757}</style></head><body><h1>Hi</h1></body></html>')
            pg = S.Page.load(tmp / "index.html", tmp)
            fs = K.run_skill_checks({"/": pg}, tmp, None, {"design_proof": {"required_skills": ["frontend-design", "21st-dev-components"]}}, S.Finding)
            got = {f.check for f in fs}
            self.assertIn("skill:frontend-design:ai_palette", got)
            self.assertIn("skill:21st-dev-components:works_at_390", got)
        finally:
            shutil.rmtree(tmp)

    def _pages(self, files):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        pages = {}
        for rel, html in files.items():
            f = tmp / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(html)
            pg = S.Page.load(f, tmp)
            pages[pg.path] = pg
        return pages, tmp

    def test_same_inline_css_on_many_pages_is_one_finding(self):
        css = "<style>.x{transition:all .2s}</style>"
        pages, tmp = self._pages({f"p{i}/index.html": f"<html><head>{css}</head><body><p>Hi</p></body></html>" for i in range(5)})
        fs = [f for f in K.run_skill_checks(pages, tmp, None, {"design_proof": {"required_skills": ["anti-slop-frontend-design"]}}, S.Finding)
              if f.check.endswith("transition_all")]
        self.assertEqual(len(fs), 1)
        self.assertIn("/p0/", fs[0].snippet)

    def test_legal_page_label_h2_is_fine(self):
        pages, tmp = self._pages({"terms/index.html": "<html><body><h2>Contact</h2></body></html>",
                                  "index.html": "<html><body><h2>Contact</h2></body></html>"})
        rb = {"design_proof": {"required_skills": ["premium-site-design-standard"]}, "page_kinds": {"legal": ["^/terms/"]}}
        fs = K.run_skill_checks(pages, tmp, None, rb, S.Finding, S.page_kind)
        self.assertEqual({f.page for f in fs if f.check.endswith("h2_claim_not_label")}, {"/"})

    def test_middots_in_separate_cards_dont_add_up(self):
        pages, tmp = self._pages({"index.html": '<html><body><a href="/a"><div>Guide</div><p>PDF · 2 pages</p><p>PDF · 3 pages</p></a>'
                                                '<p>Free guide · PDF · 2 pages</p></body></html>'})
        fs = [f for f in K.run_skill_checks(pages, tmp, None, {"design_proof": {"required_skills": ["frontend-design"]}}, S.Finding)
              if f.check.endswith("middot_meta")]
        self.assertEqual([f.snippet for f in fs], ["Free guide · PDF · 2 pages"])

    def test_premium_wins_tight_tracking(self):
        pages, tmp = self._pages({"index.html": "<html><head><style>.stat{letter-spacing:-0.045em}.x{letter-spacing:-0.06em}</style></head><body><p>Hi</p></body></html>"})
        def hits(skills):
            return sorted(f.snippet.split(":")[0] for f in K.run_skill_checks(pages, tmp, None, {"design_proof": {"required_skills": skills}}, S.Finding)
                          if f.check.endswith("letter_spacing"))
        self.assertEqual(hits(["impeccable"]), [".stat", ".x"])
        self.assertEqual(hits(["impeccable", "premium-site-design-standard"]), [".x"])


if __name__ == "__main__":
    unittest.main()
