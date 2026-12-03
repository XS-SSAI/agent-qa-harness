"""Token-cost benchmark: what does one PASSED task cost, per agent or model, with error bars.

  aqh cost run --agents a,b [--mode quick|full] [--suite S.json | --task T.json ...] [--tasks N] [--repeats R] --yes
  aqh cost report --run results/DIR [--prices prices/prices.json]
  aqh cost prices --models ID=LITELLM_KEY,... [--litellm FILE_OR_URL] [--date YYYY-MM-DD]

The main number is dollars per passed task: total agent spend divided by the runs that PASSED the harness's checks.
A cheap model that fails half its tasks can cost more per finished task than a dearer one that passes them.

  quick mode   up to 10 tasks x 3 repeats (the default suite has 4 open tasks, 6 with --include-heldout;
               add your own with --suite or --task to reach 10)
  full mode    the tasks and repeats you set (--tasks N, --repeats R; defaults: all tasks, 5 repeats)

Dollars come from the provider's own token counts (input, cached input, output, reasoning; OpenTelemetry GenAI
names) priced with the prices file, whose date is stamped on every report. When a run has no token counts (most
CLI agents only report a dollar total), the agent's own reported dollars are used and labelled as such.
The provider-reported dollars are kept next to the computed ones as a cross-check.

Error bars: pass rate gets a 95% Wilson interval; dollars per passed task gets a 95% bootstrap interval that
resamples whole tasks (all repeats of a task move together, because tasks differ more than repeats do).
Winner call: the two cheapest agents per passed task are compared on the tasks both ran (paired bootstrap of
the cost ratio). A winner is named only when the 95% range of the ratio stays below 1 and every task has at
least 3 repeats. Otherwise the report says there are not enough runs to call a winner.

ERROR rows (API failure, timeout) are left out of runs and dollars, as in the rest of the harness.
Nothing here calls a model except `cost run`, and that refuses to start without --yes.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

from .core import Task
from .stats import fmt_ci, wilson
from .tokens import Usage, cost_usd, from_litellm, load_prices, price_for, read_litellm, LITELLM_URL, PRICES

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUITE = ROOT / "suites" / "real-work-all.json"
QUICK_TASKS, QUICK_REPEATS, FULL_REPEATS = 10, 3, 5
MIN_REPEATS = 3
BOOT = 2000
STALE_DAYS = 30


# ---------- choosing tasks and running ----------

def select_tasks(suite_path: Path | None = None, task_paths: list[str] | None = None, limit: int | None = None,
                 include_heldout: bool = False) -> list[tuple[Task, str | None]]:
    """(task, rulebook path) from a suite file or from task files you bring. Held-out tasks only on request."""
    out: list[tuple[Task, str | None]] = []
    if task_paths:
        out = [(Task.load(p), None) for p in task_paths]
    else:
        sp = Path(suite_path or DEFAULT_SUITE)
        suite = json.loads(sp.read_text(encoding="utf-8"))
        for t in suite["tasks"]:
            task = Task.load(sp.parent / t["task"])
            if (task.heldout or t.get("heldout")) and not include_heldout:
                continue
            rb = t.get("rulebook") or suite.get("rulebook")
            out.append((task, str(sp.parent / rb) if rb and not Path(rb).is_absolute() else rb))
    return out[:limit] if limit else out


def run_cost(agents: list, tasks: list[tuple[Task, str | None]], repeats: int, outdir: Path,
             qa_spec: str = "default", mode: str = "cost-run", emit=print) -> list[dict]:
    """Every agent x task x repeat through run_one; rows saved to outdir/results.jsonl as they finish."""
    from .qa import build_qa
    from .runner import run_one, save
    rows = []
    for agent in agents:
        for task, rb in tasks:
            qa = build_qa(qa_spec, rb)
            for i in range(1, repeats + 1):
                r = run_one(agent, task, qa, mode)
                r["repeat"] = i
                rows.append(r)
                save([r], outdir)
                emit(f"{r['verdict']:5} agent={r['agent']} task={r['task']} repeat={i}/{repeats}")
    return rows


def load_rows(run: Path) -> list[dict]:
    src = run / "results.jsonl" if run.is_dir() else run
    if not src.is_file():
        return []
    return [r for r in (json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()) if "repeat" in r]


# ---------- dollars ----------

def row_cost(r: dict, prices: dict) -> tuple[float | None, str]:
    """(dollars, where they came from) for one row's agent spend."""
    u = Usage.from_otel(r.get("usage"))
    p = price_for(r.get("model"), prices)
    if u and p and (u.input_tokens or u.output_tokens):
        return cost_usd(u, p), "tokens x price file"
    usd = r.get("agent_usd")
    if isinstance(usd, (int, float)) and (r.get("agent_usd_source") or usd > 0):
        return float(usd), "reported by the agent"
    return None, "unknown"


