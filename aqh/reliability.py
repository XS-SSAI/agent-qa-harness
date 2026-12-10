"""Reliability report for a saved run: task-level error bars, the pass^k curve, and cost-of-pass with a reliability
floor. Standard library only, no model calls ($0). Reads any results.jsonl the runner or `aqh cost run` wrote.

Three ideas from the 9 Dec paper search:

1. Error bars by task, not by run ("A Hierarchical Statistical Framework for Evaluating Agent Reliability",
   Milletari, arXiv:2611.19614). Repeats of one task are not independent, so pooling every run into one Wilson
   interval makes the bars too narrow. In the paper's example the task-aware standard error was 0.07329 against
   0.02502 pooled, about 2.93 times wider. Here: a two-level bootstrap (resample tasks, then repeats inside each task)
   next to the pooled Wilson interval, and the ratio of the two widths.
2. The whole pass@k / pass^k curve, not only pass^3 ("One Success Isn't Reliability: ThinkingBox", Li,
   arXiv:2608.19741: one model fell from 66.50% pass@1 to 47.53% pass^20). pass@k = at least one of k runs passes;
   pass^k = all k pass. Both use the unbiased per-task estimators, averaged over tasks.
3. Cost-of-pass with a reliability floor ("Cost-of-Pass", Erol, arXiv:2504.13359: the expected money spent per
   correct answer). Cost-of-pass = mean cost per run / pass rate. An agent can only win if the lower 95% bound of its
   pass^k clears the floor; the winner is the cheapest eligible agent. A cheap agent that fails often is shown but
   not eligible.

The lower bound used for the floor is the stricter of (a) the two-level bootstrap bound on pass^k and (b) the pooled
Wilson lower bound raised to the power k. (a) alone reads 1.0 for an agent that passed every sampled run, because
the bootstrap can never draw a failure it has not seen; (b) keeps that case honest.

  aqh reliability --run results/DIR [--k 3] [--floor 0.5] [--out DIR]
  aqh reliability --file results.jsonl ...

ERROR rows (agent or judge did not run) are left out, as everywhere in the harness.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from math import comb
from pathlib import Path

from .stats import wilson

B = 2000
K_DEFAULT = 3
FLOOR_DEFAULT = 0.5


def verdict(r: dict) -> str:
    v = r.get("verdict")
    if v in ("PASS", "FAIL", "ERROR"):
        return v
    return "PASS" if r.get("pass") else "FAIL"


def load_rows(path: str | Path) -> list[dict]:
    p = Path(path)
    if p.is_dir():
        p = p / "results.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def by_agent_task(rows: list[dict]) -> dict[str, dict[str, list[dict]]]:
    out: dict[str, dict[str, list[dict]]] = {}
    for r in rows:
        if verdict(r) == "ERROR":
            continue
        out.setdefault(r["agent"], {}).setdefault(r["task"], []).append(r)
    return out


def pass_at_k(c: int, n: int, k: int) -> float:
    """Unbiased chance that at least one of k runs passes, from c passes in n runs."""
    if n - c < k:
        return 1.0
    return 1 - comb(n - c, k) / comb(n, k)


def pass_hat(c: int, n: int, k: int) -> float:
    """Unbiased chance that all k runs pass (pass^k), from c passes in n runs."""
    return comb(c, k) / comb(n, k) if k <= n else float("nan")


def curve(tasks: dict[str, list[bool]], kmax: int) -> list[dict]:
    """Mean over tasks of pass@k and pass^k for k = 1..kmax (kmax <= fewest repeats on any task)."""
    out = []
    for k in range(1, kmax + 1):
        at = [pass_at_k(sum(v), len(v), k) for v in tasks.values()]
        hat = [pass_hat(sum(v), len(v), k) for v in tasks.values()]
        out.append({"k": k, "pass_at_k": sum(at) / len(at), "pass_hat_k": sum(hat) / len(hat)})
    return out


def _metric(tasks: list[list[bool]], k: int) -> tuple[float, float]:
    """(mean per-task pass rate, mean per-task pass^k) for one sample."""
    rates = [sum(v) / len(v) for v in tasks]
    hats = [pass_hat(sum(v), len(v), k) for v in tasks]
    return sum(rates) / len(rates), sum(hats) / len(hats)


def two_level_bootstrap(tasks: dict[str, list[bool]], k: int, b: int = B, seed: int = 0) -> dict:
    """95% percentile bounds for the pass rate and pass^k: resample tasks, then repeats inside each drawn task."""
    rng = random.Random(seed)
    vals = list(tasks.values())
    rates, hats = [], []
    for _ in range(b):
        sample = []
        for _ in vals:
            v = vals[rng.randrange(len(vals))]
            sample.append([v[rng.randrange(len(v))] for _ in v])
        r, h = _metric(sample, k)
        rates.append(r)
        hats.append(h)
    rates.sort()
    hats.sort()
    lo, hi = int(0.025 * b), int(0.975 * b) - 1
    return {"rate": (rates[lo], rates[hi]), "pass_hat_k": (hats[lo], hats[hi])}


def agent_report(agent: str, tasks_rows: dict[str, list[dict]], k: int = K_DEFAULT, seed: int = 0) -> dict:
    tasks = {t: [verdict(r) == "PASS" for r in rs] for t, rs in tasks_rows.items()}
    runs = sum(len(v) for v in tasks.values())
    passes = sum(sum(v) for v in tasks.values())
    min_rep = min(len(v) for v in tasks.values())
    wl, wh = wilson(passes, runs)
    rep = {"agent": agent, "tasks": len(tasks), "runs": runs, "passes": passes, "min_repeats": min_rep,
           "pooled_ci": (wl, wh), "k": k, "curve": curve(tasks, min(min_rep, max(k, 5)))}
    if min_rep >= k and len(tasks) >= 2:
        bs = two_level_bootstrap(tasks, k, seed=seed)
        rep["task_ci"] = bs["rate"]
        tw = bs["rate"][1] - bs["rate"][0]
        rep["width_ratio"] = tw / (wh - wl) if wh > wl and tw > 0 else None  # None when every draw is the same (all pass)
        point = _metric(list(tasks.values()), k)[1]
        rep["pass_hat_k"] = point
        rep["pass_hat_k_ci"] = bs["pass_hat_k"]
        rep["floor_bound"] = min(bs["pass_hat_k"][0], wl ** k)
    else:
        rep["task_ci"] = rep["pass_hat_k"] = rep["pass_hat_k_ci"] = rep["floor_bound"] = rep["width_ratio"] = None
        rep["why_no_ci"] = (f"needs >= {k} repeats on every task and >= 2 tasks "
                            f"(has {min_rep} repeats, {len(tasks)} tasks)")
    costs = [r.get("agent_usd") for rs in tasks_rows.values() for r in rs]
    known = [c for c in costs if isinstance(c, (int, float)) and not isinstance(c, bool)]
    rep["cost_runs_known"] = len(known)
    rep["usd_per_run"] = sum(known) / len(known) if known else None
    rate = passes / runs if runs else 0
    rep["cost_of_pass"] = (rep["usd_per_run"] / rate if rate else math.inf) if rep["usd_per_run"] is not None else None
    return rep


def winner(reps: list[dict], floor: float = FLOOR_DEFAULT) -> dict:
    """Cheapest cost-of-pass among agents whose pass^k lower bound clears the floor."""
    priced = [r for r in reps if r["cost_of_pass"] is not None]
    elig = [r for r in priced if r["floor_bound"] is not None and r["floor_bound"] >= floor]
    cheapest = min(priced, key=lambda r: r["cost_of_pass"]) if priced else None
    if not elig:
        return {"winner": None, "eligible": [], "cheapest": cheapest and cheapest["agent"],
                "text": f"No winner: no agent's pass^k lower bound reaches the floor of {floor:.2f}. "
                        "Add repeats or tasks, or lower the floor on purpose."}
    best = min(elig, key=lambda r: r["cost_of_pass"])
    text = (f"Winner: {best['agent']}, ${best['cost_of_pass']:.4f} per passed task among agents whose pass^{best['k']} "
            f"lower bound is at least {floor:.2f}.")
    if cheapest and cheapest["agent"] != best["agent"]:
        text += (f" {cheapest['agent']} is cheaper per pass (${cheapest['cost_of_pass']:.4f}) but its pass^{best['k']} "
                 f"lower bound is {fmt_p(cheapest['floor_bound'])}, below the floor.")
    return {"winner": best["agent"], "eligible": [r["agent"] for r in elig], "cheapest": cheapest and cheapest["agent"],
            "text": text}


def fmt_p(x) -> str:
    return "-" if x is None else f"{round(100 * x)}%"


def _rng(t) -> str:
    return "-" if t is None else f"{round(100 * t[0])}-{round(100 * t[1])}%"


def report(rows: list[dict], k: int = K_DEFAULT, floor: float = FLOOR_DEFAULT, seed: int = 0) -> dict:
    groups = by_agent_task(rows)
    reps = [agent_report(a, ts, k, seed) for a, ts in sorted(groups.items())]
    errors = sum(1 for r in rows if verdict(r) == "ERROR")
    return {"k": k, "floor": floor, "bootstrap": B, "seed": seed, "errors_left_out": errors,
            "agents": reps, "call": winner(reps, floor)}


def report_md(res: dict, source: str = "") -> str:
    k = res["k"]
    md = ["# Reliability report", ""]
    if source:
        md += [f"Source: `{source}`. ERROR rows left out: {res['errors_left_out']}.", ""]
    md += [f"**{res['call']['text']}**", "",
           "## Error bars by task, and cost-of-pass", "",
           f"Pooled = one Wilson interval over every run. By task = two-level bootstrap ({res['bootstrap']} draws): tasks "
           f"first, then repeats inside each task. Repeats of one task are not independent, so the by-task range is the "
           f"one to trust. Floor bound = the stricter of the bootstrap lower bound on pass^{k} and the pooled Wilson lower "
           f"bound to the power {k}. Cost-of-pass = mean $ per run / pass rate, from the `agent_usd` recorded on each row "
           f"(runs with no recorded cost are left out of the mean).", "",
           f"| Agent | Tasks x repeats | Passed | Pooled 95% | By task 95% | Width ratio | pass^{k} | pass^{k} 95% | "
           f"Floor bound | $ per run | Cost-of-pass |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["agents"]:
        cop = r["cost_of_pass"]
        cop_s = "-" if cop is None else ("no pass" if cop == math.inf else f"${cop:.4f}")
        usd = "-" if r["usd_per_run"] is None else f"${r['usd_per_run']:.4f}"
        if r["usd_per_run"] is not None and r["cost_runs_known"] < r["runs"]:
            usd += f" ({r['cost_runs_known']}/{r['runs']} runs priced)"
        wr = "-" if r["width_ratio"] is None else f"{r['width_ratio']:.2f}x"
        md.append(f"| {r['agent']} | {r['tasks']} x {r['min_repeats']}+ | {r['passes']}/{r['runs']} | {_rng(r['pooled_ci'])} | "
                  f"{_rng(r['task_ci'])} | {wr} | {fmt_p(r['pass_hat_k'])} | {_rng(r['pass_hat_k_ci'])} | "
                  f"{fmt_p(r['floor_bound'])} | {usd} | {cop_s} |")
    md += ["", f"Eligible to win (floor bound >= {res['floor']:.2f}): "
           + (", ".join(res["call"]["eligible"]) or "none") + ".", "",
           "## pass@k and pass^k curve", "",
           "pass@k: at least one of k runs passes. pass^k: all k pass. Mean over tasks (unbiased estimators). "
           "A wide gap between the two lines means the agent can do the task but not every time.", ""]
    kmax = max(len(r["curve"]) for r in res["agents"]) if res["agents"] else 0
    md += ["| Agent | " + " | ".join(f"k={i}" for i in range(1, kmax + 1)) + " |", "|---|" + "---|" * kmax]
    for r in res["agents"]:
        cells = [f"{fmt_p(c['pass_at_k'])} / {fmt_p(c['pass_hat_k'])}" for c in r["curve"]]
        cells += ["-"] * (kmax - len(cells))
        md.append(f"| {r['agent']} | " + " | ".join(cells) + " |")
    md += ["", "Cells are pass@k / pass^k."]
    notes = [f"- {r['agent']}: no task-level range, {r['why_no_ci']}." for r in res["agents"] if r.get("why_no_ci")]
    if notes:
        md += [""] + notes
    return "\n".join(md) + "\n"


def _jsonable(res: dict) -> dict:
    def fix(x):
        if isinstance(x, float) and math.isinf(x):
            return "inf"
        if isinstance(x, tuple):
            return [fix(i) for i in x]
        if isinstance(x, list):
            return [fix(i) for i in x]
        if isinstance(x, dict):
            return {k: fix(v) for k, v in x.items()}
        return x
    return fix(res)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aqh reliability", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--run", help="results folder holding results.jsonl")
    src.add_argument("--file", help="a results.jsonl file")
    ap.add_argument("--k", type=int, default=K_DEFAULT)
    ap.add_argument("--floor", type=float, default=FLOOR_DEFAULT, help="minimum lower bound of pass^k to be eligible to win")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    path = a.run or a.file
    res = report(load_rows(path), a.k, a.floor, a.seed)
    md = report_md(res, path)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "reliability.json").write_text(json.dumps(_jsonable(res), indent=1) + "\n", encoding="utf-8")
        (out / "reliability.md").write_text(md, encoding="utf-8")
        print("reliability:", out / "reliability.md")
    else:
        print(md)
    return 0
