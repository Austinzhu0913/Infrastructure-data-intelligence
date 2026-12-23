# ADB activity-to-project evidence and sector label audit
**Independent AI-assisted portfolio research | 23 December 2026**

Reconciled archived IATI data and inspected 577 eligible activities. Candidate grouping was not changed. Link evidence counts: {'document_match': 132, 'exact_page': 442, 'no_match': 1, 'page_conflict': 2}. The archived publisher links are internal corroboration only. Three anomalous records were manually checked against official ADB project pages:

- [XM-DAC-46004-53382-002-LN4108](https://www.adb.org/projects/53382-002/main): the official project number and loan number support the activity identifier.
- [XM-DAC-46004-49107-009-LN4113](https://www.adb.org/projects/49107-009/main): the official project number and loan number support the activity identifier.
- [XM-DAC-46004-53192-003-LN4024](https://www.adb.org/projects/53192-003/main): the official project number and loan number support the activity identifier.

The [Greater Mekong Subregion Health Security Project](https://www.adb.org/projects/48118-002/main) is regional; the cross-country candidate group remains intact. No other project pages were independently verified in this audit.

## Sector labeling
The original exact-code screen is preserved. For unique DAC codes with valid shares totaling 100%, sum shares by three-digit prefix and select a unique maximum; ties remain unassigned. Single unweighted labels are retained. Duplicate-code shares can be summed only in a separately labeled sensitivity, assuming entries represent additive shares. This assumption is not verified with the publisher. No financial amounts are allocated.

| Labeling rule | Assigned activities |
|---|---:|
| Strict exact five-digit code | 448 |
| Strict aggregated three-digit prefix | 489 |
| Duplicate aggregation sensitivity, exact code | 480 |
| Duplicate aggregation sensitivity, prefix | 521 |

Sector quality counts: {'duplicate_valid_total': 32, 'single_label': 401, 'unique_codes_valid_total': 144}. The three-digit screen is not a verified official infrastructure taxonomy. Source labels and candidate evidence are retained in the artifact. No fitted model or causal results are produced.

## Sources
- Asian Development Bank IATI country activity files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), [audited archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085).
- [IATI sector element specification](https://reference.iatistandard.org/en/iati-standard/203/activity-standard/iati-activities/iati-activity/sector/): repeated sector elements and within-vocabulary shares totaling 100%.
- [Prior covariate archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456). Composite source fingerprint: 22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a. No institutional endorsement.