def _reported(r: dict) -> float | None:
    usd = r.get("agent_usd")
    return float(usd) if isinstance(usd, (int, float)) and r.get("agent_usd_source") == "provider" else None


def _cpp(group: list[tuple[float, bool]]) -> float:
    cost = sum(c for c, _ in group)
    passes = sum(1 for _, p in group if p)
    return cost / passes if passes else math.inf


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    if xs[lo] == math.inf or xs[hi] == math.inf:
        return xs[hi] if xs[lo] != math.inf else math.inf
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def boot_cpp(by_task: dict[str, list[tuple[float, bool]]], seed: int = 0, n: int = BOOT) -> tuple[float, float]:
    """95% interval for dollars per passed task, resampling whole tasks."""
    rng = random.Random(seed)
    keys = sorted(by_task)
    if not keys:
        return math.inf, math.inf
    vals = []
    for _ in range(n):
        pick = [rng.choice(keys) for _ in keys]
        vals.append(_cpp([x for k in pick for x in by_task[k]]))
    return _pct(vals, 0.025), _pct(vals, 0.975)


def boot_ratio(a: dict, b: dict, seed: int = 0, n: int = BOOT) -> tuple[float, float, int]:
    """95% interval for cost-per-pass(a) / cost-per-pass(b) on the tasks both ran (paired)."""
    rng = random.Random(seed + 1)
    keys = sorted(set(a) & set(b))
    if not keys:
        return math.nan, math.nan, 0
    vals = []
    for _ in range(n):
        pick = [rng.choice(keys) for _ in keys]
        ca, cb = _cpp([x for k in pick for x in a[k]]), _cpp([x for k in pick for x in b[k]])
        vals.append(math.inf if ca == math.inf else (0.0 if cb == math.inf else (ca / cb if cb else math.inf)))
    return _pct(vals, 0.025), _pct(vals, 0.975), len(keys)


def summarise(rows: list[dict], prices: dict, seed: int = 0) -> dict:
    from .runner import verdict_of
    agents: dict[str, dict] = {}
    for r in rows:
        a = agents.setdefault(r.get("agent") or "?", {"rows": [], "errors": 0})
        if verdict_of(r) == "ERROR":
            a["errors"] += 1
        else:
            a["rows"].append(r)
    out = []
    for name, a in agents.items():
        rs = a["rows"]
        costs = [row_cost(r, prices) for r in rs]
        known = [(c, r["verdict"] == "PASS", r) for (c, _), r in zip(costs, rs) if c is not None]
        by_task: dict[str, list[tuple[float, bool]]] = {}
        for c, p, r in known:
            by_task.setdefault(r["task"], []).append((c, p))
        reps: dict[str, int] = {}
        for r in rs:
            reps[r["task"]] = reps.get(r["task"], 0) + 1
        passes = sum(1 for r in rs if r["verdict"] == "PASS")
        total = sum(c for c, _, _ in known)
        tok = Usage()
        for r in rs:
            tok = tok + (Usage.from_otel(r.get("usage")) or Usage())
        rep = [x for x in (_reported(r) for r in rs) if x is not None]
        lo, hi = boot_cpp(by_task, seed)
        out.append({
            "agent": name, "model": next((r.get("model") for r in rs if r.get("model")), None),
            "runs": len(rs), "errors": a["errors"], "passes": passes, "tasks": len(reps),
            "min_repeats": min(reps.values()) if reps else 0,
            "pass_ci": list(wilson(passes, len(rs))) if rs else [0.0, 1.0],
            "usd_total": round(total, 6), "unknown_cost_runs": len(rs) - len(known),
            "usd_per_pass": (total / passes) if passes and len(known) == len(rs) else None,
            "usd_per_pass_ci": [lo, hi],
            "cost_source": sorted({s for _, s in costs}),
            "reported_usd_total": round(sum(rep), 6) if rep else None, "reported_runs": len(rep),
            "tokens": tok.otel(), "_by_task": by_task,
        })
    out.sort(key=lambda x: (x["usd_per_pass"] is None, x["usd_per_pass"] or 0, x["agent"]))
    return {"agents": out, "call": winner_call(out, seed)}


