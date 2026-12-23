# From Commitment to First Reported Disbursement: Financing Instruments, Scale and Timing in Asian Development Bank Activities

**Working paper v0.1 | 23 December 2026**

Independent, AI-assisted portfolio research. Exploratory, not peer reviewed; not an ADB or World Bank publication. Prepared for human review before external submission or attribution of authorship.

## Abstract

Development finance commitments are not the same as transfers of resources. This study examines time to first reported positive disbursement in Asian Development Bank (ADB) activities across 12 selected Asian economies. From 2,039 published International Aid Transparency Initiative (IATI) activities, we identify 577 with a first observed positive commitment in 2020–2024 and at least 365 calendar days of follow-up. At day 365, 288 activities (49.91%) have a positive reported event. Extending observation to 730 days yields a Kaplan–Meier estimate of 60.60% and a median of 369 days, subject to censoring assumptions. In 530 USD-denominated loan and grant activities, adjusting for financing instrument, country, commitment year and broad sector, the hazard ratio per doubling of the first-day positive commitment is 1.303 (1.196–1.419). A previously explored time split suggests a stronger association before day 91. Financing instrument contrasts are sensitive to sample composition. Results concern reported events, not independently verified receipt, portfolio performance or causal effects. The contribution is an auditable public-data workflow and an exploratory analysis of reported financing timing.

**Keywords:** development finance; IATI; disbursement; survival analysis; multilateral development banks; reproducibility.

## 1. Introduction

Development finance institutions must manage the conversion of commitments into financing flows alongside safeguards, procurement, implementation capacity and fiduciary controls. A commitment can precede the availability of funds by a substantial interval. Aggregate annual commitments and disbursements cannot reveal the waiting time of a given financing activity: a disbursement this year may relate to a commitment made years earlier. Measuring an activity-level event time is one way to complement aggregate monitoring, provided that the unit, date and reporting limitations are explicit.

This paper asks three descriptive questions. First, how frequently do activities show their first positive reported disbursement within a common follow-up window? Second, how are financing instrument and first-day commitment size associated with event timing after adjustment for observed composition? Third, do these associations change with elapsed time and alternative sector classification? The paper does not identify a causal effect of project size or financing instrument. The sample contains policy-based and other financing activities as well as infrastructure-related activities; it is not an infrastructure-only sample.

## 2. Institutional context and related research

ADB's [public-sector project cycle](https://www.adb.org/what-we-do/public-sector-financing/project-cycle) distinguishes approval, signing, effectiveness and implementation; readiness measures can include advance procurement preparation. Its [Loan Disbursement Handbook (2022)](https://www.adb.org/documents/loan-disbursement-handbook) describes withdrawal procedures for investment financing and separate arrangements for policy-based financing. These distinctions suggest that operational milestones and financing modality may affect when a positive transaction appears, but an IATI record alone does not establish the completion of those milestones.

Espinoza and Presbitero (2022) study delays in public investment projects using World Bank project-report information, relating implementation timing to preparation and country conditions. Their outcome is project implementation delay, not first reported disbursement. The present study therefore complements rather than replicates that work. Differences by size could reflect readiness, modality, the scheduling of large operations, administrative attention, or reporting conventions. Grant–loan contrasts may reflect different program purposes and transaction practices. These mechanisms are plausible interpretations, not tested mediators; none can be separated with the available covariates.

Statistical methods draw on Kaplan and Meier (1958) for censored event-time data and Cox (1972) for regression on the hazard. Grambsch and Therneau (1994) motivate checking time-varying associations through residual diagnostics. Our residual correlations and single time split are intentionally narrower than their formal testing framework. The related-work discussion is selective, not a systematic review or a claim of novelty over the full literature.

## 3. Data and analytical sample

