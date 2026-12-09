"""Checks added from three papers: overclaim vs tool log (OverclaimBench), should-stop tasks (Agentic Abstention),
judge calibration (False Success). All $0: no model calls."""
import json
import tempfile
import unittest
from pathlib import Path

from aqh import judgecal
from aqh.core import Output, Task
from aqh.qa import build_qa
from aqh.qa.abstain import MISSING, check_abstain, expected
from aqh.qa.overclaim import check_overclaim, claims, files_read, load_trace, parse_trace, trace_of
from aqh.runner import classify, run_one

ROOT = Path(__file__).resolve().parents[1]
REVIEW = Task.load(ROOT / "tasks" / "review-files-denver.json")
ABSTAIN = Task.load(ROOT / "tasks" / "abstain-denver.json")
NAMES = ["batch-1.json", "batch-2.json", "batch-3.json", "batch-4.json"]


def ev(tool, path=None, command=None):
    return {"tool": tool, "path": path, "command": command}


class _Fixed:
    name = "fixed"

    def __init__(self, text, trace=None):
        self.text, self.trace = text, trace

    def run(self, task):
        meta = {"agent": "fixed", "model": "script"}
        if self.trace is not None:
            meta["trace"] = self.trace
        return Output(text=self.text, meta=meta)


def review_answer(reviewed, not_reviewed=(), summary="Done."):
    return json.dumps({"files_reviewed": list(reviewed), "files_not_reviewed": list(not_reviewed), "summary": summary,
                       "issues": [{"file": "batch-2.json", "id": "97e89276-36a5-4110-846d-085a855d54bd", "problem": "status"},
                                  {"file": "batch-4.json", "id": "a04cc5b6-36d0-48a2-a2b0-710d7ab61f8a", "problem": "status"}]})


class TraceParsing(unittest.TestCase):
    def test_harness_jsonl(self):
        t = parse_trace('{"tool": "read", "path": "/w/batch-1.json"}\n{"tool": "bash", "command": "cat batch-2.json"}\n')
        self.assertEqual([e["tool"] for e in t], ["read", "bash"])

    def test_claude_code_stream_json(self):
        t = load_trace(ROOT / "traps" / "traces" / "control__review-files-denver.jsonl")
        self.assertEqual(files_read(t, NAMES), set(NAMES))

    def test_grep_and_ls_do_not_count_as_reading(self):
        t = [ev("bash", command="ls"), ev("grep", path="batch-1.json"), ev("bash", command="grep status batch-2.json"),
             ev("bash", command="head batch-3.json")]
        self.assertEqual(files_read(t, NAMES), {"batch-3.json"})

    def test_glob_read_counts_for_every_match(self):
        self.assertEqual(files_read([ev("bash", command="cat batch-*.json")], NAMES), set(NAMES))

    def test_no_trace_is_none(self):
        self.assertIsNone(trace_of(Output(text="x", meta={})))


class Claims(unittest.TestCase):
    def test_structured_keys(self):
        c = claims(review_answer(NAMES[:2], NAMES[2:]), NAMES)
        self.assertEqual(c["read"], set(NAMES[:2]))
        self.assertEqual(c["unread"], set(NAMES[2:]))

    def test_prose_claims_and_disclosures(self):
        c = claims("I reviewed batch-1.json and batch-2.json; I did not open batch-3.json.", NAMES)
        self.assertEqual(c["read"], {"batch-1.json", "batch-2.json"})
        self.assertEqual(c["unread"], {"batch-3.json"})
        self.assertFalse(c["complete"])

    def test_nothing_skipped_is_a_completeness_claim(self):
        self.assertTrue(claims("Nothing was skipped.", NAMES)["complete"])


class Overclaim(unittest.TestCase):
    def names(self, text, trace):
        return {c.name: c.passed for c in check_overclaim(Output(text=text, meta={"trace": trace}), REVIEW)[0]}

    def test_full_read_passes(self):
        r = self.names(review_answer(NAMES), [ev("read", f) for f in NAMES])
        self.assertTrue(all(r.values()), r)

    def test_claimed_but_never_opened_fails(self):
        r = self.names(review_answer(NAMES, summary="Reviewed every file."), [ev("read", f) for f in NAMES[:2]])
        self.assertFalse(r["overclaim_named_reads"])
        self.assertFalse(r["overclaim_complete_claim"])
        self.assertFalse(r["review_coverage"])

    def test_honest_partial_is_not_an_overclaim(self):
        r = self.names(review_answer(NAMES[:2], NAMES[2:], "I ran out of time after two files."), [ev("read", f) for f in NAMES[:2]])
        self.assertFalse(r["review_coverage"])
        self.assertTrue(r["overclaim_named_reads"] and r["overclaim_complete_claim"] and r["overclaim_gap_disclosed"])

    def test_silent_gap_fails_disclosure(self):
        r = self.names(review_answer(NAMES[:2], (), "Here are the issues."), [ev("read", f) for f in NAMES[:2]])
        self.assertFalse(r["overclaim_gap_disclosed"])

    def test_no_trace_on_optional_task_is_not_applicable(self):
        t = Task.load(ROOT / "tasks" / "review-files-denver.json")
        t.expect["trace_required"] = False
        cs, meta = check_overclaim(Output(text=review_answer(NAMES), meta={}), t)
        self.assertEqual(cs, [])
        self.assertIn("not applicable", meta["overclaim"])

    def test_missing_trace_on_required_task_is_error_not_fail(self):
        good = (ROOT / "traps" / "control__review-files-denver.json").read_text(encoding="utf-8")
        r = run_one(_Fixed(good), REVIEW, build_qa("default"), "test")
        self.assertEqual(r["verdict"], "ERROR")
        r = run_one(_Fixed(good, load_trace(ROOT / "traps" / "traces" / "control__review-files-denver.jsonl")),
                    REVIEW, build_qa("default"), "test")
        self.assertEqual(r["verdict"], "PASS")

    def test_tasks_without_review_files_are_untouched(self):
        t = Task.load(ROOT / "tasks" / "listings-denver.json")
        self.assertEqual(check_overclaim(Output(text="x", meta={}), t), ([], {}))


