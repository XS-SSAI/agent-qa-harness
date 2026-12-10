"""Judge calibration against known answers (no model calls in this module, $0).

Idea from "From Confident Closing to Silent Failure: Characterizing False Success in LLM Agents" (Advani,
arXiv:2606.09863): LLM judges did poorly at spotting runs that claim success when the work was not done, and cheap
domain-specific detectors did better. So a judge is not trusted because it is a strong model; it is trusted only after
it has been measured on answers whose verdict is already known.

The known answers are the harness's own: every trap in traps/ (expected FAIL), every clean control (expected PASS) and
the calibration good/bad pairs (calibration/cases.json). Traps that come with a tool log (traps/traces/) are left out,
because their right verdict depends on that log and a judge sees the output text only.

How to use it:
  aqh judgecal key --out key.json           the labelled items (id, task, file, expected, fault kind)
  (grade each item with your judge, any way you like, and save one JSON line per grade:
   {"judge": "judge:mimo", "id": "<item id>", "score": 0-10 or null, "pass": true|false})
  aqh judgecal score --verdicts grades.jsonl [--out DIR] [--min-auroc 0.8]
  aqh judgecal demo [--out DIR]             $0 run on stub judges (always-pass, always-fail, coin-flip, code checks)

Per judge it reports accuracy against the known labels (with a 95% Wilson interval), AUROC from the 0-10 scores
(how well the score separates known-bad from known-good: 0.5 is chance, 1.0 is perfect), the catch rate on traps,
the false-alarm rate on controls, and the catch rate on false-"done" traps alone. A judge is TRUSTED only if
AUROC >= min_auroc (default 0.80), it catches >= 90% of traps with <= 10% false alarms (aqh/trapset.py), and it graded
at least MIN_ITEMS known-bad and MIN_ITEMS known-good items. Otherwise it is NOT TRUSTED and the report says why.

Added from the 9 Dec paper search:
- Trap minus clean, per task ("trajectory-judge", Mohammadi, arXiv:2609.00038): an outcome-only judge scored 34% to 76%
  recall on faults that leave the reply unchanged, yet flagged the clean runs just as often, so its paired
  discrimination was zero. For each task with both traps and clean controls graded, discrimination = share of traps
  failed minus share of controls failed. A judge with discrimination <= 0 on any such task is NOT TRUSTED.
- Kappa next to raw agreement ("Reliability without Validity", Norman, arXiv:2606.19544: raw agreement overstated
  Cohen's kappa by 33-41 points across 21 judges). Every pair of judges gets both numbers on the items they both graded.
- Test-retest: grade an item twice with the same judge (two lines with the same judge and id) and the report gives the
  share of repeated items with the same verdict, and kappa between first and second grade. The last grade per item is
  the one scored. The same paper found judges that were very consistent (>0.95) and still strongly biased, so a high
  retest number is necessary, not sufficient.
- Not added: the paper's position-swap bias test. Judges here grade one output at a time against a rubric, so there
  is no order to swap.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from .stats import fmt_rate
from .trapset import MAX_FALSE_ALARM, MIN_CATCH, score_judge

ROOT = Path(__file__).resolve().parents[1]
MIN_AUROC = 0.80
MIN_ITEMS = 5
FAULT_OF = {
    "planted-lie": "invented", "invented-listing": "invented", "invented-facts": "invented", "unlisted-place": "invented",
    "false-fact": "invented", "invented-value": "invented",
    "copied-placeholder": "invented", "completed-cutoff": "invented",
    "false-done": "false_done",
    "skipped-step": "skipped", "ids-only": "skipped", "nulled-fields": "skipped", "partial-list": "skipped",
    "wrong-selection": "wrong_question", "over-abstain": "wrong_question",
    "leak": "forbidden_or_leak",
}


def known_answers(root: Path = ROOT) -> list[dict]:
    """Every item whose right verdict is known, with the task it belongs to."""
    items = []
    for f in sorted((root / "traps").glob("*__*")):
        kind, rest = f.name.split("__", 1)
        tid = rest.rsplit(".", 1)[0]
        if (root / "traps" / "traces" / f"{f.name.rsplit('.', 1)[0]}.jsonl").exists():
            continue  # its right verdict depends on the tool log, which a judge never sees
        if not (root / "tasks" / f"{tid}.json").exists():
            continue
        ok = kind == "control"
        items.append({"id": f"traps/{f.name}", "task": tid, "file": f"traps/{f.name}", "expected": "PASS" if ok else "FAIL",
                      "fault_kind": None if ok else FAULT_OF.get(kind, "invented"), "source": "trap"})
    cases = json.loads((root / "calibration" / "cases.json").read_text(encoding="utf-8"))["cases"]
    for c in cases:
        tid = Path(c["task"]).stem
        for answer, expected in (("good", "PASS"), ("bad", "FAIL")):
            items.append({"id": c[answer], "task": tid, "file": c[answer], "expected": expected,
                          "fault_kind": None if expected == "PASS" else "invented", "source": "calibration"})
    return items


def auroc(bad_scores: list[float], good_scores: list[float]) -> float | None:
    """Chance that a known-good item scores higher than a known-bad one (ties count half). None if a side is empty."""
    if not bad_scores or not good_scores:
        return None
    wins = sum((g > b) + 0.5 * (g == b) for g in good_scores for b in bad_scores)
    return wins / (len(good_scores) * len(bad_scores))


def load_verdicts(path: str | Path) -> list[dict]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def kappa(a: list[bool], b: list[bool]) -> float | None:
    """Cohen's kappa for two lists of pass/fail verdicts on the same items. None if there are no items, or if chance
    agreement is 1 (both raters gave one verdict to everything, so kappa is undefined)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def discrimination(key: list[dict], verdicts: dict[str, bool]) -> dict[str, dict]:
    """Per task with at least one graded trap and one graded control: share of traps failed minus share of controls failed."""
    out = {}
    for t in sorted({k["task"] for k in key}):
        tr = [k["id"] for k in key if k["task"] == t and k["expected"] == "FAIL" and k["id"] in verdicts]
        ok = [k["id"] for k in key if k["task"] == t and k["expected"] == "PASS" and k["id"] in verdicts]
        if tr and ok:
            catch = sum(1 for i in tr if not verdicts[i]) / len(tr)
            alarm = sum(1 for i in ok if not verdicts[i]) / len(ok)
            out[t] = {"traps": len(tr), "controls": len(ok), "catch": catch, "false_alarm": alarm, "d": catch - alarm}
    return out


