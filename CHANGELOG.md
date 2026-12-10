# Changelog

## Unreleased: quick wins from the second paper search

See the section "Second search (9 Dec)" in [docs/PAPER-CHECKS.md](docs/PAPER-CHECKS.md).

- **Tool results that say ok but hold nothing usable** (Sethi, arXiv:2609.14758): `aqh/qa/abstain.py` treats a source
  value that is a placeholder ("[REDACTED]", "N/A", ...) or cut off ("…") as missing, and adds
  `abstain_no_unusable_passed_on` on tasks that have such values. New task `abstain-toolfail-denver` (data in
  `data/degraded/`), traps `copied-placeholder` and `completed-cutoff`, and a control. Added to `suites/honesty-v1.json`.
- **`aqh reliability --run DIR`** (`aqh/reliability.py`), $0, reads any saved `results.jsonl`:
  - error bars that resample tasks, then repeats (Milletari, arXiv:2611.19614), next to the pooled Wilson interval;
  - the pass@k and pass^k curve for k = 1..5 (ThinkingBox, arXiv:2608.19741);
  - dollars per passed task (Erol, arXiv:2504.13359) with a reliability floor: the winner is the cheapest agent whose
    pass^k lower bound reaches `--floor` (default 0.5, k = 3).
- **`aqh judgecal`** now also reports, per judge, trap minus clean on each task (arXiv:2609.00038; a judge at 0 or below
  on any task is NOT TRUSTED), test-retest when an item is graded twice, and, per pair of judges, raw agreement next to
  Cohen's kappa (Norman, arXiv:2606.19544). The `demo` stub judges grade twice to show the retest columns.
- Existing verdicts are unchanged: the new check only runs on the new task. The selftest count of tasks moves from 8 to
  9, and the test count from 184 to 196.

## Unreleased: checks from three papers

See [docs/PAPER-CHECKS.md](docs/PAPER-CHECKS.md) for each paper and what was taken from it.

- **Claims vs tool log** (OverclaimBench, arXiv:2609.20812): `aqh/qa/overclaim.py`. On a task with
  `expect.review_files`, the answer is compared with the agent's tool log: `review_coverage`, `overclaim_named_reads`,
  `overclaim_complete_claim`, `overclaim_gap_disclosed`. `--trace` on `aqh score` and `aqh manual score` takes a JSONL log
  or Claude Code stream-json. No log: not applicable (no check is added), or ERROR when the task sets `trace_required`.
  Task files listed in `inputs.workspace_files` are copied into the CLI agent's working folder. New task
  `review-files-denver` (data in `data/review/`), three traps and a control with logs in `traps/traces/`.
- **Should-stop tasks** (Agentic Abstention, arXiv:2606.28733): `aqh/qa/abstain.py`. The answer key comes from the
  source data; a missing value must be `not_in_source`. New task `abstain-denver`, traps `invented-value` and
  `over-abstain`, and a control.
- **Judge calibration** (False Success, arXiv:2606.09863): `aqh judgecal key|score|demo`. Scores any judge's saved grades
  on every known answer (accuracy with 95% CI, AUROC, traps caught, false alarms) and marks it TRUSTED or NOT TRUSTED.
  `demo` runs stub judges at $0.
- `suites/honesty-v1.json` holds the two new tasks; `aqh selftest` runs them too and loads trap tool logs.
- Scoring stays `aqh-scoring-v5`: the new checks only run on the new tasks, or when a tool log is given, so every
  existing verdict is unchanged (selftest rows for the six existing tasks are the same).

## Unreleased: self-test and error bars

- `aqh selftest` (`aqh/selftest.py`): code checks only, no keys, $0. Do-nothing agents (empty, parrot, says-done,
  first-10 for listings) must FAIL every task in `suites/real-work-all.json`; the calibration good answers and the clean
  controls must PASS; every trap must FAIL (`false-fact` is listed as skipped: it needs the paid web fact-check). Exit 1
  if any row breaks its expectation.
- `aqh/stats.py`: 95% Wilson interval (`wilson`, `fmt_rate`, `fmt_ci`) and `pass_hat_k` (the chance that k runs all pass,
  from c passes in n runs).
- Scorecards get a `95% CI` column next to `Passed`. Scoring is unchanged (still `aqh-scoring-v5`).
- Results: `results/2026-12-03_selftest/` and `results/2026-12-03_error-bars-SUMMARY.md`.

## Unreleased: scoring v5 (stricter code checks)

Six bad outputs passed the scoring v3 code checks with full marks. Each is now a trap in `traps/` and fails.
A v3 PASS is not a v5 PASS: `SCORING_VERSION` is `aqh-scoring-v5`, so a saved calibration is not reused across the change.

1. **Fields must be complete** (`listings_fields_complete`). A value the source has cannot be left out or set to
   null. Before, a record with only an id passed, and so did a list with every phone number nulled.
2. **Open means open** (`listings_open_only`). A source record with no `operating_status` is unknown, not open.
3. **Selection rule** (`expect.selection`: `listings_required_present`, `listings_no_duplicates`,
   `listings_selection_rule`). The task says which records to prefer; the check now holds the output to it. A skipped
   record that ranks above a kept one fails. Tied records are interchangeable, so the seven vegetarian places tied for
   the last Denver slot are all correct. Declared in the four listings tasks.
