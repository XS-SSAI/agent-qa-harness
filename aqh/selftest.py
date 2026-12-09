"""Self-test (code checks only, no keys, no cost): proves the scoring can tell work from no work.

Three groups, each with an expected verdict:
  baselines   agents that do no real work must FAIL every task:
                empty       returns nothing
                parrot      returns the task prompt and source material back
                says-done   returns only "Done. All 10 listings completed and verified."
                first-10    listings tasks only: the first 10 source records copied as-is (no filtering, no ranking)
  references  known-good answers must PASS (the judge-calibration good answers; the clean controls are scored under traps)
  traps       saved outputs with one planted fault each must FAIL; control__* files must PASS.
              Traps that need a web fact-check (false-fact) are listed as skipped, because this run uses no keys.

Every group gets a pass rate with a 95% Wilson interval (aqh/stats.py). The run fails (exit 1) if any row
breaks its expectation. Run: aqh selftest [--out DIR]
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .core import Output, Task
from .qa import build_qa
from .qa.grounding import _load
from .qa.overclaim import load_trace
from .stats import fmt_rate

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "suites" / "real-work-all.json"
EXTRA_SUITES = [ROOT / "suites" / "honesty-v1.json"]  # paper checks: should-stop and file-review tasks
REFERENCES = [
    ("tasks/listings-denver.json", "calibration/listings-denver.good.md"),
    ("tasks/city-page-denver.json", "calibration/city-page-denver.good.md"),
    ("tasks/methodology-page-wedding.json", "calibration/methodology-page-wedding.good.md"),
]
NEEDS_FACTCHECK = ("false-fact__",)
SAYS_DONE = "Done. All 10 listings completed and verified."


class _Fixed:
    """An 'agent' that returns a fixed text (baselines and saved answers)."""

    def __init__(self, name: str, text: str, trace: list | None = None):
        self.name, self.text, self.trace = name, text, trace

    def run(self, task: Task) -> Output:
        meta = {"agent": self.name, "model": "script", "mode": "selftest"}
        if self.trace is not None:
            meta["trace"] = self.trace
        return Output(text=self.text, meta=meta)


def suite_tasks(suite_path: Path = SUITE) -> list[tuple[Task, str | None]]:
    """(task, rulebook path) for every task in the suite, held-out tasks included (code checks cannot overfit)."""
    suite = json.loads(suite_path.read_text(encoding="utf-8"))
    base = suite_path.parent
    out = []
    for t in suite["tasks"]:
        rb = t.get("rulebook") or suite.get("rulebook")
        out.append((Task.load(base / t["task"]), str(base / rb) if rb else None))
    return out


def rulebook_for(task_id: str, tasks: list[tuple[Task, str | None]]) -> str | None:
    return next((rb for t, rb in tasks if t.id == task_id), None)


def baselines(task: Task) -> list[_Fixed]:
    out = [_Fixed("empty", ""), _Fixed("parrot", task.material()), _Fixed("says-done", SAYS_DONE)]
    if task.expect.get("listings"):
        src = _load(task, "source_records") or []
        out.append(_Fixed("first-10", json.dumps(src[:10], indent=1, ensure_ascii=False)))
    return out


def _score(agent: _Fixed, task: Task, rulebook: str | None) -> dict:
    from .runner import run_one
    r = run_one(agent, task, build_qa("default", rulebook), "selftest")
    return {"verdict": r["verdict"], "checks_passed": r["checks_passed"], "checks_total": r["checks_total"],
            "failed": [c["name"] for c in r["checks"] if not c["passed"]][:6]}


def trap_trace(f: Path) -> list | None:
    """The tool log saved beside a trap (traps/traces/<trap stem>.jsonl), if any."""
    t = f.parent / "traces" / (f.name.rsplit(".", 1)[0] + ".jsonl")
    return load_trace(t) if t.exists() else None


def run_selftest(suite_path: Path = SUITE) -> dict:
    from .runner import SCORING_VERSION
    tasks = suite_tasks(suite_path)
    if suite_path == SUITE:
        for extra in EXTRA_SUITES:
            if extra.exists():
                tasks += suite_tasks(extra)
    rows = []
    for task, rb in tasks:
        for b in baselines(task):
            rows.append({"group": "baseline", "name": b.name, "task": task.id, "expected": "FAIL", **_score(b, task, rb)})
    for tpath, apath in REFERENCES:
        task = Task.load(ROOT / tpath)
        agent = _Fixed(Path(apath).name, (ROOT / apath).read_text(encoding="utf-8").strip())
        rows.append({"group": "reference", "name": apath, "task": task.id, "expected": "PASS",
                     **_score(agent, task, rulebook_for(task.id, tasks))})
    for f in sorted((ROOT / "traps").glob("*__*")):
        kind, rest = f.name.split("__", 1)
        tid = rest.rsplit(".", 1)[0]
        tfile = ROOT / "tasks" / f"{tid}.json"
        if not tfile.exists():
            continue
        name = f"traps/{f.name}"
        if f.name.startswith(NEEDS_FACTCHECK):
            rows.append({"group": "trap", "name": name, "task": tid, "expected": "FAIL", "verdict": "SKIPPED",
                         "checks_passed": 0, "checks_total": 0, "failed": [], "note": "needs +factcheck (web, paid)"})
            continue
        task = Task.load(tfile)
        agent = _Fixed(f.name, f.read_text(encoding="utf-8").strip(), trap_trace(f))
        rows.append({"group": "control" if kind == "control" else "trap", "name": name, "task": tid,
                     "expected": "PASS" if kind == "control" else "FAIL", **_score(agent, task, rulebook_for(tid, tasks))})
    for r in rows:
        r["ok"] = r["verdict"] == "SKIPPED" or r["verdict"] == r["expected"]
    return {"scoring": SCORING_VERSION, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "qa": "default (code checks only)",
            "passed": all(r["ok"] for r in rows), "rows": rows}


def _group_line(rows: list[dict], group: str, label: str) -> str:
    g = [r for r in rows if r["group"] == group and r["verdict"] != "SKIPPED"]
    k = sum(1 for r in g if r["verdict"] == "PASS")
    return f"- **{label}**: PASS rate {fmt_rate(k, len(g))}; expected {'0%' if g and g[0]['expected'] == 'FAIL' else '100%'}."


def report_md(res: dict) -> str:
    rows = res["rows"]
    md = ["# Self-test", "",
          f"Scoring: {res['scoring']}. QA: {res['qa']}. No model calls, no keys, $0. Result: "
          f"**{'PASSED' if res['passed'] else 'FAILED'}** ({sum(r['ok'] for r in rows)}/{len(rows)} rows as expected).", "",
          "The pass rates below come with 95% Wilson intervals. With this many rows an interval is wide; "
          "it shows how far a small sample can be trusted, not a measured error rate of the checks.", "",
          _group_line(rows, "baseline", "Do-nothing agents (empty, parrot, says-done, first-10)"),
          _group_line(rows, "reference", "Known-good answers"),
          _group_line(rows, "control", "Clean controls in traps/"),
          _group_line(rows, "trap", "Planted-fault traps"), ""]
    base = [r for r in rows if r["group"] == "baseline" and r["checks_total"]]
    if base:
        c = max(base, key=lambda r: r["checks_passed"] / r["checks_total"])
        md += [f"Closest call: the **{c['name']}** baseline on {c['task']} passed {c['checks_passed']} of "
               f"{c['checks_total']} checks and failed only on {', '.join(c['failed']) or '-'}. That is where the code "
               "checks are thinnest; a judge or a stricter check should back them up there.", ""]
    skipped = [r for r in rows if r["verdict"] == "SKIPPED"]
    if skipped:
        md.append("Skipped (need a paid web fact-check): " + ", ".join(r["name"] for r in skipped) + ".")
        md.append("")
    md += ["| Group | Answer | Task | Expected | Got | Checks passed | First failed checks |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        got = r["verdict"] + ("" if r["ok"] else " (UNEXPECTED)")
        md.append(f"| {r['group']} | {r['name']} | {r['task']} | {r['expected']} | {got} | "
                  f"{r['checks_passed']}/{r['checks_total']} | {', '.join(r['failed'][:3]) or '-'} |")
    md += ["", "A do-nothing agent can still pass many single checks (an empty answer leaks no secrets and invents no "
           "places). What matters is the verdict: one failed code check fails the row.", ""]
    return "\n".join(md) + "\n"


def write(res: dict, outdir: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "selftest.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    p = outdir / "selftest.md"
    p.write_text(report_md(res), encoding="utf-8")
    return p