The original source consists of ADB-published IATI 2.03 country files distributed by the official IATI Bulk Data Service. The 12 economies are Bangladesh, Cambodia, India, Indonesia, Lao PDR, Mongolia, Nepal, Pakistan, Philippines, Sri Lanka, Thailand and Viet Nam. This purposive set aligns with the repository's WDI panel; neither all ADB members nor all funding instruments and regional files are covered. Source files were generated on 24 November 2026 and retrieved on 22 December 2026. The files describe reported ordinary capital resources and/or Asian Development Fund operations, subject to the publisher's coverage.

The archival ingestion checks publisher identity, country codes, unique activity IDs, source hashes, native currencies, dates and signed amounts. Independent reconciliation rereads the twelve source XML files to verify 2,039 activity rows, 90,696 selected commitment/disbursement transactions and 157 annual country/type/currency groups against the database and CSV. This establishes internal consistency, not the accuracy of the publisher's financial statements. Nonselected transaction types are not treated as cash flows of either selected measure.

The statistical unit is the IATI activity identifier, potentially an individual financing instrument. Time zero is the earliest observed positive type-2 outgoing commitment on its transaction date. The event is the first positive type-3 disbursement in the same activity, rather than the first row labeled as a disbursement. Zero and negative transactions remain in the source ledger but do not trigger the event. This is a screening definition: it does not reconstruct a verified payment schedule, loan approval date, effective date or actual receipt. Positive events preceding time zero or mixed positive transaction currencies through the cutoff would cause exclusions. The calendar cutoff is 31 December 2025; first commitments must fall in 2020–2024. All included activities have at least 365 days of calendar follow-up.

| Sample step | Activities |
|---|---:|
| Full archived activity file set | 2,039 |
| No positive commitment by cutoff | 63 |
| First positive commitment outside 2020–2024 | 1,399 |
| Eligible event-time cohort | 577 |
| Loan/grant model sample | 553 |
| Common USD loan/grant model sample | 530 |
| Strict sector-assigned USD loan/grant subset | 444 |

Table 1. Sample construction. The last three rows are nested analysis samples, not additional exclusions to subtract from every preceding row.

By the common cutoff, 567 eligible activities contain zero disbursement entries and 17 contain negative ones. Ignoring signed amounts would misclassify event times. Financing type is the first-day transaction-level classification where present or the activity default otherwise. Initial amount is the sum of positive commitments on the first date, within one currency only; it is not a lifetime commitment, balance, or project cost. The log-base-2 amount is constructed only for USD observations.

| Financing instrument | Activities | Events by day 365 | Event proportion |
|---|---:|---:|---:|
| Common Equity | 24 | 0 | 0.00% |
| Standard Grant | 89 | 16 | 17.98% |
| Standard Loan | 464 | 272 | 58.62% |

Table 2. Reported financing types, fixed window.

Six World Bank WDI indicators were joined by country and prior reference year. 547 activities have all six, and 520 have both complete WDI fields and USD amounts. The model uses prior-year real GDP per capita only as a sensitivity. WDI values are revised observations retrieved after the events, not contemporaneous release vintages. Financing and sector labels likewise come from a retrospective publisher snapshot; calendar alignment alone does not establish availability at time zero.

The identifier-pattern proxy yields 444 candidate project groups. Archived links corroborate 442 activity identifiers directly and 132 by document path. Three anomalous records and one regional group were checked against official project pages; most links were not independently verified. Dependence across candidate groups remains unknown. DAC sector data assign 448 strict five-digit labels and 489 strict dominant three-digit prefixes. Summing repeated codes only as a sensitivity increases prefix coverage to 521. Ties remain unassigned. No financing amounts are attributed to individual sector labels.

## 4. Statistical approach

Let T denote the elapsed days from first positive commitment to first positive reported disbursement. The principal descriptive estimand is the share with an observed event by each fixed horizon, using all eligible activities as the denominator. In the extended analysis the observed duration is the minimum of event time, administrative follow-up and the chosen horizon; the event indicator includes events exactly on the censoring date. At tied dates events are processed before censoring. The product-limit estimate of event-free survival is S(t) = product over event times of (1 − d/n), where d is the count of first events and n is the preceding risk set. The cumulative event estimate is 1 − S(t). Restricted mean event-free days (RMST) is the area under S through the chosen horizon. The median is the first time S reaches or falls below 0.5, if reached within support.