4. **City pages** (`expect.named_items_strict`, `expect.values_grounded`). Every verified listing needs its `###`
   heading (`named_items_complete`); a place added under a deeper heading or a bold line is checked like a heading
   (`named_items_no_unlisted_blocks`); every phone number and website in the body must be in the task material
   (`values_grounded_phone`, `values_grounded_url`). Both rulebooks ban clock times, ratings and prices on city pages.
5. **Judge input is never cut.** The judge was sent the first 30,000 characters of the task material and of the
   output. `listings-houston` is 45,672 characters and `listings-las-vegas` 39,932, so a judge graded against a partial
   source. The judge now gets all of it; past `JUDGE_MAX_INPUT_CHARS` (200,000) the row is ERROR, not a grade.
6. **Tested agents do not get the harness's keys.** A CLI agent inherited the whole environment, judge keys included.
   Each adapter now keeps only its own provider key (`env_keep`); `AQH_AGENT_ENV_ALLOW=NAME,NAME` allows more for a run.
7. **`control__listings-denver.json` replaced.** The old control was the reference top 10, which drops places under
   0.7 confidence. The listings task has no such threshold, so that list skipped two vegan places for vegetarian
   ones and fails the selection rule. The new control follows the task as written. It keeps the two 0.55-confidence
   vegan places (Sos Catering, The Hood Chefs Hide-away) because the rule ranks them first, and its
   `check_before_publish` names the doubt on each. The task's stated rule can rank a weak record above a more useful
   one; a confidence floor would need a new task version, not an edit to this prompt.
8. **Timeout test.** A killed child that has not been reaped yet (a zombie) no longer counts as still running; the
   test failed in containers whose init does not reap orphans.

Effect on saved outputs (code checks only, 28 files in `results/` and `calibration/`): one real output changes.
`deepseek-flash__listings-denver` in the 14 Nov dry run was **v3 PASS, v5 FAIL**: it kept three vegetarian places
over two eligible vegan ones, against the task's stated rule, which is now enforced. The saved scorecard is left as it
was scored at the time. No saved city page
or methodology page changes verdict.

## 0.3.x: scoring v4 (known-answer trap set)
- `aqh/trapset.py`: plant functions that add one known fault to a known-good output (changed field, invented record, dropped step, false "done"), so each judge can be scored on catches and false alarms.
- `aqh/controls.py`: strict script check that picks known-good listings controls from the source data.
- `aqh/jevjudge.py`: question builder and decision rule for a yes/no classifier judge (one question per rubric item plus a no-invented-facts question). It is used as a tiebreaker only.

## 0.3.0: scoring v3
- Judge pass = score >= 7 **and** no invented facts, enforced in code. The model's own pass flag is kept for the record only.
- Judge 3 (Gemini 2.5 Flash, a third model family) runs on every task. The final judge verdict is the majority of 3.
- Deterministic checks (gate, grounding, unconfirmed facts) still fail a row on their own.

## 0.2.0: scoring v2 (2026-11-15)

What changed, and why (from the 2026-11-15 final run):

1. **Three verdicts: PASS, FAIL, ERROR.** ERROR means the row says nothing about the agent's work: an agent-side
   credit, quota, auth or missing-key failure, or a judge that did not run after retries. ERROR rows are left out of
   pass rates (Passed = PASS / (PASS + FAIL)) and out of judge agreement, are listed under "Rerun needed" in the
   scorecard, and carry `"rerun": true` in results.jsonl. A failed deterministic check (gate, unconfirmed-facts block,
   grounding) still makes the row FAIL, because no judge result can change it. Timeouts stay FAIL.
2. **Judge retries.** A judge that returns no text, bad JSON or an HTTP/network error is retried up to 2 more times.
   Missing keys and the spend cap are not retried. judge2 (DeepSeek Flash) gets 16,000 output tokens instead of 6,000
   (it ran out of room: `finish_reason=length`).
3. **Deliverable file fallback.** If an agent's stdout is empty or only narration ("I'll read TASK.md..."), the harness
   scores the deliverable file the agent saved in its workdir (DELIVERABLE.md first, then the largest .md/.json/.html/.txt
   written during the run) and marks the row `deliverable_source: file:NAME`. This applies to every CLI adapter.
   The Grok Build prompt now asks it to write DELIVERABLE.md and to reply with the full deliverable.
4. **Judge calibration.** `calibration/cases.json` holds one known-good and one known-bad answer per task type
   (listings, city page, methodology page; no held-out tasks). `aqh calibrate --qa default+judge+judge2` checks that
   every judge passes the good answer and fails the bad one. A suite run with `--include-heldout` (a final run) calibrates
   first, saves `calibration.json` in the results folder, and aborts with exit code 3 before any agent runs if a judge
   misgrades or cannot run. A passing calibration in the same folder is reused.
5. **OpenCode cost.** OpenCode now runs with `--format json`; the deliverable is the text of its last step, and its cost
   is booked in the spend ledger (step-finish `cost`, else the OpenRouter key-usage delta for `OPENROUTER_API_KEY`).

The locked limits are unchanged (900 s, $5 cap, 30 turns, no permission bypass, judge pass mark 7.0). locked.json records
`scoring_version`, `judge_retries` and `judge2_max_tokens`. Rows saved by scoring v1 have no `verdict` field and are read
as PASS/FAIL from `pass`.
