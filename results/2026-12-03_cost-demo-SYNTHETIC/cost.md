> **SYNTHETIC DEMO.** Two scripted agents return saved answers with made-up token counts and made-up prices. No model was called and nothing here is a measurement; it only shows what `aqh cost` writes.

# Cost per passed task

Prices: demo-prices.json, price date **2026-12-03** (made-up demo prices, not real ones).
Run: 2 agent(s) x 3 task(s) x 3 repeat(s); QA: default (code checks only). Report date 2026-12-03.

**Winner: demo-cheap-flaky. demo-cheap-flaky costs $0.0084 per passed task against $0.0720 for demo-dear-steady (88% less on these runs; 95% range of the cost ratio 0.10-0.20, over 3 shared tasks). It passes less often (5/9 against 9/9), so the saving assumes failed runs are retried or checked.**

| Agent | Model | Runs | Passed | Pass rate 95% CI | Total $ | $ per passed task | $ per pass 95% CI | Dollars from |
|---|---|---|---|---|---|---|---|---|
| demo-cheap-flaky | cheap-model | 9 | 5/9 | 27-81% | $0.0421 | $0.0084 | $0.0070 to $0.0140 | tokens x price file |
| demo-dear-steady | dear-model | 9 | 9/9 | 70-100% | $0.6480 | $0.0720 | $0.0720 to $0.0720 | tokens x price file |

No ERROR rows.

Tokens (OpenTelemetry GenAI attribute names; input includes cached input, output includes reasoning):

| Agent | gen_ai.usage.input_tokens | gen_ai.usage.cache_read.input_tokens | gen_ai.usage.output_tokens | gen_ai.usage.reasoning.output_tokens | Provider-reported $ |
|---|---|---|---|---|---|
| demo-cheap-flaky | 81000 | 54000 | 27000 | 0 | - |
| demo-dear-steady | 81000 | 0 | 27000 | 10800 | - |

Dollars are agent spend only (QA judge spend is separate). The intervals show how far this sample can be trusted: with few tasks they are wide, and a bootstrap over few tasks is rough, so treat them as a floor on the uncertainty, not an exact range.