def winner_call(agents: list[dict], seed: int = 0) -> dict:
    ok = [a for a in agents if a["usd_per_pass"] is not None]
    if len(agents) < 2:
        return {"winner": None, "enough": False, "text": "Only one agent ran, so there is nothing to compare."}
    if len(ok) < 2:
        return {"winner": None, "enough": False,
                "text": "Not enough runs to call a winner: fewer than two agents have a passed task with known cost."}
    a, b = ok[0], ok[1]
    lo, hi, shared = boot_ratio(a["_by_task"], b["_by_task"], seed)
    saving = round(100 * (1 - a["usd_per_pass"] / b["usd_per_pass"])) if b["usd_per_pass"] else 0
    rng = f"{lo:.2f}-{hi:.2f}" if not math.isnan(lo) else "-"
    base = (f"{a['agent']} costs ${a['usd_per_pass']:.4f} per passed task against ${b['usd_per_pass']:.4f} for "
            f"{b['agent']} ({saving}% less on these runs; 95% range of the cost ratio {rng}, over {shared} shared tasks).")
    short = [x["agent"] for x in (a, b) if x["min_repeats"] < MIN_REPEATS]
    if short:
        return {"winner": None, "enough": False, "ratio_ci": [lo, hi],
                "text": f"Not enough runs to call a winner: {', '.join(short)} has fewer than {MIN_REPEATS} repeats on "
                        f"some task. {base}"}
    if a["passes"] * b["runs"] < b["passes"] * a["runs"]:
        base += (f" It passes less often ({a['passes']}/{a['runs']} against {b['passes']}/{b['runs']}), so the saving "
                 "assumes failed runs are retried or checked.")
    if shared and hi < 1:
        return {"winner": a["agent"], "enough": True, "ratio_ci": [lo, hi], "text": f"Winner: {a['agent']}. {base}"}
    return {"winner": None, "enough": False, "ratio_ci": [lo, hi],
            "text": f"Not enough runs to call a winner: the 95% range still reaches 1 (same cost per pass). {base} "
                    "Add tasks or repeats and run again."}


# ---------- report ----------

def _money(x: float | None) -> str:
    return "-" if x is None else ("no upper bound" if x == math.inf else f"${x:.4f}")