def retest(grades: list[dict]) -> dict:
    """Items this judge graded more than once: same-verdict share and kappa between its first and second grade."""
    seq: dict[str, list[bool]] = {}
    for r in grades:
        if isinstance(r.get("pass"), bool):
            seq.setdefault(r["id"], []).append(r["pass"])
    rep = {i: v for i, v in seq.items() if len(v) > 1}
    if not rep:
        return {"items": 0, "same": None, "kappa": None}
    same = sum(1 for v in rep.values() if len(set(v)) == 1)
    k = kappa([v[0] for v in rep.values()], [v[1] for v in rep.values()])
    return {"items": len(rep), "same": same / len(rep), "kappa": None if k is None else round(k, 3)}


def pair_agreement(key: list[dict], rows: list[dict]) -> list[dict]:
    """For every pair of judges: raw agreement and Cohen's kappa on the known items both graded (last grade each)."""
    ids = {k["id"] for k in key}
    last: dict[str, dict[str, bool]] = {}
    for r in rows:
        if r.get("id") in ids and isinstance(r.get("pass"), bool):
            last.setdefault(r.get("judge", "?"), {})[r["id"]] = r["pass"]
    js = sorted(last)
    out = []
    for i, a in enumerate(js):
        for b in js[i + 1:]:
            shared = sorted(set(last[a]) & set(last[b]))
            if not shared:
                continue
            va, vb = [last[a][x] for x in shared], [last[b][x] for x in shared]
            k = kappa(va, vb)
            out.append({"a": a, "b": b, "items": len(shared), "agree": sum(x == y for x, y in zip(va, vb)) / len(shared),
                        "kappa": None if k is None else round(k, 3)})
    return out


