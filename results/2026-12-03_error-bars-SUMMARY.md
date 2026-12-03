# Error bars on the 15 Nov results, 3 Dec 2026

The 15 Nov rescore (`2026-11-15_scoring-v3-rescore-SUMMARY.md`) reported plain pass counts. Here are the same numbers
with 95% Wilson intervals (`aqh/stats.py`). No agent or judge was rerun; these are the scoring v3 totals, both runs
pooled (9 tasks x 2 runs = 18 rows per agent).

| Agent | PASS / scored | 95% CI |
|---|---|---|
| Cursor CLI | 15/18 = 83% | 61-94% |
| Claude Code | 13/18 = 72% | 49-88% |
| Codex CLI | 12/18 = 67% | 44-84% |
| GitHub Copilot CLI | 11/18 = 61% | 39-80% |
| Grok Build CLI | 11/18 = 61% | 39-80% |

| Measure | Value | 95% CI |
|---|---|---|
| Same verdict in run 1 and run 2 (same agent and task) | 29/45 = 64% | 50-77% |
| Best judge pair agreement (MiMo vs Gemini 2.5 Flash) | 64/90 = 71% | 61-79% |

## What this means

- **The ranking is not settled.** Every agent's interval overlaps every other's, so 18 rows per agent cannot show that
  Cursor is better than Grok. Telling a 10-point gap apart at this pass rate needs about 150 rows per agent.
- **The judges are below the bar with confidence.** Even the top of the best pair's interval (79%) is under the 80%
  agreement bar, so more rows alone will not get them there. They need validation against human labels.
- **Agents are not repeatable yet.** About one task in three changed verdict between two runs of the same agent, which
  is why the trust ladder asks for pass^3 and why `aqh/stats.py` also has `pass_hat_k` (the chance that k runs all pass).