def price_age_days(price_date: str, today: str | None = None) -> int:
    t = time.strptime(today or time.strftime("%Y-%m-%d"), "%Y-%m-%d")
    p = time.strptime(price_date, "%Y-%m-%d")
    return int((time.mktime(t) - time.mktime(p)) // 86400)


def report_md(summary: dict, prices: dict, meta: dict) -> str:
    age = price_age_days(prices["price_date"], meta.get("date"))
    md = ["# Cost per passed task", "",
          f"Prices: {Path(prices['_path']).name}, price date **{prices['price_date']}** ({prices.get('source', 'source not given')})."
          + (f" These prices are {age} days old: rebuild them with `aqh cost prices` before trusting the dollars." if age > STALE_DAYS else ""),
          f"Run: {meta.get('agents', '?')} agent(s) x {meta.get('tasks', '?')} task(s) x {meta.get('repeats', '?')} repeat(s); "
          f"QA: {meta.get('qa', '?')}. Report date {meta.get('date') or time.strftime('%Y-%m-%d')}.", "",
          f"**{summary['call']['text']}**", "",
          "| Agent | Model | Runs | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI | Dollars from |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a in summary["agents"]:
        lo, hi = a["usd_per_pass_ci"]
        cpp = _money(a["usd_per_pass"]) if a["passes"] else "no passed task"
        if a["unknown_cost_runs"]:
            cpp = f"incomplete ({a['unknown_cost_runs']} runs with no cost)"
        md.append(f"| {a['agent']} | {a['model'] or '-'} | {a['runs']} | {a['passes']}/{a['runs']} | {fmt_ci(a['passes'], a['runs'])} | "
                  f"${a['usd_total']:.4f} | {cpp} | {_money(lo) if a['passes'] else '-'} to {_money(hi) if a['passes'] else '-'} | "
                  f"{', '.join(a['cost_source']) or '-'} |")
    errs = sum(a["errors"] for a in summary["agents"])
    md += ["", f"ERROR rows left out (rerun them): {errs}." if errs else "No ERROR rows.", "",
           "Tokens (OpenTelemetry GenAI attribute names; input includes cached input, output includes reasoning):", "",
           "| Agent | gen_ai.usage.input_tokens | gen_ai.usage.cache_read.input_tokens | gen_ai.usage.output_tokens | "
           "gen_ai.usage.reasoning.output_tokens | Provider-reported $ |",
           "|---|---|---|---|---|---|"]
    for a in summary["agents"]:
        t = a["tokens"]
        rep = "-" if a["reported_usd_total"] is None else f"${a['reported_usd_total']:.4f} ({a['reported_runs']} runs)"
        md.append(f"| {a['agent']} | {t['gen_ai.usage.input_tokens']} | {t['gen_ai.usage.cache_read.input_tokens']} | "
                  f"{t['gen_ai.usage.output_tokens']} | {t['gen_ai.usage.reasoning.output_tokens']} | {rep} |")
    md += ["", "Dollars are agent spend only (QA judge spend is separate). The intervals show how far this sample can be "
           "trusted: with few tasks they are wide, and a bootstrap over few tasks is rough, so treat them as a floor on "
           "the uncertainty, not an exact range.", ""]
    return "\n".join(md) + "\n"


def write(summary: dict, prices: dict, meta: dict, outdir: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    # file name only: no local paths in saved results
    clean = {"price_file": Path(prices["_path"]).name, "price_date": prices["price_date"], "meta": meta, "call": summary["call"],
             "agents": [{k: v for k, v in a.items() if not k.startswith("_")} for a in summary["agents"]]}
    (outdir / "cost.json").write_text(json.dumps(clean, indent=1, default=str) + "\n", encoding="utf-8")
    p = outdir / "cost.md"
    p.write_text(report_md(summary, prices, meta), encoding="utf-8")
    return p


# ---------- command line ----------

def _models_arg(s: str) -> dict[str, str]:
    out = {}
    for part in [x.strip() for x in s.split(",") if x.strip()]:
        ours, _, key = part.partition("=")
        out[ours] = key or ours
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="aqh cost", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run agents x tasks x repeats and report cost per passed task (paid; needs --yes)")
    r.add_argument("--agents", required=True); r.add_argument("--mode", choices=["quick", "full"], default="quick")
    r.add_argument("--suite"); r.add_argument("--task", action="append", help="bring your own task file (repeatable)")
    r.add_argument("--tasks", type=int); r.add_argument("--repeats", type=int)
    r.add_argument("--qa", default="default", help="QA layers (default: code checks only, no judge spend)")
    r.add_argument("--prices"); r.add_argument("--out"); r.add_argument("--include-heldout", action="store_true")
    r.add_argument("--seed", type=int, default=0); r.add_argument("--yes", action="store_true", help="confirm the paid run")
    rp = sub.add_parser("report", help="rebuild the cost report from a saved run ($0)")
    rp.add_argument("--run", required=True); rp.add_argument("--prices"); rp.add_argument("--seed", type=int, default=0)
    pr = sub.add_parser("prices", help="rebuild the prices file from LiteLLM's maintained price list")
    pr.add_argument("--models", required=True, help="ID=LITELLM_KEY,... (ID is the model id the harness records)")
    pr.add_argument("--litellm", default=LITELLM_URL, help="downloaded copy or URL of LiteLLM's price list")
    pr.add_argument("--date"); pr.add_argument("--out", default=str(PRICES))
    a = ap.parse_args(argv)

    if a.cmd == "prices":
        d = from_litellm(read_litellm(a.litellm), _models_arg(a.models), a.date)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {a.out}: {len(d['models'])} models, price date {d['price_date']}")
        return 0
    prices = load_prices(a.prices)
    if a.cmd == "report":
        run = Path(a.run)
        rows = load_rows(run)
        if not rows:
            print(f"no cost-run rows (rows with a repeat number) in {run}")
            return 2
        meta = {"agents": len({x['agent'] for x in rows}), "tasks": len({x['task'] for x in rows}),
                "repeats": max(x["repeat"] for x in rows), "qa": rows[0].get("qa"), "date": time.strftime("%Y-%m-%d")}
        p = write(summarise(rows, prices, a.seed), prices, meta, run if run.is_dir() else run.parent)
        print("cost report:", p)
        return 0
    limit = a.tasks if a.mode == "full" else min(a.tasks or QUICK_TASKS, QUICK_TASKS)
    repeats = a.repeats or (QUICK_REPEATS if a.mode == "quick" else FULL_REPEATS)
    tasks = select_tasks(Path(a.suite) if a.suite else None, a.task, limit, a.include_heldout)
    names = [x.strip() for x in a.agents.split(",") if x.strip()]
    n = len(names) * len(tasks) * repeats
    cap = os.environ.get("AQH_CAP_USD", "5.0")
    print(f"Plan: {len(names)} agent(s) x {len(tasks)} task(s) x {repeats} repeat(s) = {n} agent runs; QA {a.qa}. "
          f"Spend cap AQH_CAP_USD=${cap} (aqh/spend.py) applies.")
    if not a.yes:
        print("Not started: these runs call paid models. Rerun with --yes to start.")
        return 2
    from .adapters import get_agent
    outdir = Path(a.out or f"results/{time.strftime('%Y-%m-%d_%H%M')}_cost")
    rows = run_cost([get_agent(x) for x in names], tasks, repeats, outdir, a.qa)
    meta = {"agents": len(names), "tasks": len(tasks), "repeats": repeats, "qa": a.qa, "mode": a.mode,
            "date": time.strftime("%Y-%m-%d")}
    summary = summarise(rows, prices, a.seed)
    p = write(summary, prices, meta, outdir)
    print(summary["call"]["text"])
    print("cost report:", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
