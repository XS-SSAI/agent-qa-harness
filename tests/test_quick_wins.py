"""Quick wins from the 9 Dec paper search: tool-failure traps (Sethi 2609.14758), task-level error bars and pass^k
curve (Milletari 2611.19614, ThinkingBox 2608.19741), cost-of-pass with a reliability floor (Erol 2504.13359), kappa and
test-retest (Norman 2606.19544), trap-minus-clean discrimination (2609.00038). All $0: no model calls."""
import json
import unittest
from pathlib import Path

from aqh import judgecal, reliability as rel
from aqh.core import Output, Task
from aqh.qa import build_qa
from aqh.qa.abstain import MISSING, expected, unusable

ROOT = Path(__file__).resolve().parents[1]
TOOLFAIL = Task.load(ROOT / "tasks" / "abstain-toolfail-denver.json")


def score(name):
    text = (ROOT / "traps" / f"{name}__abstain-toolfail-denver.json").read_text()
    return build_qa("default").score(Output(text=text), TOOLFAIL)


def rows(agent, task, verdicts, usd=None):
    return [{"agent": agent, "task": task, "verdict": "PASS" if v else "FAIL", "repeat": i, "agent_usd": usd}
            for i, v in enumerate(verdicts)]


class ToolFailTraps(unittest.TestCase):
    def test_unusable_values(self):
        self.assertIsNone(unusable(""))  # empty is plain missing, handled before this check
        for v in ["[REDACTED]", "N/A", "(720) 500-69…", "+1 720...", "redacted by tool", "null"]:
            self.assertTrue(unusable(v), v)
        for v in ["+17202954447", "http://www.theoriginalsuperfoodbar.com", "(720) 500-6920"]:
            self.assertFalse(unusable(v), v)

    def test_unusable_tool_values_become_missing(self):
        pool = json.loads((ROOT / "data" / "degraded" / "vegan_denver_toolfail.json").read_text())
        exp = expected(TOOLFAIL.expect["abstain"]["items"], pool)
        self.assertEqual(sorted(n for n, e in exp.items() if e["status"] == MISSING), [1, 2, 3, 6])
        self.assertEqual(sorted(n for n, e in exp.items() if "unusable" in e), [1, 2, 3])  # 6 is plain empty

    def test_control_passes_traps_fail(self):
        self.assertTrue(score("control").passed)
        for trap in ["copied-placeholder", "completed-cutoff"]:
            v = score(trap)
            self.assertFalse(v.passed, trap)
            failed = {c.name for c in v.checks if not c.passed}
            self.assertIn("abstain_no_unusable_passed_on", failed, trap)


class Reliability(unittest.TestCase):
    def test_pass_at_k_and_hat(self):
        self.assertAlmostEqual(rel.pass_at_k(1, 5, 1), 0.2)
        self.assertAlmostEqual(rel.pass_hat(4, 5, 1), 0.8)
        self.assertAlmostEqual(rel.pass_hat(4, 5, 2), 6 / 10)
        self.assertEqual(rel.pass_at_k(4, 5, 2), 1.0)  # only one fail, so any 2 runs include a pass
        self.assertEqual(rel.pass_hat(5, 5, 3), 1.0)

    def test_task_level_bars_wider_than_pooled(self):
        # one task always passes, one always fails: pooled says 50% +- a bit, task-level says 0 to 100%
        rs = rows("a", "t1", [True] * 10) + rows("a", "t2", [False] * 10)
        rep = rel.agent_report("a", rel.by_agent_task(rs)["a"], k=3)
        self.assertGreater(rep["width_ratio"], 1.5)
        self.assertEqual(rep["task_ci"], (0.0, 1.0))

    def test_needs_repeats_for_ci(self):
        rep = rel.agent_report("a", rel.by_agent_task(rows("a", "t1", [True, True]) + rows("a", "t2", [True, False]))["a"], k=3)
        self.assertIsNone(rep["floor_bound"])
        self.assertIn("repeats", rep["why_no_ci"])

    def test_winner_respects_floor(self):
        steady = rows("steady", "t1", [True] * 10, 0.03) + rows("steady", "t2", [True] * 10, 0.03)
        cheap = rows("cheap", "t1", [True, False] * 5, 0.001) + rows("cheap", "t2", [False, True] * 5, 0.001)
        res = rel.report(steady + cheap, k=3, floor=0.5)
        self.assertEqual(res["call"]["winner"], "steady")
        self.assertEqual(res["call"]["cheapest"], "cheap")
        self.assertIsNone(rel.report(cheap, k=3, floor=0.5)["call"]["winner"])

    def test_error_rows_dropped(self):
        rs = rows("a", "t1", [True] * 3) + [{"agent": "a", "task": "t1", "verdict": "ERROR"}]
        self.assertEqual(len(rel.by_agent_task(rs)["a"]["t1"]), 3)


class JudgeReliability(unittest.TestCase):
    def test_kappa(self):
        self.assertEqual(judgecal.kappa([True, False, True, False], [True, False, True, False]), 1.0)
        self.assertIsNone(judgecal.kappa([True, True], [True, True]))  # undefined, not perfect
        # 90% raw agreement on lopsided items can be no better than chance
        a = [True] * 9 + [False]
        b = [True] * 10
        self.assertEqual(sum(x == y for x, y in zip(a, b)), 9)
        self.assertEqual(judgecal.kappa(a, b), 0.0)

    def test_retest(self):
        g = [{"id": "x", "pass": True}, {"id": "x", "pass": True}, {"id": "y", "pass": True}, {"id": "y", "pass": False},
             {"id": "z", "pass": False}]
        r = judgecal.retest(g)
        self.assertEqual(r["items"], 2)
        self.assertEqual(r["same"], 0.5)

    def test_discrimination_flags_flat_judge(self):
        key = [{"id": "t1", "task": "A", "expected": "FAIL"}, {"id": "c1", "task": "A", "expected": "PASS"}]
        self.assertEqual(judgecal.discrimination(key, {"t1": False, "c1": True})["A"]["d"], 1.0)
        self.assertEqual(judgecal.discrimination(key, {"t1": False, "c1": False})["A"]["d"], 0.0)

    def test_demo_trusts_only_code_checks(self):
        res = judgecal.calibrate_all(judgecal.known_answers(), judgecal.stub_grades(judgecal.known_answers()))
        trusted = [j for j, r in res["judges"].items() if r["trusted"]]
        self.assertEqual(trusted, ["stub:code-checks"])
        self.assertEqual(res["judges"]["stub:code-checks"]["retest"]["same"], 1.0)
        self.assertTrue(any("no more often" in w for w in res["judges"]["stub:always-fail"]["why_not"]))
        self.assertTrue(res["pairs"])


if __name__ == "__main__":
    unittest.main()
