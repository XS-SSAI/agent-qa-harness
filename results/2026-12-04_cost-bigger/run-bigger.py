"""Bigger cost run, 4 Dec 2026: the same four models as the quick runs, on 6 open tasks x 5 repeats (120 runs).
Run from the repo root:  py results/2026-12-04_cost-bigger/run-bigger.py results/2026-12-04_cost-bigger
Same routes as the quick runs: DeepSeek V4 Flash and Pro through OpenRouter (presets added at runtime, as in
results/2026-12-04_cost-quick-openrouter/run-openrouter.py), Gemini 2.5 Flash through Google's API (repo preset
`gemini-flash`), Amazon Ergo 1.0 through OpenRouter (repo preset `ergo`). Code checks only, no judge.
Tasks: the 4 open tasks of the default suite plus listings-houston and listings-las-vegas (open tasks, not in the
default suite; same rulebook as listings-denver). Held-out tasks are left out: they are kept for a calibrated final
scoring run.
Order is repeat -> task -> model, so a stop leaves every model with the same tasks and repeats.
Spend: César approved this run at an estimate of about $1 to $3. It stops before any call that could take THIS run past
RUN_CAP ($3.00), counting a run that left no ledger entry at its worst case, and before anything that could take the
night's total past $15. Keys come from env (OPENROUTER_API_KEY, GEMINI_API_KEY); never printed."""
import json, os, sys
from pathlib import Path

os.environ.setdefault("AQH_CAP_USD", "15")
sys.path.insert(0, os.getcwd())
from aqh import spend
from aqh.adapters import llm_api, REGISTRY, get_agent
from aqh.costbench import select_tasks
from aqh.core import Task
from aqh.qa import build_qa
from aqh.runner import run_one, save

RUN_CAP = 3.00            # this run, as approved ("about $1 to $3")
NIGHT_CAP = 15.0          # one cap for all of tonight's runs
UNLOGGED_EARLIER = 0.035  # first quick run's calls that never reached the ledger (upper bound)
REPEATS = 5
OUTPUT_CAP = 16000        # tokens; worst case assumes every run hits it
OR = "https://openrouter.ai/api/v1/chat/completions"
for name, model in [("or-deepseek-v4-flash", "deepseek/deepseek-v4-flash"), ("or-deepseek-v4-pro", "deepseek/deepseek-v4-pro")]:
    llm_api.PRESETS[name] = dict(url=OR, model=model, key="OPENROUTER_API_KEY", price=(0.09, 0.18), family="deepseek")
    REGISTRY[name] = (lambda n: (lambda: llm_api.LLMAgent(n)))(name)
# (agent, worst-case $/1M in, out). Generous: Flash at ~3x the file price (OpenRouter billed 1.7x), Pro at DeepSeek's direct price.
MODELS = [("or-deepseek-v4-flash", (0.30, 0.60)), ("gemini-flash", (0.30, 2.50)),
          ("or-deepseek-v4-pro", (1.32, 3.96)), ("ergo", (1.00, 3.00))]

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
tasks = select_tasks(None, None, None, False)                       # 4 open tasks of the default suite
rb_listings = dict((t.id, rb) for t, rb in tasks)["listings-denver"]  # same rulebook for the other cities
tasks += [(Task.load("tasks/listings-houston.json"), rb_listings), (Task.load("tasks/listings-las-vegas.json"), rb_listings)]
assert len(tasks) == 6 and not any(t.heldout for t, _ in tasks)

def worst(task, price):
    pi, po = price
    return (len(task.material()) / 3.5 + 200) * pi / 1e6 + OUTPUT_CAP * po / 1e6

done = set()
if (out / "results.jsonl").exists():   # resume without re-running finished rows
    for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); done.add((r["agent"], r["task"], r.get("repeat")))
checks_path = out / "spend-checks.json"
state = json.loads(checks_path.read_text(encoding="utf-8")) if checks_path.exists() else {}
ledger_start = state.get("ledger_start", round(spend.total(), 6))
unlogged = state.get("unlogged_this_run_upper_bound", 0.0)
plan_worst = sum(worst(t, p) for t, _ in tasks for _, p in MODELS) * REPEATS
print(f"plan: {len(MODELS)} models x {len(tasks)} tasks x {REPEATS} repeats; worst case if every run hit the cap "
      f"${plan_worst:.2f}; this run stops at ${RUN_CAP:.2f}", flush=True)
agents = {n: get_agent(n) for n, _ in MODELS}
stopped, errors, n_new = None, 0, 0

def write_state():
    checks_path.write_text(json.dumps({
        "run_cap_usd": RUN_CAP, "night_cap_usd": NIGHT_CAP, "ledger_start": ledger_start,
        "ledger_now": round(spend.total(), 6), "this_run_ledger": round(spend.total() - ledger_start, 6),
        "unlogged_this_run_upper_bound": round(unlogged, 6), "unlogged_earlier_upper_bound": UNLOGGED_EARLIER,
        "worst_case_whole_plan": round(plan_worst, 4), "runs_this_session": n_new,
        "runs_with_agent_error_this_session": errors, "stopped": stopped}, indent=1) + "\n", encoding="utf-8")

for i in range(1, REPEATS + 1):
    for task, rb in tasks:
        qa = build_qa("default", rb)
        for name, price in MODELS:
            if (name, task.id, i) in done:
                continue
            w = worst(task, price)
            run_so_far = spend.total() - ledger_start + unlogged
            night = spend.total() + UNLOGGED_EARLIER + unlogged
            if run_so_far + w > RUN_CAP or night + w > NIGHT_CAP:
                stopped = f"before {name} {task.id} repeat {i}: this run ${run_so_far:.4f} + worst ${w:.4f}"
                break
            before = spend.total()
            r = run_one(agents[name], task, qa, "cost-run"); r["repeat"] = i
            save([r], out); n_new += 1
            if spend.total() <= before:            # nothing reached the ledger: count it at its worst case
                unlogged += w
            err = r.get("error") or next((x for x in r.get("reasons", []) if x.startswith("agent error")), "")
            errors += bool(err)
            print(f"{r['verdict']:5} {name} {task.id} {i}/{REPEATS} run=${spend.total() - ledger_start + unlogged:.4f}"
                  + (f" AGENT ERROR: {err[:160]}" if err else ""), flush=True)
            write_state()
        if stopped: break
    if stopped: break
write_state()
print(("STOPPED " + stopped) if stopped else "all runs done", flush=True)
print(f"this run: ledger ${spend.total() - ledger_start:.4f}, unlogged upper bound ${unlogged:.4f}; "
      f"runs with an agent error: {errors}", flush=True)
