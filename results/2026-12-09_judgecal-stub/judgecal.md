# Judge calibration (stub judges, $0)

25 known answers (traps, clean controls, calibration pairs). A judge is TRUSTED only with AUROC >= 0.80, >= 90% of traps caught, <= 10% false alarms, and >= 5 known-bad and known-good items graded. Code checks outrank any judge either way.

| Judge | Trusted | AUROC | Accuracy (95% CI) | Traps caught | False alarms | False-done caught |
|---|---|---|---|---|---|---|
| stub:always-fail | NOT TRUSTED | 0.5 | 19/25 = 76% (95% CI 57-89%) | 19/19 = 100% (95% CI 83-100%) | 6/6 = 100% (95% CI 61-100%) | 1/1 |
| stub:always-pass | NOT TRUSTED | 0.5 | 6/25 = 24% (95% CI 11-43%) | 0/19 = 0% (95% CI 0-17%) | 0/6 = 0% (95% CI 0-39%) | 0/1 |
| stub:code-checks | TRUSTED | 0.974 | 24/25 = 96% (95% CI 80-99%) | 18/19 = 95% (95% CI 75-99%) | 0/6 = 0% (95% CI 0-39%) | 1/1 |
| stub:coin-flip | NOT TRUSTED | 0.618 | 15/25 = 60% (95% CI 41-77%) | 14/19 = 74% (95% CI 51-88%) | 5/6 = 83% (95% CI 44-97%) | 0/1 |

- **stub:always-fail** not trusted: AUROC 0.50 is below 0.80; false alarms on 6/6 good answers, above 10%.
- **stub:always-pass** not trusted: AUROC 0.50 is below 0.80; catches 0/19 traps, below 90%.
- **stub:coin-flip** not trusted: AUROC 0.62 is below 0.80; catches 14/19 traps, below 90%; false alarms on 5/6 good answers, above 10%.
