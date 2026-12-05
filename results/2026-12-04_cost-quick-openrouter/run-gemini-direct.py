"""Quick-mode cost run on OpenRouter models, with a spend check before each model.
Run from the repo root: py <this file> OUTDIR
Adds OpenRouter presets at runtime only (no repo code changed). Keys come from env; never printed."""
import json, os, sys
from pathlib import Path

os.environ.setdefault("AQH_CAP_USD", "15")
sys.path.insert(0, os.getcwd())
from aqh import spend
from aqh.adapters import llm_api, REGISTRY, get_agent
from aqh.costbench import select_tasks, run_cost, QUICK_TASKS, QUICK_REPEATS
from aqh.tokens import load_prices

HARD_STOP = 15.0
OR = "https://openrouter.ai/api/v1/chat/completions"
# (agent name, OpenRouter model id, worst-case $/1M in, out for the pre-model estimate)
MODELS_OR = [
    ("or-deepseek-v4-flash", "deepseek/deepseek-v4-flash", "deepseek", (0.09, 0.18)),
    ("or-deepseek-v4-pro", "deepseek/deepseek-v4-pro", "deepseek", (0.9, 1.5)),
    ("or-gemini-2.5-flash", "google/gemini-2.5-flash", "google", (0.3, 2.5)),
]
MODELS = [("gemini-flash", "gemini-2.5-flash (Google API)", "google", (0.3, 2.5))]
ONLY = os.environ.get("ONLY_TASK")
for name, model, fam, price in MODELS_OR:
    llm_api.PRESETS[name] = dict(url=OR, model=model, key="OPENROUTER_API_KEY", price=price, family=fam)
    REGISTRY[name] = (lambda n: (lambda: llm_api.LLMAgent(n)))(name)

out = Path(sys.argv[1])
tasks = select_tasks(None, None, QUICK_TASKS, False)
repeats = QUICK_REPEATS
in_tok = sum(len(t.material()) for t, _ in tasks) / 3.5 + 200 * len(tasks)  # generous chars->tokens
log = []
for name, model, fam, (pi, po) in MODELS:
    spent = spend.total()
    worst = (in_tok * pi + 16000 * len(tasks) * po) * repeats / 1e6  # every run hits the 16k output cap
    line = f"before {name}: spent ${spent:.4f}, worst case for this model ${worst:.4f}"
    print(line, flush=True)
    if spent + worst > HARD_STOP:
        log.append({"model": name, "skipped": True, "spent_before": spent, "worst_case": worst})
        print(f"STOP: {name} could take total past ${HARD_STOP}", flush=True)
        break
    from aqh.qa import build_qa
    from aqh.runner import run_one, save
    done = set()
    if (out / "results.jsonl").exists():
        for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); done.add((r["agent"], r["task"], r.get("repeat")))
    agent = get_agent(name)
    for task, rb in [x for x in tasks if not ONLY or x[0].id == ONLY]:
        qa = build_qa("default", rb)
        for i in range(1, repeats + 1):
            if (name, task.id, i) in done:
                continue
            r = run_one(agent, task, qa, "cost-run"); r["repeat"] = i
            save([r], out)
            print(f"{r['verdict']:5} {name} {task.id} {i}/{repeats} spent=${spend.total():.4f}", flush=True)
    log.append({"model": name, "or_model": model, "spent_before": round(spent, 6), "worst_case": round(worst, 6),
                "spent_after": round(spend.total(), 6)})
print(f"total spent ${spend.total():.4f}", flush=True)
(out / "spend-checks-gemini.json").write_text(json.dumps({"hard_stop_usd": HARD_STOP, "checks": log}, indent=1) + "\n", encoding="utf-8")