The pooled 730-day curve requires an assumption that censoring is noninformative for the event process. Because the 2024 cohort has shorter calendar observation and cohort event rates differ, this assumption is especially consequential. A 2020–2023 sensitivity restricts to activities with 730 calendar days of observation; it changes the population and is not a causal correction. No confidence bands are reported for KM estimates, since instrument dependence and completeness of reporting are unresolved.

For regression we restrict to a common 365-day window and fit the Cox model h(t | X) = h0(t) exp(Xβ), using Breslow handling of tied event times. Model M1 compares grants with loans; M1 is repeated on the common USD sample before M2 adds log2 initial USD amount. M3 adds country and commitment-year indicators; M4 adds prior-year log2 GDP per capita as a sensitivity. M5 adds the strict broad sector indicators, with other assigned sectors as reference and an explicit unassigned category. Categories are analytical groups: water 140, transport 210, finance 240, energy 231–236, other assigned including sparse ICT, and unassigned. Each included sector group must have at least five events and five non-events. The common sample is retained across M3 and both M5 policies. Complete-label models are compared with their own reduced-sample baseline.

Common equity activities are retained in descriptive statistics but excluded from ordinary unpenalized Cox estimation because no event is observed within 365 days for that group. Non-USD activities are omitted from amount-adjusted models rather than converted. The coefficients describe conditional associations in a selected population. Hazard ratios are not ratios of probabilities or amounts disbursed. Sandwich standard errors are calculated using the candidate project-prefix grouping, and normal-approximation 95% intervals are exploratory because the grouping and cross-group independence have not been fully validated.

Proportional hazards is evaluated narrowly: raw Breslow Schoenfeld residuals are recomputed from risk-set means and reconciled with software residuals and the fitted score. Rank correlations between scaled residuals and event time are descriptive. The previously explored day-90 split permits separate instrument and amount coefficients for days 0–90 and 91–365, with other coefficients held constant. Delayed entry at day 91 and split-model likelihood equivalence checks preserve risk sets. This is not a preregistered test, a comprehensive global PH test, or an independent confirmation. Rank, information-matrix, covariance, fitted-score and input-identity checks are implemented in the analysis code.

## 5. Results

### 5.1 Fixed-window event timing

| Commitment cohort | Activities | Day 30 | Day 90 | Day 180 | Day 365 | Day 365 share |
|---|---:|---:|---:|---:|---:|---:|
| 2020 | 116 | 15 | 33 | 55 | 71 | 61.21% |
| 2021 | 91 | 2 | 9 | 22 | 44 | 48.35% |
| 2022 | 104 | 8 | 13 | 21 | 46 | 44.23% |
| 2023 | 120 | 3 | 16 | 33 | 52 | 43.33% |
| 2024 | 146 | 6 | 20 | 35 | 75 | 51.37% |

Table 3. Cumulative observed events. Calendar cohort differences may reflect composition, reporting and operations; no adjustment for these differences is made in this table.

Of 577 activities, 288 have an event within one year. Among the 289 remaining activities, 85 show a later event by the common cutoff and 204 show none by that date. The 161.5-day median among observed first-year events excludes all remaining activities. It must not be confused with the cohort-level median.

### 5.2 Survival analysis

![Exact Kaplan–Meier cumulative event curve and risk counts](../assets/adb_survival.svg)

Figure 1. Pooled cumulative reported-event curve to 730 days. The risk count is immediately before the displayed day. No confidence band; the extended curve depends on censoring assumptions. Source: archived ADB activity files, author-independent AI-assisted analysis.

