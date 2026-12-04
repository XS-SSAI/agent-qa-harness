# Cost per passed task

Prices: prices.json, price date **2026-12-03** (LiteLLM model_prices_and_context_window.json (https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json)).
Run: 1 agent(s) x 4 task(s) x 3 repeat(s); QA: gate+unconfirmed+grounding. Report date 2026-12-04.

**Only one agent ran, so there is nothing to compare.**

| Agent | Model | Runs | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI | Dollars from |
|---|---|---|---|---|---|---|---|---|
| ergo | amazon/ergo-1.0 | 12 | 10/12 | 55-95% | $0.3371 | $0.0337 | $0.0215 to $0.0521 | tokens x price file |

No ERROR rows.

Tokens (OpenTelemetry GenAI attribute names; input includes cached input, output includes reasoning):

| Agent | gen_ai.usage.input_tokens | gen_ai.usage.cache_read.input_tokens | gen_ai.usage.output_tokens | gen_ai.usage.reasoning.output_tokens | Provider-reported $ |
|---|---|---|---|---|---|
| ergo | 68097 | 2240 | 89223 | 74016 | $0.3352 (12 runs) |

Dollars are agent spend only (QA judge spend is separate). The intervals show how far this sample can be trusted: with few tasks they are wide, and a bootstrap over few tasks is rough, so treat them as a floor on the uncertainty, not an exact range.

