"""Quick-mode cost run for Amazon Ergo 1.0 (OpenRouter id amazon/ergo-1.0), with a spend check first.
Run from the repo root: py results/2026-12-04_cost-quick-ergo/run-ergo.py results/2026-12-04_cost-quick-ergo
Uses the repo's own `ergo` preset. Same 4 open tasks x 3 repeats and the same code checks as the first quick run
(results/2026-12-04_cost-quick-openrouter). Keys come from env (OPENROUTER_API_KEY); never printed."""
import json, os, sys
from pathlib import Path

os.environ.setdefault("AQH_CAP_USD", "15")
sys.path.insert(0, os.getcwd())
from aqh import spend
from aqh.adapters import get_agent
from aqh.adapters.llm_api import PRESETS
from aqh.costbench import select_tasks, QUICK_TASKS, QUICK_REPEATS
from aqh.qa import build_qa
from aqh.runner import run_one, save

HARD_STOP = 15.0          # one cap for all of tonight's runs, as approved
UNLOGGED_EARLIER = 0.035  # upper bound of the first run's calls that never reached the ledger (see its SUMMARY.md)
NAME = "ergo"

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
tasks = select_tasks(None, None, QUICK_TASKS, False)
repeats = QUICK_REPEATS
pi, po = PRESETS[NAME]["price"]
in_tok = sum(len(t.material()) for t, _ in tasks) / 3.5 + 200 * len(tasks)  # generous chars->tokens
worst = (in_tok * pi + 16000 * len(tasks) * po) * repeats / 1e6         # every run hits the 16k output cap
spent = spend.total()
print(f"before {NAME}: ledger ${spent:.4f} + unlogged earlier <= ${UNLOGGED_EARLIER} + worst case ${worst:.4f}", flush=True)
check = {"model": NAME, "or_model": PRESETS[NAME]["model"], "ledger_before": round(spent, 6),
         "unlogged_earlier_upper_bound": UNLOGGED_EARLIER, "worst_case": round(worst, 6)}
if spent + UNLOGGED_EARLIER + worst > HARD_STOP:
    check["skipped"] = True
    (out / "spend-checks.json").write_text(json.dumps({"hard_stop_usd": HARD_STOP, "checks": [check]}, indent=1) + "\n", encoding="utf-8")
    sys.exit(f"STOP: {NAME} could take tonight's total past ${HARD_STOP}")

done = set()
if (out / "results.jsonl").exists():   # resume without re-running finished rows
    for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); done.add((r["agent"], r["task"], r.get("repeat")))
agent = get_agent(NAME)
errors = 0
for task, rb in tasks:
    qa = build_qa("default", rb)
    for i in range(1, repeats + 1):
        if (NAME, task.id, i) in done:
            continue
        r = run_one(agent, task, qa, "cost-run"); r["repeat"] = i
        save([r], out)
        # The runner grades most agent errors FAIL (known issue), so look in the reasons too.
        err = r.get("error") or next((x for x in r.get("reasons", []) if x.startswith("agent error")), "")
        errors += bool(err)
        print(f"{r['verdict']:5} {NAME} {task.id} {i}/{repeats} spent=${spend.total():.4f}"
              + (f" AGENT ERROR: {err[:160]}" if err else ""), flush=True)
check["ledger_after"] = round(spend.total(), 6)
check["runs_with_agent_error"] = errors
(out / "spend-checks.json").write_text(json.dumps({"hard_stop_usd": HARD_STOP, "checks": [check]}, indent=1) + "\n", encoding="utf-8")
print(f"ledger total ${spend.total():.4f}; runs with an agent error: {errors}", flush=True)
