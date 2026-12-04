# Scorecard

Run folder: 2026-12-04_cost-quick-ergo. Mode: cost-run.

Scoring: aqh-scoring-v5. Passed = PASS / (PASS + FAIL); ERROR rows are left out and listed under 'Rerun needed'. 95% CI = Wilson interval on the pass rate: with few tasks it is wide, so overlapping intervals mean two agents are not shown to differ.

| Agent | city-page-denver | listings-denver | listings-wedding-denver | methodology-page-wedding | Passed | 95% CI | ERROR |
|---|---|---|---|---|---|---|---|
| ergo | PASS (27/27) | FAIL (15/16) | PASS (16/16) | PASS (20/20) | 3/4 | 30-95% | 0 |

## Why each FAIL failed

- **ergo / listings-denver**: [grounding] listings_fields_match_source: field(s) differ from source (invented or edited): City O' City.name, City O' City.address, City O' City.postcode, City O' City.phone, City O' City.website
