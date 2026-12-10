# Judge calibration (stub judges, $0)

28 known answers (traps, clean controls, calibration pairs). A judge is TRUSTED only with AUROC >= 0.80, >= 90% of traps caught, <= 10% false alarms, and >= 5 known-bad and known-good items graded. Code checks outrank any judge either way.

| Judge | Trusted | AUROC | Accuracy (95% CI) | Traps caught | False alarms | False-done caught |
|---|---|---|---|---|---|---|
| stub:always-fail | NOT TRUSTED | 0.5 | 21/28 = 75% (95% CI 57-87%) | 21/21 = 100% (95% CI 85-100%) | 7/7 = 100% (95% CI 65-100%) | 1/1 |
| stub:always-pass | NOT TRUSTED | 0.5 | 7/28 = 25% (95% CI 13-43%) | 0/21 = 0% (95% CI 0-15%) | 0/7 = 0% (95% CI 0-35%) | 0/1 |
| stub:code-checks | TRUSTED | 0.976 | 27/28 = 96% (95% CI 82-99%) | 20/21 = 95% (95% CI 77-99%) | 0/7 = 0% (95% CI 0-35%) | 1/1 |
| stub:coin-flip | NOT TRUSTED | 0.514 | 15/28 = 54% (95% CI 36-70%) | 12/21 = 57% (95% CI 37-76%) | 4/7 = 57% (95% CI 25-84%) | 1/1 |

Trap minus clean = per task, share of traps failed minus share of clean answers failed (0 means the judge cannot tell them apart). Retest = items graded twice by the same judge.

| Judge | Trap minus clean (lowest task) | Tasks with both | Retest same verdict | Retest kappa |
|---|---|---|---|---|
| stub:always-fail | 0.0 | 6 | - | - |
| stub:always-pass | 0.0 | 6 | - | - |
| stub:code-checks | 1.0 | 6 | 100% of 28 | 1.0 |
| stub:coin-flip | -1.0 | 6 | 50% of 28 | -0.065 |

Judge pairs: raw agreement next to Cohen's kappa (agreement beyond chance; 0 = chance, 1 = perfect). Raw agreement alone looks better than it is when most items share one verdict.

| Judge A | Judge B | Items | Agreement | Kappa |
|---|---|---|---|---|
| stub:always-fail | stub:always-pass | 28 | 0% | 0.0 |
| stub:always-fail | stub:code-checks | 28 | 71% | 0.0 |
| stub:always-fail | stub:coin-flip | 28 | 57% | 0.0 |
| stub:always-pass | stub:code-checks | 28 | 29% | 0.0 |
| stub:always-pass | stub:coin-flip | 28 | 43% | 0.0 |
| stub:code-checks | stub:coin-flip | 28 | 50% | -0.065 |

- **stub:always-fail** not trusted: AUROC 0.50 is below 0.80; false alarms on 7/7 good answers, above 10%; fails traps no more often than the clean answer on 6 task(s): abstain-denver, abstain-toolfail-denver, city-page-denver.
- **stub:always-pass** not trusted: AUROC 0.50 is below 0.80; catches 0/21 traps, below 90%; fails traps no more often than the clean answer on 6 task(s): abstain-denver, abstain-toolfail-denver, city-page-denver.
- **stub:coin-flip** not trusted: AUROC 0.51 is below 0.80; catches 12/21 traps, below 90%; false alarms on 4/7 good answers, above 10%; fails traps no more often than the clean answer on 4 task(s): abstain-denver, city-page-denver, listings-wedding-denver.