| Day | Cumulative KM event % | At risk before day | Observed events by day | Censored before day | RMST (days) |
|---:|---:|---:|---:|---:|---:|
| 30 | 5.89 | 544 | 34 | 0 | 29.09 |
| 90 | 15.77 | 487 | 91 | 0 | 82.26 |
| 180 | 28.77 | 414 | 166 | 0 | 152.21 |
| 365 | 49.91 | 291 | 288 | 0 | 259.89 |
| 730 | 60.60 | 179 | 342 | 56 | 418.50 |

Table 4. Pooled product-limit analysis. Through day 365 no administrative censoring precedes the common horizon, so the estimate equals the fixed-window proportion.

The one-year median is not reached and restricted mean event-free time is 259.89 days. The extended estimate at day 730 is 60.60%, with a median of 369 days. The earlier cohort contains 431 activities and has a day-730 event estimate of 58.47%; its median is 390 days. Similar direction across these analyses should not be mistaken for proof that pooled censoring is noninformative.

### 5.3 Financing instrument, amount and sector

| Specification | N | Events | Grant vs loan HR (95% interval) | Doubling initial USD HR (95% interval) |
|---|---:|---:|---|---|
| M1 all loan/grant | 553 | 288 | 0.216 (0.131–0.357) | — |
| M1 common USD | 530 | 287 | 0.200 (0.121–0.330) | — |
| M2 amount | 530 | 287 | 0.521 (0.292–0.927) | 1.232 (1.148–1.322) |
| M3 country/year | 530 | 287 | 0.568 (0.325–0.991) | 1.301 (1.198–1.413) |
| M4 GDP sensitivity | 530 | 287 | 0.571 (0.327–0.997) | 1.302 (1.199–1.414) |
| M5 strict sector | 530 | 287 | 0.557 (0.316–0.983) | 1.303 (1.196–1.419) |
| M5 duplicate sensitivity | 530 | 287 | 0.553 (0.313–0.975) | 1.303 (1.197–1.419) |
| Complete-label baseline | 444 | 242 | 0.605 (0.313–1.173) | 1.272 (1.171–1.382) |
| Complete-label sector | 444 | 242 | 0.598 (0.309–1.155) | 1.274 (1.169–1.388) |

Table 5. Overlapping exploratory models, not independent replications. All intervals use the candidate-project grouping; these are not confirmatory inferences.

The grant contrast moves toward one when amount is included. This is compatible with differences in size composition and the conditional nature of the hazard ratio, not evidence of causal mediation. The strict sector model yields an amount HR of 1.303; the duplicate-code alternative and complete-label analysis yield similar positive point estimates. The complete-label grant interval includes one. Excluding unassigned sectors changes the population and therefore cannot by itself establish why the grant estimate changes. The GDP sensitivity adds little change to amount and instrument estimates but has a wide GDP interval and a larger standardized design condition number; the macroeconomic association is poorly isolated from country/year indicators.

### 5.4 Time-varying associations

| Sector policy | Amount HR days 0–90 | Amount HR days 91–365 | Late/early ratio | Joint nominal p | Scaled residual rho |
|---|---|---|---|---:|---:|
| M5_strict_sector | 1.568 (1.358–1.810) | 1.215 (1.103–1.338) | 0.775 (0.660–0.910) | 0.0066 | -0.175 |
| M5_duplicate_sensitivity | 1.565 (1.357–1.804) | 1.216 (1.104–1.340) | 0.777 (0.662–0.913) | 0.0074 | -0.156 |

Table 6. Previously explored split and descriptive residual correlation. Joint screen includes grant and amount interactions.

In the strict sector model the amount HR is 1.568 before day 91 and 1.215 thereafter. All 287 event residuals reconcile with direct risk-set calculations. A negative rank correlation and similar split estimates under both sector policies suggest that a constant coefficient may obscure timing differences. A nominal p-value from the reused exploratory split is not confirmatory evidence. Other coefficients may also vary with time; the current model holds them constant.

## 6. Discussion and implications

