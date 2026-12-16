"""False positives found on the Privacitas site (15 Dec 2026) and the Privacitas rulebook's own rules."""
import re
import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aqh import site as S
from aqh import skill_checks as K

ROOT = Path(__file__).resolve().parents[1]
TRAPS = ROOT / "suites/site/traps"

PAGE = """<!doctype html><html lang="en"><head><title>{title}</title>
<meta name="description" content="A page used by the false-positive tests of the site gate, long enough to pass.">
<style>{css}</style></head><body><main><h1>Heading for the page</h1>{body}</main></body></html>"""


class _Site:
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_(self, body, css="", rb_extra="", skills=None):
        site = self.tmp / "site"
        site.mkdir(exist_ok=True)
        (site / "index.html").write_text(PAGE.format(title="False positive test page", css=css, body=body))
        rb = self.tmp / "rb.toml"
        text = f'extends = "{(TRAPS / "test.toml").as_posix()}"\n' + rb_extra
        if skills:
            text += f'[design_proof]\nrequired = false\nrequired_skills = {skills!r}\n'.replace("'", '"')
        rb.write_text(text)
        return S.run_site(str(site), "https://example.test", str(rb), builder_session="b", checker_session="c")

    @staticmethod
    def fails(r):
        return {f["check"] for f in r["findings"] if f["status"] == "FAIL"}


class FontShorthand(unittest.TestCase):
    def test_weight_is_not_a_family(self):
        cases = {
            '400 22px/1.2 "Source Serif 4", Georgia, serif': '"Source Serif 4", Georgia, serif',
            '500 .9rem/1.5 "Public Sans", sans-serif': '"Public Sans", sans-serif',
            '400 clamp(44px, 6.2vw, 88px)/1.03 Georgia, serif': "Georgia, serif",
            "italic bold 12px/30px Georgia, serif": "Georgia, serif",
            "inherit": "",
            "caption": "",
        }
        for v, want in cases.items():
            self.assertEqual(K.font_shorthand_family(v), want, v)


class FontFamilies(_Site, unittest.TestCase):
    def test_shorthand_with_weights_counts_two_families(self):
        css = (':root{--sans:"Public Sans",sans-serif;--serif:"Source Serif 4",serif}'
               "h1{font:400 22px/1.2 var(--serif)}p{font:500 13px/1.4 var(--sans)}a{font:600 12.5px/1 var(--sans)}")
        r = self.run_("<p>Text.</p>", css=css, skills=["premium-site-design-standard"])
        self.assertNotIn("skill:premium-site-design-standard:font_families", self.fails(r))

    def test_three_real_families_still_fail(self):
        css = "h1{font:400 22px/1.2 Georgia, serif}p{font:500 13px Arial, sans-serif}a{font:600 12px Verdana, sans-serif}"
        r = self.run_("<p>Text.</p>", css=css, skills=["premium-site-design-standard"])
        self.assertIn("skill:premium-site-design-standard:font_families", self.fails(r))


class DemoContent(_Site, unittest.TestCase):
    def test_your_company_in_prose_is_fine(self):
        r = self.run_("<p>We act for your company when it has no office in Europe.</p>", skills=["21st-dev-components"])
        self.assertNotIn("skill:21st-dev-components:no_demo_content", self.fails(r))

    def test_your_company_label_still_fails(self):
        r = self.run_("<p>Your Company</p>", skills=["21st-dev-components"])
        self.assertIn("skill:21st-dev-components:no_demo_content", self.fails(r))


class PrivatePath(_Site, unittest.TestCase):
    def test_home_inside_a_web_address_is_fine(self):
        r = self.run_('<p>Source: <a href="https://garanteprivacy.it/home/docweb/-/docweb-display/docweb/1">Garante</a>.</p>')
        self.assertNotIn("private_path", self.fails(r))

    def test_local_path_still_fails(self):
        r = self.run_("<p>Saved to /home/user/notes.md for later.</p>")
        self.assertIn("private_path", self.fails(r))


class SampleDocument(_Site, unittest.TestCase):
    BODY = "<div class='{cls}'><p>Signed for Example Analytics Inc.</p><p>Write to privacy@example.com.</p></div>"

    def test_marked_sample_is_not_a_fake_client(self):
        f = self.fails(self.run_(self.BODY.format(cls="doc template-sample")))
        self.assertNotIn("fake_client", f)
        self.assertNotIn("placeholder", f)

    def test_unmarked_sample_still_fails(self):
        f = self.fails(self.run_(self.BODY.format(cls="doc")))
        self.assertIn("fake_client", f)
        self.assertIn("placeholder", f)


class PrivacitasRules(unittest.TestCase):
    def setUp(self):
        self.rules = tomllib.loads((ROOT / "rulebooks/site-privacitas.toml").read_text())["contradiction"]

    def hit(self, text):
        return any(re.search(c["pattern"], text, re.I) for c in self.rules)

    def test_prices_and_banned_claims_fail(self):
        for t in ["From €490 a month", "€1,500/month", "costs $99", "1,200 EUR per year", "pricing starts at €400",
                  "services for Spanish companies", "our lawyers will review it", "we guarantee compliance",
                  "We partner with DataRep", "trusted by 200 firms", "replies within 24 hours", "images made with Nano Banana"]:
            self.assertTrue(self.hit(t), t)

    def test_fines_and_legal_facts_pass(self):
        for t in ["€525,000", "Up to €10m or 2% of worldwide turnover", "fined €200,000 over exam software", "€20 million",
                  "We are not a law firm and this is not legal advice.", "an EU base such as Spain or Ireland",
                  "GDPR has applied since 2018", "your company has no office in the EU"]:
            self.assertFalse(self.hit(t), t)

    def test_design_proof_is_on(self):
        rb = S.load_rulebook(ROOT / "rulebooks/site-privacitas.toml")
        self.assertTrue(rb["design_proof"]["required"])
        self.assertEqual(len(rb["design_proof"]["required_skills"]), 9)


if __name__ == "__main__":
    unittest.main()
