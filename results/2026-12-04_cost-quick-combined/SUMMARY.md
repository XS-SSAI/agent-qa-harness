# Token cost quick runs, 4 Dec 2026: four models side by side

Same 4 open tasks, 3 repeats each, code checks only (gate + unconfirmed + grounding), no judge. The first three models
are the first quick run (`results/2026-12-04_cost-quick-openrouter/`); Amazon Ergo 1.0 was added in a second run
the same night (`results/2026-12-04_cost-quick-ergo/`). `results.jsonl` here is both runs' rows, with the one Flash
run that hit the 16,000-token output cap given its upper-bound cost of $0.0050 (as in the first run's
`cost-with-capped-row-estimate.md`). `cost.md` is `aqh cost report` on that file.

## Result

**Still no overall winner.** The two cheapest per passed task are DeepSeek V4 Flash and Gemini 2.5 Flash, and the 95%
range of their cost ratio is 0.00 to 1.05, which reaches 1. Adding Ergo does not change that call.

| Model | Route | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI |
|---|---|---|---|---|---|---|
| DeepSeek V4 Flash | OpenRouter | 4/12 | 14-61% | $0.0127 | $0.0032 | $0.0022 to $0.0083 |
| Gemini 2.5 Flash | Google API | 6/12 | 25-75% | $0.0476 | $0.0079 | $0.0022 to no upper bound |
| DeepSeek V4 Pro | OpenRouter | 9/12 | 47-91% | $0.1592 | $0.0177 | $0.0152 to $0.0211 |
| **Amazon Ergo 1.0** | OpenRouter | **10/12** | 55-95% | $0.3371 | **$0.0337** | $0.0215 to $0.0521 |

**Ergo against the others (paired bootstrap of cost per pass over the 4 shared tasks, 95% range):**

- DeepSeek V4 Pro / Ergo: 0.29 to 0.98. Below 1, so on these runs Pro is cheaper per passed task than Ergo
  (about half the cost) while passing almost as often (9/12 against 10/12; the pass-rate ranges overlap).
- DeepSeek V4 Flash / Ergo: 0.07 to 0.20. Flash is far cheaper per pass, but passes 4/12.
- Gemini 2.5 Flash / Ergo: 0.10 to no upper bound (Gemini passed only 2 of the 4 tasks, so some resamples have no
  pass at all).

With only 4 tasks, read every range as a floor on the uncertainty.

## Ergo details

- **Price check:** the price file ($1 input / $3 output per 1M) gave $0.3371; OpenRouter billed $0.3352 for the same
  12 runs. They agree within 1%, so the listed price holds (unlike DeepSeek V4 Flash, where OpenRouter billed about
  1.7x the file).
- **Tokens:** 68,097 input, 89,223 output, of which 74,016 were reasoning. Most of Ergo's cost is reasoning tokens.
- **Passes:** all 3 on city-page-denver and methodology-page-wedding, 2 of 3 on each listings task.
- **Its 2 failures are made-up data, not ranking slips:** one listings-denver run changed a record's name, address,
  postcode, phone and website from the source; one listings-wedding-denver run included a record id that is not in the
  source data. The cheaper models' listings failures were mostly the ranking rule.
- **No agent errors** in Ergo's 12 runs (no 404s, no output-cap hits).

## Spend tonight

| | $ |
|---|---|
| Ledger after the first run | $0.2316 |
| Ergo run (ledger) | $0.3352 |
| Ledger total | $0.5667 |
| Not logged in the first run (upper bound) | <= $0.035 |
| **Total, upper bound** | **<= $0.60** of the $15 cap |

The Ergo run checked ledger + $0.035 + its worst case ($0.63) against $15 before any call (`../2026-12-04_cost-quick-ergo/spend-checks.json`).

## What would settle a winner

More tasks, not more repeats of these 4: the bootstrap resamples tasks, and 4 is too few. A full run over the 6 tasks
with held-out ones, or a bigger suite, at 3 to 5 repeats would cost roughly $1 to $3 for these four models.
