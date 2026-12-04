# Cost per passed task

Prices: prices.json, price date **2026-12-03** (LiteLLM model_prices_and_context_window.json (https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json)).
Run: 3 agent(s) x 4 task(s) x 3 repeat(s); QA: gate+unconfirmed+grounding. Report date 2026-12-04.

**Not enough runs to call a winner: the 95% range still reaches 1 (same cost per pass). gemini-flash costs $0.0079 per passed task against $0.0177 for or-deepseek-v4-pro (55% less on these runs; 95% range of the cost ratio 0.11-inf, over 4 shared tasks). It passes less often (6/12 against 9/12), so the saving assumes failed runs are retried or checked. Add tasks or repeats and run again.**

| Agent | Model | Runs | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI | Dollars from |
|---|---|---|---|---|---|---|---|---|
| gemini-flash | gemini-2.5-flash | 12 | 6/12 | 25-75% | $0.0476 | $0.0079 | $0.0022 to no upper bound | tokens x price file |
| or-deepseek-v4-pro | deepseek/deepseek-v4-pro | 12 | 9/12 | 47-91% | $0.1592 | $0.0177 | $0.0152 to $0.0211 | tokens x price file |
| or-deepseek-v4-flash | deepseek/deepseek-v4-flash | 12 | 4/12 | 14-61% | $0.0077 | incomplete (1 runs with no cost) | $0.0005 to $0.0083 | tokens x price file, unknown |

No ERROR rows.

Tokens (OpenTelemetry GenAI attribute names; input includes cached input, output includes reasoning):

| Agent | gen_ai.usage.input_tokens | gen_ai.usage.cache_read.input_tokens | gen_ai.usage.output_tokens | gen_ai.usage.reasoning.output_tokens | Provider-reported $ |
|---|---|---|---|---|---|
| gemini-flash | 67725 | 28564 | 14006 | 0 | - |
| or-deepseek-v4-pro | 57854 | 27648 | 84352 | 72255 | $0.1632 (12 runs) |
| or-deepseek-v4-flash | 56157 | 16640 | 21250 | 9913 | $0.0130 (11 runs) |

Dollars are agent spend only (QA judge spend is separate). The intervals show how far this sample can be trusted: with few tasks they are wide, and a bootstrap over few tasks is rough, so treat them as a floor on the uncertainty, not an exact range.