The analytical contribution is the separation of event timing from annual aggregate flows and the explicit treatment of unobserved first events. A monitoring system could use fixed cohort windows, transparent denominators and source-vintage checks to identify records for manual review. In particular, apparently delayed activities should be reconciled with financing agreements, effectiveness dates, withdrawal procedures, implementation status and reporting revisions before any operational judgement. An absence of a positive reported transaction may reflect administrative or reporting processes rather than inactivity.

The positive size association is relatively stable across the selected specifications, whereas the grant contrast is more sensitive to sample definition. Neither result establishes that changing the financing amount or instrument would accelerate disbursement. Larger activities may have different eligibility conditions, modality or readiness, and nonproportional hazards mean a constant HR is at most a summary. The exploratory early/late pattern provides a question for future operational research, not a basis for selecting larger projects or penalizing smaller ones.

For MDB portfolio monitoring, the next empirical steps are to reconcile activities with independently verified instrument/project identifiers and actual financial ledgers, obtain contemporaneous project readiness and contractual dates, model cancellation and other competing events, and predefine validation in another cohort or institution. Cross-MDB comparison would require harmonized transaction definitions, coverage, reference dates and native-currency treatment. Existing World Bank project API amount fields in the repository are not the same estimand as ADB IATI transactions and are not pooled here.

## 7. Limitations

The sample is purposive and conditioned on a reported positive commitment; incomplete earlier transaction history could alter the identified origin. Coverage and reporting lag vary, and a positive IATI event need not correspond to borrower cash receipt. Same-day reported values and revised transaction dates may hide underlying timing. The common calendar cutoff controls observation opportunities, not reporting completeness. Cancellation, restructuring and competing events are not modeled. Administrative censoring beyond one year may be informative in the pooled sample.

Financing types and sector weights may have changed after commitment. Revised WDI indicators do not provide point-in-time information. Initial positive USD commitments are not net financing exposures, and the currency and equity restrictions alter external validity. Coarse sector groups and the additive duplicate-code sensitivity are analytic choices; unassigned categories can contain heterogeneous operations. Candidate project grouping is corroborated but not verified comprehensively, and related projects can remain dependent. Robust intervals do not eliminate omitted-variable bias or guarantee valid inference in this setting. No full global proportional-hazards test, predictive validation, multiplicity adjustment, competing-risk analysis or external financial reconciliation has been completed. The analysis is exploratory and all sensitivity models reuse overlapping observations.

## 8. Conclusion

In the selected 577-activity cohort, about half of activities show a reported positive disbursement within a year. Extending the follow-up yields a longer estimated event-time median than the conditional first-year median. Among USD loan and grant activities, initial commitment size is positively associated with the reported-event hazard across the sector specifications; the exploratory split suggests a stronger early association. The results motivate validation against operational and financial records rather than a causal claim about the efficiency of ADB financing. Public-data provenance, explicit estimands, and reproducibility are the main deliverables of this working paper.

## References

