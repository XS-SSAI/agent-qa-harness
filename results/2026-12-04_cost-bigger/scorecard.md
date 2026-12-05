# Scorecard

Run folder: 2026-12-04_cost-bigger. Mode: cost-run.

Scoring: aqh-scoring-v5. Passed = PASS / (PASS + FAIL); ERROR rows are left out and listed under 'Rerun needed'. 95% CI = Wilson interval on the pass rate: with few tasks it is wide, so overlapping intervals mean two agents are not shown to differ.

| Agent | city-page-denver | listings-denver | listings-houston | listings-las-vegas | listings-wedding-denver | methodology-page-wedding | Passed | 95% CI | ERROR |
|---|---|---|---|---|---|---|---|---|---|
| ergo | PASS (27/27) | PASS (16/16) | PASS (16/16) | PASS (16/16) | PASS (16/16) | PASS (20/20) | 6/6 | 61-100% | 0 |
| gemini-flash | PASS (27/27) | FAIL (14/16) | FAIL (14/16) | FAIL (15/16) | FAIL (15/16) | PASS (20/20) | 2/6 | 10-70% | 0 |
| or-deepseek-v4-flash | PASS (27/27) | PASS (16/16) | PASS (16/16) | PASS (16/16) | FAIL (15/16) | PASS (20/20) | 5/6 | 44-97% | 0 |
| or-deepseek-v4-pro | PASS (27/27) | PASS (16/16) | PASS (16/16) | PASS (16/16) | PASS (16/16) | PASS (20/20) | 6/6 | 61-100% | 0 |

## Why each FAIL failed

- **gemini-flash / listings-denver**: [grounding] listings_fields_match_source: field(s) differ from source (invented or edited): Somebody People.website; [grounding] listings_selection_rule: 8 skipped record(s) rank above a kept one under the task's rule, for example 'Meta Burger' ranks above 'The Squeaky Bean'
- **gemini-flash / listings-houston**: [grounding] listings_from_source: 1 id(s) not in the source data: ['0df4e90e7-1503-478a-8361-502637430815']; [grounding] listings_selection_rule: 12 skipped record(s) rank above a kept one under the task's rule, for example 'Freshii' ranks above 'Korny Vibes'
- **gemini-flash / listings-las-vegas**: [grounding] listings_selection_rule: 7 skipped record(s) rank above a kept one under the task's rule, for example 'Vegas Vegan Eatery' ranks above 'Prone To Plants'
- **gemini-flash / listings-wedding-denver**: [grounding] listings_selection_rule: 4 skipped record(s) rank above a kept one under the task's rule, for example 'Urban Space Unlimited' ranks above 'Space 2435'
- **or-deepseek-v4-flash / listings-wedding-denver**: [grounding] listings_selection_rule: 6 skipped record(s) rank above a kept one under the task's rule, for example 'Evolution Tattoo Denver' ranks above 'Luna Park Events'
