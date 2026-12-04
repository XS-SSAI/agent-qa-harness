# Token cost quick run, 4 Dec 2026

Paid quick-mode run of the token-cost module (PR #3 branch, commit a4bf4dd). Three cheap models were each run on the
4 open tasks of the default suite, 3 times per task: 12 runs per model, 36 runs in all. Only the code checks were
used (gate + unconfirmed + grounding), with no judge. The hard spending limit was $15, checked before each model.

## Result

**No winner can be named yet.** The cheapest model per passed task is DeepSeek V4 Flash (via OpenRouter), but the
95% range of its cost ratio against the next cheapest (Gemini 2.5 Flash) is 0.00 to 1.05. That range reaches 1, so
by the module's rule there are not enough runs to call a winner.

| Model | Route | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI |
|---|---|---|---|---|---|---|
| DeepSeek V4 Flash | OpenRouter | 4/12 | 14-61% | $0.0127 | **$0.0032** | $0.0022 to $0.0083 |
| Gemini 2.5 Flash | Google API (README preset `gemini-flash`) | 6/12 | 25-75% | $0.0476 | $0.0079 | $0.0022 to no upper bound |
| DeepSeek V4 Pro | OpenRouter | 9/12 | 47-91% | $0.1592 | $0.0177 | $0.0152 to $0.0211 |

- **Prices:** `prices/prices.json`, price date **2026-12-03** (LiteLLM's price list), 1 day old at run time.
- **Error bars:** pass rate uses a 95% Wilson interval. Dollars per passed task uses a 95% bootstrap that resamples
  whole tasks. With only 4 tasks, read both as a floor on the uncertainty.
- **Which file to read:** the table comes from `cost-with-capped-row-estimate.md`. `cost.md` is the module's
  unedited report. It marks DeepSeek V4 Flash as "incomplete" because one run hit the 16,000-token output limit and
  returned no text and no cost (see below). The estimate file gives that run an upper-bound cost of $0.0050 so all
  three models can be compared. Everything else is the same.
- **At OpenRouter's billed price:** the price file lists DeepSeek V4 Flash on OpenRouter at $0.09/$0.18 per 1M
  tokens. OpenRouter's own `usage.cost` came to $0.0130 for the 11 priced runs, against $0.0077 from the price file,
  so it billed about 1.7x the file. At the billed price, Flash is about $0.0045 per passed task. That is still the
  cheapest, and the conclusion does not change. For DeepSeek V4 Pro, billed and file prices agree ($0.1632 against
  $0.1592).
- **Pass rate:** DeepSeek V4 Pro passes most often. The cheaper models fail mostly on the listings tasks (they skip
  a record that ranks above one they kept, under the task's rule). Read the low cost per passed task together with
  the lower pass rate.

## Spend

| | $ |
|---|---|
| Spend log (`aqh spend`): OpenRouter as billed by OpenRouter + Gemini at preset price | $0.2316 |
| Not logged: the Flash run that hit the output limit (upper bound) | <= $0.005 |
| Not logged: one call in flight when the first process was stopped by a time limit (upper bound, Pro) | <= $0.03 |
| **Total, upper bound** | **<= $0.27** |

OpenRouter's own usage count for the key was $0.21 for the week, which caps the OpenRouter part. The $15 limit was
never close: see `spend-checks.json` and `spend-checks-gemini.json`. Each check is the amount spent before a model plus
that model's worst case, where every run uses the full 16,000 output tokens.

## Deviations from a plain `aqh cost run`

1. **OpenRouter models.** The README suggests `deepseek-pro,gemini-flash`. Those presets call DeepSeek and Google
   directly. To prefer cheap OpenRouter models, `run-openrouter.py` adds OpenRouter presets at runtime (no repo code
   changed) and runs the module's own `run_one`/`save` per model, with a spend check between models. DeepSeek V4 Flash
   was added as a third, cheaper model.
2. **Gemini on its own API.** `google/gemini-2.5-flash` is no longer on OpenRouter ("no provider serves this
   model"). All 12 of its calls got a 404 and cost $0. Those rows were moved to
   `excluded-gemini-openrouter-404.jsonl` (account id removed). Gemini 2.5 Flash was then run with the README's own
   `gemini-flash` preset (Google API) using `run-gemini-direct.py`. That preset tried one task first, then the other 3.
3. **Resumed once.** The first process hit a 10-minute time limit after 17 rows. The script was changed to skip
   finished rows and restarted. No row was run twice.

## Harness issues found (for PR #3)

- **Agent errors are graded FAIL, not ERROR.** The HTTP 404 and the "returned no text (finish_reason=length)" error
  were both recorded as FAIL, but the README says ERROR rows are left out. The ERROR regex in `aqh/runner.py` only
  matches auth and limit messages. A dead model id would count as 12 failed runs.
- **Calls that raise are not logged.** `llm_api.chat` records spend only after a successful reply. A billed call
  that hits the output limit raises first, so its spend never reaches the log, and the $ cap undercounts.
- **The OpenRouter DeepSeek V4 Flash price is about 1.7x low** in `prices/prices.json` compared with what OpenRouter
  billed on this run.
- **The quick run is small:** 4 open tasks x 3 repeats. To have a chance of naming a winner, add tasks (`--suite` or
  `--task`) or use full mode with more repeats. Another run of this size would cost under $0.30.

## Files

`results.jsonl` (one row per run, with OTel token usage), `cost.md`/`cost.json` (module report),
`cost-with-capped-row-estimate.md`, `scorecard.md`/`.csv` and `REVIEW.md` (written by the harness; the scorecard grid
shows the latest repeat per task), `outputs/`, `spend-checks*.json`, and the two run scripts.
