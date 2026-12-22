# From commitment to first reported disbursement: ADB activity evidence
**Independent AI-assisted portfolio research | 22 December 2026**

## Research question and method
How quickly do published ADB IATI activities show a first positive disbursement after their first positive outgoing commitment? The unit is an IATI activity identifier, potentially a financing instrument rather than a unique project. Use transaction-date, not approval, value or publication date. First positive commitments in 2020–2024 define the cohort; ignore zero and negative amounts as event markers (not as irrelevant financial adjustments). Apply a common data cutoff of 2025-12-31 and an inclusive 365-day follow-up. Exclude activities with a positive payout before the first positive commitment or mixed positive transaction currencies through the cutoff. No amounts are pooled or converted.

## Results
Of 2,039 activities, 577 are in the initial cohort; 577 meet the analysis rules. Status counts: eligible: 577, no_positive_commitment: 63, outside_cohort: 1399.
Within 365 days, 288 activities (49.91%) have a reported positive disbursement. 289 have no reported positive event within that window; of those, 85 have a later reported event by the cutoff and 204 have none by the cutoff.
Among only the activities with an event within 365 days, the median observed gap is 161.5 days. This conditional median is not the median for the entire cohort.

| First commitment year | Eligible activities | By day 30 | By day 90 | By day 180 | By day 365 | Day 365 % |
|---|---:|---:|---:|---:|---:|---:|
| 2020 | 116 | 15 | 33 | 55 | 71 | 61.21 |
| 2021 | 91 | 2 | 9 | 22 | 44 | 48.35 |
| 2022 | 104 | 8 | 13 | 21 | 46 | 44.23 |
| 2023 | 120 | 3 | 16 | 33 | 52 | 43.33 |
| 2024 | 146 | 6 | 20 | 35 | 75 | 51.37 |

## Interpretation and limitations
A reported positive transaction is not proof of cash received, loan effectiveness, project readiness or successful implementation. No reported event does not establish non-disbursement; reporting gaps, revisions, cancellations and rounded reporting dates can affect estimates. Selection by first observed positive commitment does not establish that the full history is available. Positive commitment/disbursement dates are descriptive within an activity, not a verified matched contractual payment schedule. Cohorts differ in instrument, country and project composition; no causal inference, efficiency ranking or statistical generalization is warranted. Fixed-window proportions keep all eligible activities in the denominator; longer observed follow-up varies by cohort and the later-event counts are descriptive only.

## Data and reproducibility
- Asian Development Bank, IATI country activity files, CC BY 3.0 IGO ([license](https://creativecommons.org/licenses/by/3.0/igo/)); [IATI transaction types](https://reference.iatistandard.org/en/iati-standard/203/codelists/transactiontype/).
- [Archived panel](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085), source generation dates 2026-11-24, retrieved 2026-12-22. All twelve raw XML files independently reconciled with SQLite and CSV. Composite source-hash fingerprint: `22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a`.
- Transformations: positive-event screening, fixed-window date differences and aggregation. Not endorsed by ADB. See code and README for reproduction.
