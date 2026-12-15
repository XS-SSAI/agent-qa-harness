"""design-proof check: borrowed components listed in design-proof.json must be in the code."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aqh import site as S

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "suites/site/traps/clean"


class DesignProof(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        (self.src / "src/pages").mkdir(parents=True)
        (self.src / "src/pages/index.astro").write_text('<ol class="steps" data-ref="21st:26891"></ol>\n')
        self.rb = self.tmp / "rb.toml"
        self.rb.write_text(f'extends = "{(ROOT / "suites/site/traps/test.toml").as_posix()}"\n'
                           '[design_proof]\nrequired = true\nfile = "design-proof.json"\n')

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def proof(self, items):
        (self.src / "design-proof.json").write_text(json.dumps({"items": items}))

    def run_(self, src=True):
        return S.run_site(str(CLEAN), "https://example.test", str(self.rb), builder_session="b", checker_session="c",
                          src=str(self.src) if src else None)

    def fails(self, r):
        return [f for f in r["findings"] if f["check"] == "design_proof" and f["status"] == "FAIL"]

    def test_good_proof_passes(self):
        self.proof([{"id": "steps", "files": [{"path": "src/pages/index.astro"}], "pages": ["/"], "markers": ['data-ref="21st:26891"']}])
        r = self.run_()
        self.assertEqual(self.fails(r), [])
        self.assertEqual(r["verdict"], "PASS", [f for f in r["findings"] if f["status"] != "NOTE"])

    def test_missing_file_fails_whole_site(self):
        r = self.run_()
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any(f["page"] == "(site)" for f in self.fails(r)))
        self.assertIn("Site-wide fails", S.report_md(r))

    def test_missing_path_fails_listed_page(self):
        self.proof([{"id": "x", "files": [{"path": "src/nope.astro"}], "pages": ["/"], "markers": ["data-ref"]}])
        r = self.run_()
        self.assertEqual(r["pages"]["/"]["verdict"], "FAIL")
        self.assertTrue(any("does not exist" in f["why"] for f in self.fails(r)))

    def test_missing_marker_fails(self):
        self.proof([{"id": "y", "files": [{"path": "src/pages/index.astro"}], "pages": ["/"], "markers": ['data-ref="mobbin:klarna"']}])
        r = self.run_()
        self.assertTrue(any("marker" in f["why"] for f in self.fails(r)))
        self.assertEqual(r["verdict"], "FAIL")

    def test_marker_in_built_html_counts(self):
        html = (CLEAN / "index.html").read_text()
        word = "<html"
        self.assertIn(word, html)
        self.proof([{"id": "z", "files": [{"path": "src/pages/index.astro"}], "pages": ["/"], "markers": [word]}])
        self.assertEqual(self.fails(self.run_()), [])

    def test_no_src_is_error_not_pass(self):
        r = self.run_(src=False)
        self.assertTrue(any(f["check"] == "design_proof" and f["status"] == "ERROR" for f in r["findings"]))
        self.assertNotEqual(r["verdict"], "PASS")

    def test_off_by_default(self):
        r = S.run_site(str(CLEAN), "https://example.test", str(ROOT / "suites/site/traps/test.toml"), builder_session="b", checker_session="c")
        self.assertFalse(any(f["check"] == "design_proof" for f in r["findings"]))


if __name__ == "__main__":
    unittest.main()
