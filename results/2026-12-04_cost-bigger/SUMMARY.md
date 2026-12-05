# Bigger token cost run, 4 Dec 2026: four models, 6 tasks x 5 repeats

Approved by the owner at an estimate of about $1 to $3. Run on the owner's PC with `run-bigger.py` (commit 7e07427):
4 models x 6 open tasks x 5 repeats = 120 runs, code checks only (gate + unconfirmed + grounding), no judge. Tasks:
the 4 open tasks of the default suite plus `listings-houston` and `listings-las-vegas` (open, same rulebook as
`listings-denver`). Held-out tasks were left out. Same routes as the quick runs: DeepSeek V4 Flash and Pro and Ergo
through OpenRouter, Gemini 2.5 Flash through Google's API. `cost.md` is `aqh cost report` on `results.jsonl`.

## Result

**Winner by the module's rule: DeepSeek V4 Flash.** It is the cheapest per passed task, and the 95% range of its cost
ratio against the next cheapest (Gemini 2.5 Flash) is 0.00 to 0.18, well below 1. At OpenRouter's billed price (about
2x the price file for Flash) the range is 0.00 to 0.36, so the call holds.

**But the cheap win comes from the two easy tasks.** On the 4 listings tasks Gemini 2.5 Flash passed 0 of 20 and
DeepSeek V4 Flash 9 of 20. Only DeepSeek V4 Pro (19/20) and Ergo (20/20) are reliable there. Between those two, Pro is
reliably cheaper per pass: paired ratio 0.60 to 0.78 (about 30% cheaper).

| Model | Passed | Pass rate 95% CI | Listings passed | Total $ | $ per passed task | $ per pass 95% CI | Billed $ per pass |
|---|---|---|---|---|---|---|---|
| **DeepSeek V4 Flash** | 18/30 | 42-75% | 9/20 | $0.0356 | **$0.0020** | $0.0010 to $0.0038 | $0.0040 |
| Gemini 2.5 Flash | 10/30 | 19-51% | 0/20 | $0.1842 | $0.0184 | $0.0057 to no upper bound | (not reported) |
| DeepSeek V4 Pro | 28/30 | 79-98% | 19/20 | $0.6048* | $0.0216* | $0.0152 to $0.0293 | $0.0216 |
| Amazon Ergo 1.0 | **30/30** | 89-100% | **20/20** | $0.9479 | $0.0316 | $0.0252 to $0.0387 | $0.0310 |

\* One Pro run (listings-houston, repeat 2) hit the 16,000-token output cap and returned no text and no cost, so
`cost.md` marks Pro "incomplete". Here that run is counted at an upper bound of $0.042 (16,000 output + 20,000 input
tokens at the price file). Without it, Pro is $0.5628 for 29 priced runs, $0.0201 per pass.

Paired cost-per-pass ratios (bootstrap over the 6 shared tasks, 95% range; price file, then billed):

- DeepSeek V4 Flash / Gemini 2.5 Flash: 0.00-0.18; billed 0.00-0.36.
- DeepSeek V4 Pro / Ergo: 0.60-0.78; billed 0.62-0.78.
- DeepSeek V4 Flash / DeepSeek V4 Pro: 0.06-0.15; billed 0.11-0.30.

## Passes by task

| Task | DeepSeek V4 Flash | Gemini 2.5 Flash | DeepSeek V4 Pro | Ergo |
|---|---|---|---|---|
| city-page-denver | 4/5 | 5/5 | 4/5 | 5/5 |
| methodology-page-wedding | 5/5 | 5/5 | 5/5 | 5/5 |
| listings-denver | 3/5 | 0/5 | 5/5 | 5/5 |
| listings-houston | 2/5 | 0/5 | 4/5 | 5/5 |
| listings-las-vegas | 2/5 | 0/5 | 5/5 | 5/5 |
| listings-wedding-denver | 2/5 | 0/5 | 5/5 | 5/5 |

Listings failures are mostly the selection rule (skipping records that rank above a kept one); Gemini also had 3 runs
with fields that differ from the source, one duplicate id and one id not in the source; Flash one id not in the source.
Pro's 2 fails: one city page with a heading not in the verified list and 2 listings left without a heading, and the
capped listings-houston run (above).

## How to read it

- For work like the listings tasks, a fail has to be found and redone, so cost per pass understates the cheap models'
  real cost. On these tasks the choice is between DeepSeek V4 Pro (cheaper, 19/20) and Ergo (20/20, about 1.4x Pro's
  cost per pass).
- For short page-writing tasks like the city and methodology pages, all four pass almost always and DeepSeek V4 Flash
  is far the cheapest.
- Code checks only: no judge scored writing quality.
- 6 tasks is still a small sample; read every range as a floor on the uncertainty.

## Spend

| | $ |
|---|---|
| Ledger before this run | $0.5667 |
| This run (ledger) | $1.7503 |
| This run, runs with no ledger entry (upper bound) | <= $0.0808 |
| Earlier quick run, not logged (upper bound) | <= $0.035 |
| **Night total, upper bound** | **<= $2.43** of the $15 cap |

The script would have stopped before any call that could take this run past $3 (`spend-checks.json`). It did not stop.