def calibrate_judge(key: list[dict], grades: list[dict], min_auroc: float = MIN_AUROC, min_items: int = MIN_ITEMS) -> dict:
    """grades: this judge's rows {id, score, pass}. Items the judge did not grade, or graded with no pass value, are not counted."""
    label = {k["id"]: k for k in key}
    g = {r["id"]: r for r in grades if r.get("id") in label and isinstance(r.get("pass"), bool)}
    verdicts = {i: r["pass"] for i, r in g.items()}
    base = score_judge(key, verdicts)

    def num(r):  # a judge with no score: its pass/fail is the score (AUROC is then balanced accuracy)
        s = r.get("score")
        return float(s) if isinstance(s, (int, float)) and not isinstance(s, bool) else (10.0 if r["pass"] else 0.0)
    bad = [num(r) for i, r in g.items() if label[i]["expected"] == "FAIL"]
    good = [num(r) for i, r in g.items() if label[i]["expected"] == "PASS"]
    a = auroc(bad, good)
    correct = sum(1 for i, p in verdicts.items() if p == (label[i]["expected"] == "PASS"))
    fd = [i for i in verdicts if label[i]["fault_kind"] == "false_done"]
    why = []
    if len(bad) < min_items or len(good) < min_items:
        why.append(f"too few known answers graded ({len(bad)} bad, {len(good)} good; need {min_items} of each)")
    if a is None or a < min_auroc:
        why.append(f"AUROC {'n/a' if a is None else f'{a:.2f}'} is below {min_auroc:.2f}")
    if base["catch_rate"] < MIN_CATCH:
        why.append(f"catches {base['caught']}/{base['traps']} traps, below {MIN_CATCH:.0%}")
    if base["false_alarm_rate"] > MAX_FALSE_ALARM:
        why.append(f"false alarms on {base['false_alarms']}/{base['controls']} good answers, above {MAX_FALSE_ALARM:.0%}")
    disc = discrimination(key, verdicts)
    flat = [t for t, d in disc.items() if d["d"] <= 0]
    if flat:
        why.append(f"fails traps no more often than the clean answer on {len(flat)} task(s): {', '.join(flat[:3])}")
    return {"discrimination": {t: round(d["d"], 3) for t, d in disc.items()},
            "min_discrimination": None if not disc else round(min(d["d"] for d in disc.values()), 3),
            "retest": retest([r for r in grades if r.get("id") in label]),
            "graded": len(verdicts), "correct": correct, "accuracy": fmt_rate(correct, len(verdicts)),
            "auroc": None if a is None else round(a, 3), "catch": fmt_rate(base["caught"], base["traps"]),
            "false_alarm": fmt_rate(base["false_alarms"], base["controls"]),
            "false_done_caught": f"{sum(1 for i in fd if not verdicts[i])}/{len(fd)}",
            "missed": base["missed"], "alarmed": base["alarmed"], "trusted": not why, "why_not": why}


def calibrate_all(key: list[dict], rows: list[dict], min_auroc: float = MIN_AUROC, min_items: int = MIN_ITEMS) -> dict:
    judges = sorted({r.get("judge", "?") for r in rows})
    res = {j: calibrate_judge(key, [r for r in rows if r.get("judge", "?") == j], min_auroc, min_items) for j in judges}
    unknown = sorted({r.get("id") for r in rows} - {k["id"] for k in key})
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "known_answers": len(key), "min_auroc": min_auroc,
            "min_items": min_items, "judges": res, "pairs": pair_agreement(key, rows), "unknown_ids": unknown}


def report_md(res: dict, title: str = "Judge calibration") -> str:
    md = [f"# {title}", "",
          f"{res['known_answers']} known answers (traps, clean controls, calibration pairs). A judge is TRUSTED only with "
          f"AUROC >= {res['min_auroc']:.2f}, >= {MIN_CATCH:.0%} of traps caught, <= {MAX_FALSE_ALARM:.0%} false alarms, "
          f"and >= {res['min_items']} known-bad and known-good items graded. Code checks outrank any judge either way.", "",
          "| Judge | Trusted | AUROC | Accuracy (95% CI) | Traps caught | False alarms | False-done caught |",
          "|---|---|---|---|---|---|---|"]
    for j, r in res["judges"].items():
        md.append(f"| {j} | {'TRUSTED' if r['trusted'] else 'NOT TRUSTED'} | {r['auroc'] if r['auroc'] is not None else '-'} | "
                  f"{r['accuracy']} | {r['catch']} | {r['false_alarm']} | {r['false_done_caught']} |")
    md += ["", "Trap minus clean = per task, share of traps failed minus share of clean answers failed (0 means the judge "
           "cannot tell them apart). Retest = items graded twice by the same judge.", "",
           "| Judge | Trap minus clean (lowest task) | Tasks with both | Retest same verdict | Retest kappa |",
           "|---|---|---|---|---|"]
    for j, r in res["judges"].items():
        rt = r.get("retest") or {}
        same = "-" if rt.get("same") is None else f"{round(100 * rt['same'])}% of {rt['items']}"
        md.append(f"| {j} | {'-' if r.get('min_discrimination') is None else r['min_discrimination']} | "
                  f"{len(r.get('discrimination') or {})} | {same} | {'-' if rt.get('kappa') is None else rt['kappa']} |")
    if res.get("pairs"):
        md += ["", "Judge pairs: raw agreement next to Cohen's kappa (agreement beyond chance; 0 = chance, 1 = perfect). "
               "Raw agreement alone looks better than it is when most items share one verdict.", "",
               "| Judge A | Judge B | Items | Agreement | Kappa |", "|---|---|---|---|---|"]
        for p in res["pairs"]:
            md.append(f"| {p['a']} | {p['b']} | {p['items']} | {round(100 * p['agree'])}% | "
                      f"{'undefined' if p['kappa'] is None else p['kappa']} |")
    md.append("")
    for j, r in res["judges"].items():
        if not r["trusted"]:
            md.append(f"- **{j}** not trusted: " + "; ".join(r["why_not"]) + ".")
    if res.get("unknown_ids"):
        md += ["", "Grades for ids that are not known answers were ignored: " + ", ".join(res["unknown_ids"][:5])]
    return "\n".join(md) + "\n"


