# Financing instruments and reported disbursement timing: exploratory Cox models
**Independent AI-assisted portfolio research | 23 December 2026**

## Sample and model
Same audited 577 ADB IATI activities, fixed 365-day follow-up. The 24 common-equity activities have no reported positive event in the window; ordinary unpenalized Cox estimates for equity are not reported because of separation. Models restrict to loans and grants; amount-adjusted models restrict to USD, using log2(first positive commitment day amount). M1 is repeated on the common USD sample. M3 adds country and first-commitment-year indicators; M4 adds log2(prior-year real GDP per capita) as a sensitivity, not a causal design. Breslow ties, no intercept; day-zero events retained. Sandwich intervals group by unverified candidate ID prefix. No verified unique project or cash receipt.

| Model | N | Events | Grant vs loan HR (exploratory 95% interval) | Doubling USD amount HR (interval) |
|---|---:|---:|---|---|
| M1_all_loan_grant | 553 | 288 | 0.216 (0.131–0.357) | — |
| M1_USD_same_sample | 530 | 287 | 0.200 (0.121–0.330) | — |
| M2_amount | 530 | 287 | 0.521 (0.292–0.927) | 1.232 (1.148–1.322) |
| M3_country_year | 530 | 287 | 0.568 (0.325–0.991) | 1.301 (1.198–1.413) |
| M4_gdp_sensitivity | 530 | 287 | 0.571 (0.327–0.997) | 1.302 (1.199–1.414) |

## Proportional-hazards sensitivity
An exploratory split at day 90 (not a preregistered test) lets the grant and amount coefficients differ across days 0–90 and 91–365. Risk sets use delayed entry at day 91; the no-interaction split reproduces M3. The joint proxy-cluster Wald screen is descriptive, not confirmatory.

| Contrast | Days 0–90 HR (interval) | Days 91–365 HR (interval) | Late/early HR ratio (interval) |
|---|---|---|---|
| grant_vs_loan | 0.702 (0.161–3.067) | 0.476 (0.253–0.895) | 0.678 (0.137–3.367) |
| doubling_initial_usd | 1.567 (1.362–1.803) | 1.213 (1.104–1.333) | 0.774 (0.660–0.908) |

Joint exploratory Wald statistic: 10.262; nominal p = 0.0059. The split probes only two coefficients and one cut point; a small p-value is not validation of a causal effect. Efron point estimates for M3 are {'grant_vs_loan': 0.567614, 'doubling_initial_usd': 1.30182}.

## Limitations
Retrospective metadata and revised WDI; association only. No verified project clusters; sandwich intervals and Wald screen are exploratory, may understate uncertainty. First-day positive commitments not net exposure. Country/year indicators not causal identification; GDP sensitivity has limited within-country/year variation. No sector model due to ambiguous/sparse labels. No prediction, competing-risk or complete PH validation.
A hazard ratio concerns the instantaneous reported-event rate conditional on remaining event-free, not the probability of receipt or the fraction of commitment disbursed. Calendar follow-up is not assurance of reporting completeness. Do not interpret these estimates as loan performance or use them for project selection.

## Sources and reproducibility
- Asian Development Bank IATI country files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), World Bank WDI. [Audited covariate artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [audited event-time artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436). Both CSV and JSON inputs SHA-256 pinned.
- [statsmodels PHReg documentation](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html). See requirements-cox.txt for tested versions. No institutional endorsement.
