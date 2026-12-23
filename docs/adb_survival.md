# Time to first reported disbursement: survival analysis of ADB activities
**Independent AI-assisted portfolio research | 23 December 2026**

## Method
Kaplan–Meier estimates the probability of remaining without a reported positive event, S(t) = product of (1 − events / risk set). Events precede censoring on the same day. We report 1 − S(t) and restricted mean event-free days (area under S up to the horizon). Administrative censoring is at the earlier of the common 2025-12-31 cutoff or the analysis horizon. An event exactly on that date is included. Same eligibility as the prior fixed-window study. No extrapolation beyond observed support.

All 577 eligible activities have at least 365 days of calendar follow-up. The 365-day KM estimate equals the prior observed proportion: 49.91%. The median is not reached within 365 days. The restricted mean event-free duration through day 365 is 259.89 days.
Extending the pooled curve to 730 days gives a KM estimated median of 369 days and a day-730 cumulative reported-event estimate of 60.60%. 179 activities remain at risk immediately before day 730. The 2020–2023 cohort sensitivity (all with 730 calendar days) contains 431 activities and has a day-730 estimate of 58.47%. This is a different cohort, not a causal adjustment.

| Horizon (days) | Pooled KM event % | At risk before day | Events by day | Censored before day | Restricted mean event-free days |
|---:|---:|---:|---:|---:|---:|---:|
| 30 | 5.89 | 544 | 34 | 0 | 29.09 |
| 90 | 15.77 | 487 | 91 | 0 | 82.26 |
| 180 | 28.77 | 414 | 166 | 0 | 152.21 |
| 365 | 49.91 | 291 | 288 | 0 | 259.89 |
| 730 | 60.60 | 179 | 342 | 56 | 418.50 |

## Interpretation
The conditional median among observed first-year events from the previous brief is not the KM median for the cohort. Administrative follow-up is not evidence of complete reporting. After 365 days, calendar follow-up differs by cohort; the pooled curve assumes noninformative censoring, which may fail if event timing varies by year. Earlier-cohort sensitivity changes the population. Cancellation and other competing events are unmodeled. Activity IDs may refer to related instruments, not independent projects. No confidence intervals or significance tests are reported; no causal, performance or cash-receipt claim.

## Sources and reproducibility
- Asian Development Bank, IATI country files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/). [Audited archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085).
- [Kaplan–Meier methodology](https://pmc.ncbi.nlm.nih.gov/articles/PMC8478547/). Source fingerprint: `22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a`. All twelve XML files reconciled by prior pipeline before fitting. No institutional endorsement.
