# Baseline candidate covariates for ADB disbursement research
**Independent AI-assisted portfolio research | 23 December 2026**

Reconstructed 577 eligible activities from the audited IATI archive. First-day positive commitments are dated transactions; sum only within the same native currency, with a log amount available only for USD. No FX conversion or later commitments used. Financing type uses the first-day transaction override where present, otherwise the activity default. Sector candidates use DAC vocabulary 1, a single unweighted label or a unique maximum among valid reported shares; ties remain unassigned.

Finance types: {'common_equity': 24, 'standard_grant': 89, 'standard_loan': 464}. Native currencies: {'EUR': 2, 'INR': 17, 'LKR': 2, 'MNT': 1, 'PHP': 3, 'THB': 2, 'USD': 550}. USD amount coverage: 550/577. Sector quality: {'single_label_no_share': 401, 'tied_max_share': 97, 'unique_max_share': 47, 'unrecognized': 32}.

ID-pattern candidate grouping: 444 groups, 102 with multiple activities, maximum 6. This is an unverified grouping proxy, not an official project count or validated clustering unit.

WDI joins use country and the year before the first commitment, without imputation. All six indicators observed for 547 activities; USD and all six observed for 520. Missing counts: {'gdp_per_capita_constant_usd': 0, 'population': 0, 'electricity_access_pct': 0, 'internet_use_pct': 30, 'basic_water_pct': 0, 'basic_sanitation_pct': 0}.

## Limitations and next steps
The ADB classifications are from a later source snapshot and may have changed after commitment; WDI values are revised historical observations, not real-time releases. Earlier reference years reduce temporal overlap, but do not establish information availability at time zero. These are candidate features for retrospective association only, not a validated forecasting dataset. Do not use activity status, completion dates, results, actual disbursement or later commitments as baseline predictors. No model has been fitted; assess sparse groups, collinearity, selection and clustering before estimating associations.

## Sources
- Asian Development Bank, IATI country activity files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/); [finance type](https://reference.iatistandard.org/en/iati-standard/203/codelists/financetype/), [sector vocabulary](https://reference.iatistandard.org/en/iati-standard/203/codelists/sectorvocabulary/).
- World Bank WDI, archived panel; six indicators joined by prior reference year. [WDI archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579).
- [ADB archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085). ADB composite fingerprint: 22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a. WDI panel SHA-256: 685423aa6a174b22704640b1a0e48168197257fed6edd5db7a2dcdbc0337c8e1. No institutional endorsement.
