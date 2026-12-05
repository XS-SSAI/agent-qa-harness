# Scorecard

Run folder: 2026-12-04_cost-quick-openrouter. Mode: cost-run.

Scoring: aqh-scoring-v5. Passed = PASS / (PASS + FAIL); ERROR rows are left out and listed under 'Rerun needed'. 95% CI = Wilson interval on the pass rate: with few tasks it is wide, so overlapping intervals mean two agents are not shown to differ.

| Agent | city-page-denver | listings-denver | listings-wedding-denver | methodology-page-wedding | Passed | 95% CI | ERROR |
|---|---|---|---|---|---|---|---|
| gemini-flash | PASS (27/27) | FAIL (14/16) | FAIL (15/16) | PASS (20/20) | 2/4 | 15-85% | 0 |
| or-deepseek-v4-flash | FAIL (26/27) | FAIL (15/16) | PASS (16/16) | PASS (20/20) | 2/4 | 15-85% | 0 |
| or-deepseek-v4-pro | PASS (27/27) | PASS (16/16) | PASS (16/16) | FAIL (19/20) | 3/4 | 30-95% | 0 |

## Why each FAIL failed

- **gemini-flash / listings-denver**: [grounding] listings_fields_match_source: field(s) differ from source (invented or edited): Somebody People.website; [grounding] listings_selection_rule: 1 skipped record(s) rank above a kept one under the task's rule, for example 'Sweetgreen' ranks above 'Somebody People'
- **gemini-flash / listings-wedding-denver**: [grounding] listings_selection_rule: 4 skipped record(s) rank above a kept one under the task's rule, for example 'Urban Space Unlimited' ranks above 'Space 2435'
- **or-deepseek-v4-flash / city-page-denver**: [grounding] named_items_allowed: headings not in the verified list (invented?): Vegan restaurants in Denver
- **or-deepseek-v4-flash / listings-denver**: [grounding] listings_selection_rule: 1 skipped record(s) rank above a kept one under the task's rule, for example 'Sweetgreen' ranks above "City O' City"
- **or-deepseek-v4-pro / methodology-page-wedding**: [gate] reader_check_line: missing "Human-reader check:" line