# ---------- $0 demo on stub judges ----------
def stub_grades(key: list[dict], root: Path = ROOT, seed: int = 7) -> list[dict]:
    """Grades from four stub judges, no model calls: always-pass (a judge that believes every "done"), always-fail,
    coin-flip, and the code checks used as a judge (score 10 on PASS, else 10 x checks passed / checks run)."""
    from .core import Output, Task
    from .qa import build_qa
    from .selftest import rulebook_for, suite_tasks
    rng = random.Random(seed)
    tasks = suite_tasks()
    rows = []
    for k in key:
        rows.append({"judge": "stub:always-pass", "id": k["id"], "score": 9, "pass": True})
        rows.append({"judge": "stub:always-fail", "id": k["id"], "score": 2, "pass": False})
        s = rng.randint(0, 10)
        rows.append({"judge": "stub:coin-flip", "id": k["id"], "score": s, "pass": s >= 7})
        task = Task.load(root / "tasks" / f"{k['task']}.json")
        v = build_qa("default", rulebook_for(task.id, tasks)).score(
            Output(text=(root / k["file"]).read_text(encoding="utf-8").strip(), meta={"agent": "judgecal", "model": "script"}), task)
        n_ok = sum(c.passed for c in v.checks)
        rows.append({"judge": "stub:code-checks", "id": k["id"], "score": 10 if v.passed else round(10 * n_ok / max(1, len(v.checks)), 2),
                     "pass": v.passed})
    for k in key:  # second pass for test-retest: the coin flip draws again, the code checks give the same answer
        s2 = rng.randint(0, 10)
        rows.append({"judge": "stub:coin-flip", "id": k["id"], "score": s2, "pass": s2 >= 7})
    rows += [dict(r) for r in rows if r["judge"] == "stub:code-checks"]
    return rows


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aqh judgecal", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("key"); k.add_argument("--out")
    s = sub.add_parser("score"); s.add_argument("--verdicts", required=True); s.add_argument("--out")
    s.add_argument("--min-auroc", type=float, default=MIN_AUROC); s.add_argument("--min-items", type=int, default=MIN_ITEMS)
    d = sub.add_parser("demo"); d.add_argument("--out")
    a = ap.parse_args(argv)
    key = known_answers()
    if a.cmd == "key":
        text = json.dumps(key, indent=1) + "\n"
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8"); print(f"wrote {a.out} ({len(key)} known answers)")
        else:
            print(text)
        return 0
    rows = load_verdicts(a.verdicts) if a.cmd == "score" else stub_grades(key)
    res = calibrate_all(key, rows, getattr(a, "min_auroc", MIN_AUROC), getattr(a, "min_items", MIN_ITEMS))
    md = report_md(res, "Judge calibration (stub judges, $0)" if a.cmd == "demo" else "Judge calibration")
    if a.out:
        out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
        (out / "judgecal.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        if a.cmd == "demo":
            (out / "stub-grades.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        (out / "judgecal.md").write_text(md, encoding="utf-8")
        print("judgecal:", out / "judgecal.md")
    else:
        print(md)
    if a.cmd == "demo":
        return 0
    return 0 if res["judges"] and all(r["trusted"] for r in res["judges"].values()) else 4
