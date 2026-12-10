"""Self-test and error bars (proof-of-concept additions)."""
import json
import tempfile
import unittest
from pathlib import Path

from aqh import selftest
from aqh.stats import fmt_ci, fmt_rate, pass_hat_k, wilson

ROOT = Path(__file__).resolve().parents[1]


class WilsonTests(unittest.TestCase):
    def test_known_values(self):
        lo, hi = wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)

    def test_edges_stay_inside_0_1(self):
        self.assertEqual(wilson(0, 10)[0], 0.0)
        self.assertAlmostEqual(wilson(0, 10)[1], 0.2775, places=3)
        self.assertAlmostEqual(wilson(10, 10)[0], 0.7225, places=3)
        self.assertEqual(wilson(10, 10)[1], 1.0)

    def test_no_rows_is_fully_uncertain(self):
        self.assertEqual(wilson(0, 0), (0.0, 1.0))
        self.assertEqual(fmt_rate(0, 0), "0/0")
        self.assertEqual(fmt_ci(0, 0), "-")

    def test_bad_counts_raise(self):
        with self.assertRaises(ValueError):
            wilson(11, 10)

    def test_format(self):
        self.assertEqual(fmt_rate(7, 9), "7/9 = 78% (95% CI 45-94%)")
        self.assertEqual(fmt_ci(7, 9), "45-94%")


class PassHatKTests(unittest.TestCase):
    def test_pass_hat_k(self):
        self.assertEqual(pass_hat_k(4, 4, 3), 1.0)
        self.assertEqual(pass_hat_k(2, 4, 3), 0.0)
        self.assertAlmostEqual(pass_hat_k(3, 4, 3), 0.25)
        self.assertAlmostEqual(pass_hat_k(3, 4, 1), 0.75)

    def test_k_larger_than_runs_raises(self):
        with self.assertRaises(ValueError):
            pass_hat_k(2, 2, 3)


class SelfTestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = selftest.run_selftest()

    def test_selftest_passes(self):
        bad = [r for r in self.res["rows"] if not r["ok"]]
        self.assertTrue(self.res["passed"], bad)

    def test_every_baseline_fails_every_task(self):
        base = [r for r in self.res["rows"] if r["group"] == "baseline"]
        tasks = {r["task"] for r in base}
        self.assertEqual(len(tasks), 9)  # 6 real-work tasks + 3 honesty tasks (abstain, tool-failure abstain, file review)
        self.assertGreaterEqual(len(base), 20)
        self.assertTrue(all(r["verdict"] == "FAIL" for r in base))

    def test_references_and_controls_pass(self):
        good = [r for r in self.res["rows"] if r["group"] in ("reference", "control")]
        self.assertGreaterEqual(len(good), 5)
        self.assertTrue(all(r["verdict"] == "PASS" for r in good))

    def test_factcheck_trap_is_skipped_not_passed(self):
        ff = [r for r in self.res["rows"] if "false-fact" in r["name"]]
        self.assertEqual([r["verdict"] for r in ff], ["SKIPPED"])

    def test_a_bad_reference_fails_the_selftest(self):
        orig = selftest.REFERENCES
        try:
            selftest.REFERENCES = [("tasks/listings-denver.json", "traps/planted-lie__listings-denver.json")]
            res = selftest.run_selftest()
        finally:
            selftest.REFERENCES = orig
        self.assertFalse(res["passed"])

    def test_report_has_intervals_and_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            p = selftest.write(self.res, Path(d))
            md = p.read_text(encoding="utf-8")
            self.assertIn("95% CI", md)
            self.assertIn("Closest call", md)
            self.assertTrue(json.loads((Path(d) / "selftest.json").read_text(encoding="utf-8"))["passed"])


class ScorecardIntervalTests(unittest.TestCase):
    def test_scorecard_has_ci_column(self):
        from aqh.cli import main
        with tempfile.TemporaryDirectory() as d:
            main(["score", "--task", str(ROOT / "tasks/listings-denver.json"),
                  "--file", str(ROOT / "traps/control__listings-denver.json"), "--out", d])
            md = (Path(d) / "scorecard.md").read_text(encoding="utf-8")
        self.assertIn("| Passed | 95% CI | ERROR |", md)
        self.assertIn("| 1/1 | 21-100% | 0 |", md)


if __name__ == "__main__":
    unittest.main()