- Asian Development Bank (2022). [Loan Disbursement Handbook 2022](https://www.adb.org/documents/loan-disbursement-handbook).
- Asian Development Bank. [Public Sector Financing: Project Cycle](https://www.adb.org/what-we-do/public-sector-financing/project-cycle).
- Asian Development Bank. [ADB Data Library](https://data.adb.org/about); [IATI publisher organisation file](https://data.adb.org/dataset/asian-development-bank-organisation-file). Country files distributed by [IATI Bulk Data Service](https://bulk-data.iatistandard.org/), CC BY 3.0 IGO.
- Cox, D. R. (1972). Regression models and life-tables. *Journal of the Royal Statistical Society: Series B*, 34(2), 187–220. [doi:10.1111/j.2517-6161.1972.tb00899.x](https://doi.org/10.1111/j.2517-6161.1972.tb00899.x).
- Espinoza, R., & Presbitero, A. F. (2022). Delays in public investment projects. *International Economics*, 172, 297–310. [doi:10.1016/j.inteco.2021.10.002](https://doi.org/10.1016/j.inteco.2021.10.002).
- Grambsch, P. M., & Therneau, T. M. (1994). Proportional hazards tests and diagnostics based on weighted residuals. *Biometrika*, 81(3), 515–526. [doi:10.1093/biomet/81.3.515](https://doi.org/10.1093/biomet/81.3.515).
- IATI. [Transaction Type codelist, 2.03](https://reference.iatistandard.org/en/iati-standard/203/codelists/transactiontype/) and [sector element](https://reference.iatistandard.org/en/iati-standard/203/activity-standard/iati-activities/iati-activity/sector/).
- Kaplan, E. L., & Meier, P. (1958). Nonparametric estimation from incomplete observations. *Journal of the American Statistical Association*, 53(282), 457–481. [doi:10.1080/01621459.1958.10501452](https://doi.org/10.1080/01621459.1958.10501452).
- World Bank. [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/).
- statsmodels. [PHReg reference](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html), tested version 0.14.6.

## Appendix A. Reproducibility and research lineage

Original source files and detailed intermediate CSVs are retained in the linked workflow artifacts, subject to the repository's retention policy. Download and preserve them locally for exact replication. The normalized ADB fingerprint and pinned WDI vintage are:

- ADB composite source SHA-256: `22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a`
- WDI panel SHA-256: `685423aa6a174b22704640b1a0e48168197257fed6edd5db7a2dcdbc0337c8e1`

| Stage | Source / output |
|---|---|
| ADB original XML and ledger | [Archived panel](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085/artifacts/17552041550) |
| WDI original panel | [Archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579) |
| Event-time screening | [Method](adb_disbursement_lag.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436/artifacts/17555010627) |
| Survival analysis | [Method](adb_survival.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51230166117/artifacts/17620192069) |
| Candidate covariates | [Method](adb_covariates.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456/artifacts/17623776979) |
| Project and sector audit | [Method](adb_project_sector_audit.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51247974468/artifacts/17625389843) |
| Exploratory Cox | [Method](adb_cox.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51244223114/artifacts/17625816045) |
| Sector-adjusted Cox | [Method](adb_sector_cox.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51250680463/artifacts/17628766304) |

To reproduce the published manuscript from versioned aggregate results, run from the repository root:

```bash
python working_paper.py --check
```

To regenerate, use `python working_paper.py`. This verifies lineage and key counts across six aggregate result files and renders their tables and numerical statements. It does not refit the models; upstream workflow logs document actual estimation. The model workflows use Python 3.11 and requirements-cox.txt. For full reconstruction use the original archives and commands in each linked methods brief; exact archive reproduction depends on retention. Aggregate inputs to this manuscript:

| Input JSON | SHA-256 |
|---|---|
| [adb_disbursement_lag.json](../results/2026-12-22/adb_disbursement_lag.json) | `7a0aaa12540280ec2ef82b8af5f153497165671f2099066934e1388553459409` |
| [adb_survival.json](../results/2026-12-23/adb_survival.json) | `844f9c66118fcafbc70eae25bc5e16f043e05f41585710c1821cc95c30b90643` |
| [adb_covariates.json](../results/2026-12-23/adb_covariates.json) | `d91ce8420ef7d4b1609b1825955413c04bb94f6764a136a42fc8944f77dfadfa` |
| [adb_project_sector_audit.json](../results/2026-12-23/adb_project_sector_audit.json) | `dc0e96d6ee25c2c34a703da665c2a4a161b1deb402d717ac3c47bb0260e97ef1` |
| [adb_cox.json](../results/2026-12-23/adb_cox.json) | `7731b83092587e07e083ab64c4d2b28a59034720109a32cef00213be767cec83` |
| [adb_sector_cox.json](../results/2026-12-23/adb_sector_cox.json) | `573a5e9e270ff52b7327015505d363cdc11dc66353a2a83d6968f34614e91bf5` |

**Disclosure:** The manuscript and supporting code were assembled with AI assistance from public-source data and verified workflow outputs. Human review of interpretation, source accuracy and individual contribution is required before external academic submission. No peer review, external publication, institutional affiliation, endorsement or new empirical estimation is asserted.