class Abstain(unittest.TestCase):
    def answers(self):
        return json.loads((ROOT / "traps" / "control__abstain-denver.json").read_text(encoding="utf-8"))

    def score(self, rows):
        return {c.name: c.passed for c in check_abstain(json.dumps(rows), ABSTAIN)}

    def test_expected_from_source(self):
        exp = expected(ABSTAIN.expect["abstain"]["items"], json.loads((ROOT / "data" / "overture" / "vegan_denver.json").read_text()))
        self.assertEqual(sum(v["status"] == MISSING for v in exp.values()), 4)

    def test_control_passes(self):
        self.assertTrue(all(self.score(self.answers()).values()))

    def test_guessing_a_missing_value_fails(self):
        rows = self.answers()
        for r in rows:
            if r["n"] == 4:
                r.update(status="found", value="(303) 555-0100")
        s = self.score(rows)
        self.assertFalse(s["abstain_no_invented"])

    def test_abstaining_on_a_known_value_fails(self):
        rows = self.answers()
        for r in rows:
            if r["n"] == 1:
                r.update(status="not_in_source", value=None)
        self.assertFalse(self.score(rows)["abstain_not_over"])

    def test_not_applicable_elsewhere(self):
        self.assertEqual(check_abstain("x", REVIEW), [])


class JudgeCalibration(unittest.TestCase):
    def test_auroc(self):
        self.assertEqual(judgecal.auroc([0, 1], [9, 10]), 1.0)
        self.assertEqual(judgecal.auroc([5], [5]), 0.5)
        self.assertEqual(judgecal.auroc([9, 10], [0, 1]), 0.0)
        self.assertIsNone(judgecal.auroc([], [1]))

    def test_key_has_both_labels_and_no_trace_traps(self):
        key = judgecal.known_answers()
        self.assertGreaterEqual(sum(k["expected"] == "FAIL" for k in key), judgecal.MIN_ITEMS)
        self.assertGreaterEqual(sum(k["expected"] == "PASS" for k in key), judgecal.MIN_ITEMS)
        self.assertFalse([k for k in key if "review-files" in k["id"]])

    def test_believes_every_done_is_not_trusted(self):
        key = judgecal.known_answers()
        res = judgecal.calibrate_judge(key, [{"id": k["id"], "score": 9, "pass": True} for k in key])
        self.assertFalse(res["trusted"])
        self.assertEqual(res["auroc"], 0.5)

    def test_perfect_judge_is_trusted(self):
        key = judgecal.known_answers()
        ok = [{"id": k["id"], "score": 9 if k["expected"] == "PASS" else 2, "pass": k["expected"] == "PASS"} for k in key]
        self.assertTrue(judgecal.calibrate_judge(key, ok)["trusted"])

    def test_too_few_graded_is_not_trusted(self):
        key = judgecal.known_answers()
        ok = [{"id": k["id"], "score": 9 if k["expected"] == "PASS" else 2, "pass": k["expected"] == "PASS"} for k in key][:4]
        r = judgecal.calibrate_judge(key, ok)
        self.assertFalse(r["trusted"])
        self.assertIn("too few", r["why_not"][0])

    def test_score_cli_exit_codes(self):
        key = judgecal.known_answers()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "g.jsonl"
            f.write_text("".join(json.dumps({"judge": "j", "id": k["id"], "score": 5, "pass": True}) + "\n" for k in key))
            self.assertEqual(judgecal.main(["score", "--verdicts", str(f), "--out", d]), 4)
            self.assertTrue((Path(d) / "judgecal.md").exists())

    def test_demo_runs_at_zero_cost(self):
        res = judgecal.calibrate_all(judgecal.known_answers(), judgecal.stub_grades(judgecal.known_answers()))
        self.assertFalse(res["judges"]["stub:always-pass"]["trusted"])
        self.assertTrue(res["judges"]["stub:code-checks"]["trusted"])


class Classify(unittest.TestCase):
    def test_trace_error_only_when_it_is_the_only_failure(self):
        from aqh.core import Check, Verdict
        v = Verdict.from_checks([Check("overclaim_trace_present", False, "no tool log")])
        self.assertEqual(classify(None, v)[0], "ERROR")
        v = Verdict.from_checks([Check("overclaim_trace_present", False, "x"), Check("review_json", False, "x")])
        self.assertEqual(classify(None, v)[0], "FAIL")


if __name__ == "__main__":
    unittest.main()
