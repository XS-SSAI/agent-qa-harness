# Reliability report

Source: `results/2026-12-04_cost-bigger/results.jsonl` on branch `claude/project-thread-xdwi7q` (PR #4). ERROR rows left out: 0.

**Winner: ergo, $0.0310 per passed task among agents whose pass^3 lower bound is at least 0.50. or-deepseek-v4-flash is cheaper per pass ($0.0040) but its pass^3 lower bound is 3%, below the floor.**

## Error bars by task, and cost-of-pass

Pooled = one Wilson interval over every run. By task = two-level bootstrap (2000 draws): tasks first, then repeats inside each task. Repeats of one task are not independent, so the by-task range is the one to trust. Floor bound = the stricter of the bootstrap lower bound on pass^3 and the pooled Wilson lower bound to the power 3. Cost-of-pass = mean $ per run / pass rate, from the `agent_usd` recorded on each row (runs with no recorded cost are left out of the mean).

| Agent | Tasks x repeats | Passed | Pooled 95% | By task 95% | Width ratio | pass^3 | pass^3 95% | Floor bound | $ per run | Cost-of-pass |
|---|---|---|---|---|---|---|---|---|---|---|
| ergo | 6 x 5+ | 30/30 | 89-100% | 100-100% | - | 100% | 100-100% | 70% | $0.0310 | $0.0310 |
| gemini-flash | 6 x 5+ | 10/30 | 19-51% | 0-67% | 2.08x | 33% | 0-67% | 0% | $0.0061 | $0.0184 |
| or-deepseek-v4-flash | 6 x 5+ | 18/30 | 42-75% | 37-83% | 1.41x | 25% | 3-67% | 3% | $0.0024 | $0.0040 |
| or-deepseek-v4-pro | 6 x 5+ | 28/30 | 79-98% | 80-100% | 1.03x | 80% | 53-100% | 49% | $0.0194 (29/30 runs priced) | $0.0208 |

Eligible to win (floor bound >= 0.50): ergo.

## pass@k and pass^k curve

pass@k: at least one of k runs passes. pass^k: all k pass. Mean over tasks (unbiased estimators). A wide gap between the two lines means the agent can do the task but not every time.

| Agent | k=1 | k=2 | k=3 | k=4 | k=5 |
|---|---|---|---|---|---|
| ergo | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% |
| gemini-flash | 33% / 33% | 33% / 33% | 33% / 33% | 33% / 33% | 33% / 33% |
| or-deepseek-v4-flash | 60% / 60% | 83% / 37% | 95% / 25% | 100% / 20% | 100% / 17% |
| or-deepseek-v4-pro | 93% / 93% | 100% / 87% | 100% / 80% | 100% / 73% | 100% / 67% |

Cells are pass@k / pass^k.
