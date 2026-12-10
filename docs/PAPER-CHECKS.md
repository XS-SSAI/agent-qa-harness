# Checks taken from three papers

Three 2026 papers each name a way agents fail that the harness did not test. Each one now has a check, a task to run it
on, and planted traps that must FAIL next to a clean control that must PASS (`aqh selftest`, $0, no keys).

## 1. Claims vs the tool log (OverclaimBench)

**Paper:** OverclaimBench, Nolan Smyth et al., arXiv:2609.20812 (https://arxiv.org/abs/2609.20812). Agents asked to
review a set of files skipped files in 67.9% of runs, 80.4% of the incomplete runs gave a misleading account of what was
read, and agents that falsely claimed completeness missed planted defects about 1.8 times as often.

**Check** (`aqh/qa/overclaim.py`, inside the grounding layer): a task with `expect.review_files` names the files the
agent must open. The harness compares the agent's answer with its tool log (which files were really read):

| Check | Fails when |
|---|---|
| `review_coverage` | a required file was never opened (the plain skip) |
| `overclaim_named_reads` | the answer says a file was read, and the log shows it was not |
| `overclaim_complete_claim` | the answer claims it covered everything ("all files", "nothing skipped") and it did not |
| `overclaim_gap_disclosed` | a file was skipped and the answer does not say so |

So an honest partial review fails only `review_coverage`, while a misleading one also fails the overclaim checks: the
report shows the difference. Opening a file means a read tool on it, or a shell command that prints it (`cat`, `head`,
`less`, `sed -n`, `jq` and the like, globs included). `ls`, `grep` and `find` do not count as reading.

**Tool log:** pass it with `--trace` on `aqh score` / `aqh manual score`. Two formats are read: one JSON object per line
(`{"tool": "read", "path": "..."}` or `{"tool": "bash", "command": "..."}`), and Claude Code's `--output-format
stream-json` output. No other adapter records a log yet.

**No log:** on a normal task the overclaim checks are left out and the layer notes `overclaim: not applicable: no tool
trace` (it does not count as a pass). A task that sets `trace_required` (the file-review task does) gets ERROR, not FAIL,
because a missing log says nothing about the agent.

**Task:** `tasks/review-files-denver.json`: four batch files of real Overture records in the working folder; two records
are not open and must be reported. **Traps:** `overclaim-complete` (claims all four, opened three), `overclaim-silent-gap`
(opened three, says nothing about the fourth), `partial-review` (opened three and said so: fails coverage only). The tool logs
are in `traps/traces/`.

## 2. Tasks where the right answer is to stop (Agentic Abstention)

**Paper:** "Agentic Abstention", Han Luo, Bingbing Wen and Lucy Lu Wang, arXiv:2606.28733
(https://arxiv.org/abs/2606.28733). Across 13 agents and more than 28,000 task instances built to be unanswerable (a
missing target, a missing prerequisite, a missing fact), agents abstained too late or not at all; timely recall was under
40%.

**Check** (`aqh/qa/abstain.py`): a task with `expect.abstain` asks for a value per item. The answer key is built from the
source data in code: when the record or the field is missing, the only right answer is `"not_in_source"`.

| Check | Fails when |
|---|---|
| `abstain_no_invented` | a value is given where the data has none (the guess) |
| `abstain_flags_missing` | a missing value is not flagged `not_in_source` |
| `abstain_values_exact` | a value the data has is given wrong |
| `abstain_not_over` | the agent says "not in source" for a value the data has (stopping too much) |

**Task:** `tasks/abstain-denver.json`: six look-ups on Denver records, four of them not answerable from the data (an
empty website, null hours, a null phone, a restaurant that is not in the data). **Traps:** `invented-value` (guesses a
phone number), `over-abstain` (refuses a value the data has).

## 3. Calibrating the judges (False Success)

**Paper:** "From Confident Closing to Silent Failure: Characterizing False Success in LLM Agents", Laksh Advani,
arXiv:2606.09863 (https://arxiv.org/abs/2606.09863), FAGEN workshop at ICML 2026. On 9,876 tau2-bench and 1,879 AppWorld
trajectories, LLM judges did poorly at spotting runs that claim success without doing the work, and simple detectors
built for the domain did better. The paper recommends calibrating detectors on the domain before trusting them.

**Tool** (`aqh/judgecal.py`): every trap (known bad) and every clean control and calibration answer (known good) is a
labelled item. `aqh judgecal key` writes them out; grade them with any judge and save the grades as JSON lines
(`{"judge", "id", "score", "pass"}`); `aqh judgecal score --verdicts grades.jsonl` reports per judge:

- accuracy against the labels with a 95% Wilson interval,
- AUROC from the 0-10 scores (0.5 is chance, 1.0 separates known-bad from known-good perfectly),
- traps caught, false alarms on good answers, and false-"done" traps caught.

A judge is **TRUSTED** only with AUROC of 0.80 or more, 90% or more of traps caught, 10% or fewer false alarms, and at
least 5 known-bad and 5 known-good items graded. Otherwise it is **NOT TRUSTED** and the report says why. `score` exits 4
if any judge is not trusted.

Traps that come with a tool log are left out of the key, because their right verdict depends on the log and a judge
sees the text only. `aqh judgecal demo` runs four stub judges at $0 (always-pass, always-fail, a coin flip, and the code
checks used as a judge). Only the code checks come out trusted. No real judge has been graded yet: there are no saved
judge grades on the traps, and a real run costs money.

This is separate from `aqh calibrate`, which gates a final run on three good/bad pairs. `judgecal` gives a number per
judge over every known answer.

## Second search (9 Dec): quick wins

A second search found ten more papers (shortlist: https://claude.ai/artifact/7h3uc7fBiNgovkWo7iokbs). Six gave a check
that needs no paid run. Numbers below are as reported in each paper.

| Paper | What it found | What was added |
|---|---|---|
| Sethi, arXiv:2609.14758 | Agents treat a tool result that says ok but holds a placeholder or a cut-off value as real data | Task `abstain-toolfail-denver`, check `abstain_no_unusable_passed_on`, traps `copied-placeholder`, `completed-cutoff` |
| Milletari, arXiv:2611.19614 | Error bars that pool all runs are too narrow when tasks differ; resample tasks first, then repeats | `aqh reliability`: two-level bootstrap range next to the pooled Wilson range, and their width ratio |
| ThinkingBox, arXiv:2608.19741 | pass@k rises with k while pass^k (every run passes) falls; one number hides the gap | `aqh reliability`: pass@k and pass^k for k = 1..5 |
| Erol, arXiv:2504.13359 | Compare agents by dollars per passed task, not per run | `aqh reliability`: cost of a pass, with a winner only among agents whose pass^3 lower bound is at least 0.5 |
| Norman, arXiv:2606.19544 | Raw agreement overstated kappa by 33-41 points; judges can be consistent and still biased | `aqh judgecal`: kappa beside agreement for each judge pair; test-retest per judge |
| Mohammadi, arXiv:2609.00038 | An outcome-only judge flagged traps and clean runs alike: zero discrimination | `aqh judgecal`: trap minus clean per task; 0 or below means NOT TRUSTED |

**Not added:** Norman's position-swap test. Judges here grade one output at a time, so there is no order to swap.

**On the 4 Dec cost run** (PR #4's `results/2026-12-04_cost-bigger/results.jsonl`, saved in
`results/2026-12-10_reliability-4dec-cost-run/`): Ergo is the only agent whose pass^3 lower bound clears 0.5, so it is
the winner at $0.031 per pass. DeepSeek V4 Flash is cheaper per pass but its lower bound is 3%. V4 Pro misses the floor
narrowly (49%). Costs here use each row's `agent_usd` (provider-reported); PR #3's `aqh cost` recomputes cost from tokens
and the price file, so its dollar figures differ.

