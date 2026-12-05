# Cost per passed task

Prices: prices.json, price date **2026-12-03** (LiteLLM model_prices_and_context_window.json (https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json)).
Run: 4 agent(s) x 6 task(s) x 5 repeat(s); QA: gate+unconfirmed+grounding. Report date 2026-12-04.

**Winner: or-deepseek-v4-flash. or-deepseek-v4-flash costs $0.0020 per passed task against $0.0184 for gemini-flash (89% less on these runs; 95% range of the cost ratio 0.00-0.18, over 6 shared tasks).**

| Agent | Model | Runs | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI | Dollars from |
|---|---|---|---|---|---|---|---|---|
| or-deepseek-v4-flash | deepseek/deepseek-v4-flash | 30 | 18/30 | 42-75% | $0.0356 | $0.0020 | $0.0010 to $0.0038 | tokens x price file |
| gemini-flash | gemini-2.5-flash | 30 | 10/30 | 19-51% | $0.1842 | $0.0184 | $0.0057 to no upper bound | tokens x price file |
| ergo | amazon/ergo-1.0 | 30 | 30/30 | 89-100% | $0.9479 | $0.0316 | $0.0252 to $0.0387 | tokens x price file |
| or-deepseek-v4-pro | deepseek/deepseek-v4-pro | 30 | 28/30 | 79-98% | $0.5628 | incomplete (1 runs with no cost) | $0.0152 to $0.0253 | tokens x price file, unknown |

No ERROR rows.

Tokens (OpenTelemetry GenAI attribute names; input includes cached input, output includes reasoning):

| Agent | gen_ai.usage.input_tokens | gen_ai.usage.cache_read.input_tokens | gen_ai.usage.output_tokens | gen_ai.usage.reasoning.output_tokens | Provider-reported $ |
|---|---|---|---|---|---|
| or-deepseek-v4-flash | 238579 | 137472 | 133315 | 92652 | $0.0725 (30 runs) |
| gemini-flash | 286230 | 0 | 39341 | 0 | - |
| ergo | 286719 | 19328 | 222813 | 180778 | $0.9314 (30 runs) |
| or-deepseek-v4-pro | 224737 | 0 | 240330 | 208659 | $0.5622 (29 runs) |

Dollars are agent spend only (QA judge spend is separate). The intervals show how far this sample can be trusted: with few tasks they are wide, and a bootstrap over few tasks is rough, so treat them as a floor on the uncertainty, not an exact range.

