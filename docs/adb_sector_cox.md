# Sector sensitivity and time-varying associations in ADB disbursement research
**Independent AI-assisted portfolio research | 23 December 2026**

## Design
Re-estimate the fixed-365-day USD loan/grant sample using country/year controls and log2 initial USD commitments. Add coarse analytical DAC-prefix groups: water 140, transport 210, finance 240, energy 231–236, other assigned (including sparse ICT 220), and unassigned. Reference is other assigned. Keep the strict and duplicate-summation classifications separate. Compare a strict complete-label subset with its own baseline. All intervals are exploratory candidate-ID-prefix cluster sandwiches.

| Model | N | Events | Grant vs loan HR (95% interval) | Doubling initial USD HR (interval) |
|---|---:|---:|---|---|
| M3_same_sample | 530 | 287 | 0.568 (0.325–0.991) | 1.301 (1.198–1.413) |
| M5_strict_sector | 530 | 287 | 0.557 (0.316–0.983) | 1.303 (1.196–1.419) |
| M5_duplicate_sensitivity | 530 | 287 | 0.553 (0.313–0.975) | 1.303 (1.197–1.419) |
| classified_only_baseline | 444 | 242 | 0.605 (0.313–1.173) | 1.272 (1.171–1.382) |
| classified_only_sector | 444 | 242 | 0.598 (0.309–1.155) | 1.274 (1.169–1.388) |

## Event-time diagnostics
Raw Breslow Schoenfeld event residuals are independently recomputed from risk sets and checked against statsmodels and the fitted score. Correlations of scaled residuals with ranked event time are descriptive, without residual p-values. Repeat the previously explored day-90 interaction on both sector policies.

| Sector policy | Amount HR 0–90 days | Amount HR 91–365 days | Late/early HR ratio | Joint nominal p | Amount residual rho |
|---|---|---|---|---:|---:|
| M5_strict_sector | 1.568 (1.358–1.810) | 1.215 (1.103–1.338) | 0.775 (0.660–0.910) | 0.0066 | -0.175 |
| M5_duplicate_sensitivity | 1.565 (1.357–1.804) | 1.216 (1.104–1.340) | 0.777 (0.662–0.913) | 0.0074 | -0.156 |

## Interpretation and limitations
Retrospective sector metadata; selected coarse grouping is analytical, not official taxonomy. Duplicates assumed additive only in sensitivity. Unassigned category is heterogeneous; complete-label analysis changes sample. Candidate project groups not fully validated. Residual rank correlations are descriptive, not a full formal PH test. Time split selected in prior exploratory work, not preregistered. No competing risks, verified receipt, forecasting or causal inference.
A hazard ratio describes the relative instantaneous rate of a reported positive event, not the actual share disbursed. These are overlapping sensitivity models, not independent confirmations.

## Provenance
- Asian Development Bank IATI country files, CC BY 3.0 IGO; World Bank WDI. [Sector audit](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51247974468), [covariates](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [lag archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436). All inputs pinned by SHA-256. No institutional endorsement.
- [statsmodels PHReg](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html). Reproduce with requirements-cox.txt and the three archived outputs.
