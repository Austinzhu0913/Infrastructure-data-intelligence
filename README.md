# Infrastructure Data Intelligence

**Portfolio research edition | 22 December 2026** · Independent research prototype

[![Offline tests](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions) 

![Executive dashboard: verified World Bank WDI observations and estimated infrastructure service gaps](assets/dashboard.svg)

[Read the economic research brief](docs/research_brief.md) · [Verified results](results/2026-12-22/) · [Reproduce the project](#reproduce)

## Infrastructure Project Finance and Investment Analysis

**Independent infrastructure investment research and project finance analytics prototype.**
This standalone, synthetic 100 MW solar SPV links construction funding and annual operations to three financial
statements, debt service, taxes, distributions and DCF valuation. It uses no MDB project observations.
All terms and thresholds are illustrative. No actual investment, approval or advice is represented.

| Base case, nominal USD million | Result |
|---|---:|
| Investment excluding opening reserve | 83.281 |
| Project IRR / NPV at 8% | 9.717% / 11.356 |
| Sponsor IRR / NPV at 11.5% | 11.400% / −0.271 |
| Minimum DSCR / LLCR at commissioning | 1.095× / 1.662× |

**Screening conclusion — requires restructuring.** The 2040 replacement locks dividends under the 1.25× test.
Base payments remain funded. Combined stress produces the first payment gap in 2032. Compare 15 named cases
and a 25-point tariff and construction cost grid before interpreting the positive project NPV.

[Investment memo](docs/project_finance_investment_memo.md) · [Learning guide](docs/project_finance_learning_guide.md) · [Model and formulas](docs/project_finance.md) · [Versioned tables](results/2026-12-30/)

![Solar SPV annual performance, financing, stress tests and sensitivity matrices](assets/project_finance_dashboard.svg)

Run from the repository root using fresh output paths. The first command is offline and standard-library only.
The optional Excel generator builds an editable formula model. Use local LibreOffice for the verification switch.

```bash
python project_finance.py --output outputs/project_finance/base
python -m pip install -r requirements-finance-excel.txt
python project_finance_excel.py --output outputs/project_finance/Infrastructure_Project_Finance_Model.xlsx --verify
```

Select a case in Summary C5. Annual periods can hide intra-year liquidity risks.
After a missed obligation, future schedules are conditional and sponsor valuation is withheld.

## World Bank live project intelligence

[Latest verified brief](results/2026-12-24/wb_live_brief.md) · [Source checks and lifecycle rules](docs/wb_live.md) · [Snapshot inventory](results/2026-12-24/wb_live_inventory.json)

Track approvals, status and reported financing across a fixed 2025–2027 cohort using the World Bank v3 endpoint. Each query ends on the current UTC date or the end of 2027, whichever comes first. The historical 2020–2024 research series remains separate. The first collection creates a baseline. Subsequent collections accumulate verified ZIPs in the same local store.

```bash
python wb_live.py collect --store outputs/wb-recent
python wb_live.py report outputs/wb-recent/wb-v1-*.zip --output outputs/live-report
python wb_live.py query outputs/live-report --recent
python wb_live.py query outputs/live-report --event amount_changed
```

Choose a fresh report directory for each update. The Markdown brief separates recent reported approvals from newly observed records. The JSON history preserves sources, stage warnings, gaps, reappearances and individual USD fields. An absence cannot establish cancellation.

## Search development finance records

[Catalog guide and archived inputs](docs/mdb_catalog.md) · [Roadmap](ROADMAP.md) · [Development guide](AGENTS.md)

Search World Bank projects and Asian Development Bank IATI activities locally by ISO3, year, ID, title or financing measure. Inspect individual source fields, signed transactions and review flags. The catalog keeps counts separate by institution and date basis. It can also accept a rights-declared local AIIB envelope. Synthetic AIIB examples require a separate catalog.

After generating the expanded World Bank and ADB panel directories documented below, run the following commands from the repository root. Use a fresh output directory for each build.

```bash
python mdb_catalog.py build --wb outputs/mdb_expanded --adb outputs/adb_panel --output outputs/catalog
python mdb_catalog.py search outputs/catalog --iso3 IND --year 2022 --counts
python mdb_catalog.py search outputs/catalog --institution WB --flagged --limit 5
```

For World Bank and AIIB records the year selects approvals. For ADB it selects reported transactions. The [catalog guide](docs/mdb_catalog.md) includes an offline example and a reproducible archive check.

## Featured working paper

**[From Commitment to First Reported Disbursement: Financing Instruments, Scale and Timing in Asian Development Bank Activities](docs/working-paper.md)**

*Working paper v0.2 · 23 December 2026 · Independent research · Not peer reviewed*

A transaction-level study using 12 archived ADB IATI country files, 2,039 activities, 90,696 commitment/disbursement records, and a 577-activity first-commitment cohort (2020–2024). Includes fixed-horizon event rates, Kaplan–Meier survival and RMST, Cox regression, sector and sample sensitivity, and exploratory time-varying associations. The manuscript integrates six versioned result files, six tables, a survival curve, literature and institutional context, limitations and a reproducibility appendix. It is not an ADB publication and makes no causal or cash-receipt claim.

[Read the working paper (PDF)](docs/working-paper.pdf) · [Markdown](docs/working-paper.md) · [Research output files](results/2026-12-23/) · [Survival analysis](docs/adb_survival.md) · [Sector-adjusted regression](docs/adb_sector_cox.md)

Reproduce the manuscript: `python working_paper.py --check`. This verifies cross-study lineage and regenerates the manuscript from committed aggregate outputs; model refitting is documented in the individual research workflows. To render the searchable PDF, install `requirements-paper.txt` and run `python render_working_paper.py`. The PDF workflow checks the generated file against the committed edition. Review and applicable authorship/disclosure requirements remain necessary before external academic submission.

## Development finance and infrastructure research

![Development finance dashboard: 2019 WDI baseline and 2020–2024 World Bank project cohort](assets/mdb_wdi_dashboard.svg)

[Read the development finance research brief](docs/mdb_wdi_research_brief.md) · [Audited country-comparison JSON](results/2026-12-22/mdb_wdi_summary.json)

Compare pre-cohort infrastructure service coverage with subsequent project counts and separately labeled API amount fields, preserving empty query results and sector-label limitations. The dashboard and brief are generated from the two fixed archived snapshots; CI verifies checked-in assets against regenerated files. To reproduce, download and extract the [WDI archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579) and [expanded project archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51018337962), then run `python mdb_wdi_dashboard.py --wdi archive/wdi --mdb archive/mdb`. See the brief for scope and source attribution. Artifact retention applies. No causal or funding-adequacy claim is made.

## Research highlights

- **99.72% data coverage:** 1,077 valid observations across 12 Asian economies, six indicators and 15 years.
- **Rate versus scale:** Nepal has the largest relative electricity access gap in the 2022 sample, while Pakistan has the largest estimated population gap.
- **Matched-country progress:** between 2010 and 2022, the mean electricity access rate rose 20.23 percentage points across 12 matched economies; internet use rose 52.47 points across 11. These are unweighted country means, not population-weighted rates.
- **AI evaluation:** both zero-shot classification and the keyword baseline achieved 10/10 on a small convenience sample. The generative extraction pilot rejected 11 unsupported candidate fields, underscoring the need for human review.

## Geographic analysis | 2022

| Electricity access gap | Internet use gap |
|---|---|
| ![Electricity map](assets/EG_ELC_ACCS_ZS.svg) | ![Internet use map](assets/IT_NET_USER_ZS.svg) |
| **Basic drinking water gap** | **Basic sanitation gap** |
| ![Drinking water map](assets/SH_H2O_BASW_ZS.svg) | ![Sanitation map](assets/SH_STA_BASS_ZS.svg) |

These four maps are the original outputs of the verified live workflow, preserved with an [asset manifest](assets/manifest.json). Click a map for the full-size SVG. Gray represents missing data. Estimates are descriptive, not capital requirements.

## System architecture

![Architecture: WDI pipeline, GIS and separate AI feasibility track](assets/architecture.svg)

---

An independent, open-source research prototype for infrastructure economics and development finance. The project builds a country-year panel from the World Bank's World Development Indicators (WDI), quantifies service-access gaps, and makes data limitations visible.

**Research question:** Where do gaps in basic infrastructure services persist across selected Asian economies, and what evidence is available for further development-finance analysis?

## Scope (v1.0 portfolio edition)

- 12 selected economies: Bangladesh, Cambodia, India, Indonesia, Lao PDR, Mongolia, Nepal, Pakistan, Philippines, Sri Lanka, Thailand and Viet Nam. This is an illustrative sample, not the full AIIB membership.
- Annual observations, 2010–2024 by default; common comparison year 2022.
- Six WDI indicators: electricity access (EG.ELC.ACCS.ZS), internet use (IT.NET.USER.ZS), at least basic drinking water (SH.H2O.BASW.ZS), at least basic sanitation (SH.STA.BASS.ZS), population (SP.POP.TOTL), GDP per capita in constant US dollars (NY.GDP.PCAP.KD).
- Expected panel: 12 × 15 × 6 = 1,080 country-year-indicator keys. A live run on 22 December 2026 retrieved 1,077 valid observations (99.72%); 3 internet-use observations were missing.

## Data and AI processing flow

```text
World Bank WDI API (JSON, source 2)
  -> paginated acquisition with retries
  -> schema and key validation, range checks
  -> complete country-year-indicator grid (no silent imputation)
  -> SQLite + ingestion provenance
  -> CSV panel, coverage report, access-gap report
  -> ISO3 spatial join -> GeoJSON, SVG maps and comparison summary
Public project objectives -> AI triage -> evidence-linked review candidates
```

## Reproduce

Python 3.10+. Data ingestion and GIS modules use the standard library only. Internet access is required to fetch WDI and the Natural Earth boundaries; no API key. AI modules require PyTorch and Transformers (see below).

```bash
python -m unittest -v
python pipeline.py --start 2010 --end 2024 --year 2022
python pipeline.py --report-only --year 2022
python geospatial.py
python analysis_brief.py --panel outputs/panel.csv
```

To reproduce the archived dashboard and maps from the original downloaded [workflow artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579), unzip it into a directory and run `python portfolio_assets.py --artifact <directory> --output assets`. The archived script validates the exact snapshot before rendering; later WDI vintages may differ.

Generated files:

| File | Purpose |
|---|---|
| data/infrastructure.sqlite | Normalized observations, indicator dictionary, ingestion-run metadata |
| outputs/panel.csv | Full observation grid with value, status and provenance |
| outputs/coverage.csv | Coverage and missingness by indicator |
| outputs/access_gaps.csv | Fixed-year access rates and approximate populations without access |
| outputs/maps/*.svg | Four country-level choropleths with missing-data legend |
| outputs/maps/access_gaps.geojson | 48 country-indicator geographic records |
| outputs/maps/summary.json | Coverage, sample totals, highest gap, and boundary provenance |
| outputs/ai/ | AI sector triage predictions and demonstration evaluation |
| outputs/generative/ | Candidate structured extractions and literal-evidence validation |

The database is refreshed by primary key (country, year, indicator), after all requested series have been fetched. Each observation retains its source update date when supplied and UTC retrieval timestamp. A refresh replaces current values rather than preserving historical vintages.

## World Bank project-finance pilot

The separate `mdb_projects.py` module adds project-level financing intelligence for Bangladesh, India and Pakistan (calendar approval years 2020–2024 by default). It covers **all sectors**, active/closed projects attributable to a single selected country, not only infrastructure. API-reported commitment fields at retrieval are grouped by approval year (see reconciliation caveats below); they are not historical annual approvals, disbursements, project costs, total co-financing or capital requirements. Do not sum total, IBRD and IDA columns together. Regional/multi-country records are excluded and counted in the quality report.

Source: World Bank, [Projects & Operations data catalog](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations), licensed CC BY 4.0 as listed in the catalog; [dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets). Data transformations: country-code mapping, date/status filtering, USD-million to USD conversion, project-ID uniqueness checks and country/year aggregation. The `curr_*_commitment` field convention is described in [World Bank API client documentation](https://m-muecke.github.io/worldbank/reference/wb_project.html). This independent research is not endorsed by the World Bank.

```bash
python -m unittest -v test_mdb_projects
python mdb_projects.py --output outputs/mdb
```

The pipeline fetches bounded, paginated queries ordered by project ID; refuses incomplete pages, inconsistent totals, duplicates and invalid amounts; preserves null rather than zero; logs exclusions; and creates a separate SQLite database, project and country-year CSVs, and quality/provenance JSON. Country/year summaries include only observed groups, not an imputed complete grid. Sector source fields are retained as raw JSON where returned; no sector-specific funding allocation is attempted. CSV source text receives formula-injection protection. The live run uploads generated artifacts rather than committing raw project records. As-of commitment amounts and API responses can change; the output hash identifies normalized rows, not a historical vintage guarantee. The expanded screen, WDI dashboard and local catalog extend this pilot. See the [roadmap](ROADMAP.md) for the remaining validation work.

### World Bank Snapshot & Change Intelligence

[Capture, compare and restore World Bank snapshots](docs/wb_snapshots.md) · [Roadmap](ROADMAP.md)

Seal a completed project extract into a read-only, versioned ZIP before refreshing the working database. The example checks a snapshot against itself. To track changes, substitute a later comparable ZIP for the second argument and use a fresh report directory.

```bash
snapshot=$(python wb_snapshots.py seal outputs/mdb --store outputs/wb-history)
python wb_snapshots.py verify "$snapshot"
python wb_snapshots.py compare "$snapshot" "$snapshot" --output outputs/wb-replay
python -m unittest -v test_wb_snapshots
```

The JSON and CSV reports distinguish reported new approvals, first observations, disappearances, coverage gaps, missing fields, status transitions and revisions to each USD field. Country-level coverage changes suppress project membership alerts for that country. A disappearance cannot establish cancellation. Rebuilt catalogs retain the World Bank project status.

### Commitment reconciliation: read before using financing totals

The `curr_*_commitment` names are source field labels, not independent proof of contemporaneous net commitments. An audit of the 22 December 2026 pilot archive identified 22 of 159 projects with nonzero total-minus-IBRD-minus-IDA field differences (signed sum USD 2,197,175,309). The aggregate of the API total field is USD 45,907,706,269, not a verified net World Bank lending exposure. No unexplained residual is labeled co-financing.

Four deliberately selected projects match original approval amounts in official World Bank releases, which establishes a limited unit/scale cross-check, not same-date net commitments. For Bangladesh EDGE (P161086), the API reports USD 295m, also its original approval. A later public restructuring paper documents USD 175m cancellation, a USD 120m project budget and a separately reported USD 146.64m net IDA commitment. These are distinct measures and dates. The audit preserves source values and flags them for review rather than substituting a different measure.

```bash
python -m unittest -v test_mdb_reconcile
python mdb_reconcile.py --artifact world-bank-projects-pilot.zip
```

Use the original [pilot artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50998356334/artifacts/17521673422) (retention applies). The independent read-only audit compares SQLite, both CSVs, embedded metadata, counts, sums and normalized-row SHA-256; it generates `outputs/mdb_reconciliation.json` with project-level field differences and [dated reference evidence](examples/mdb_reference_checks.json). Internal reconciliation does not establish external accuracy, current net commitments or the cause of field differences. Do not use the API totals as comparable lending exposure or estimated infrastructure financing without further reconciliation. Sector amount allocation and comparable net-exposure analysis remain deferred; expanded project counts and API-field summaries are separately labeled below.

### Typed financing-basis ledger

The independent `mdb_finance_basis.py` module converts the reconciled pilot snapshot into a separate long-form SQLite observation ledger. It retains three API fields per project (including null values) and the selected documentary reference observations, without replacing any original value. The six basis labels distinguish API total, IBRD and IDA fields from original approval, later net IDA commitment and later project budget. Source URLs, retrieval timestamps, reference dates and date precision are retained separately; financial effective dates remain unknown, rather than treating the API retrieval or document date as a verified effective date.

```bash
python -m unittest -v test_mdb_finance_basis
python mdb_finance_basis.py --artifact world-bank-projects-pilot.zip --output outputs/finance_basis
```

Use the same archived pilot artifact referenced above. This produces `finance_basis.sqlite`, `financing_observations.csv` and `finance_basis_report.json`. The supported `summarize` function permits only one API basis and one retrieval snapshot at a time, retains missing counts, and rejects documentary or mixed-basis totals. These controls are application-level; arbitrary SQL can still bypass the aggregation policy. The three API fields overlap; never add their totals. Documentary observations are selected evidence rather than a representative sample and are not verified same-date net exposures. This schema is a basis-preserving pilot, not a completed cross-MDB accounting harmonization. No new primary source records or inferred co-financing are introduced.

### Expanded country and sector coverage

The three-country pilot remains the strict default. An explicit extended query requests the same 12 economies as WDI, for the 2020–2024 approval cohort. The opt-in empty-country policy preserves country-level query counts and exclusions even when a country has no eligible records; it does not establish that actual financing is zero. The sector outputs cover only countries with eligible project rows. The separate sector screen uses selected exact labels from the [World Bank sector taxonomy](https://projects.worldbank.org/en/projects-operations/project-sector): energy, transport, water/sanitation/waste (including irrigation), and ICT infrastructure. It preserves source labels and distinguishes missing, unrecognized, no selected-label match, and positive match. A positive match denotes a relevant sector tag, not necessarily physical asset investment. A negative match does not prove a project is outside infrastructure. No project-title inference or amount allocation is used; multi-sector counts overlap.

```bash
python mdb_projects.py --countries BD KH IN ID LA MN NP PK PH LK TH VN --allow-empty-country --output outputs/mdb_expanded
python mdb_sector_coverage.py --source outputs/mdb_expanded --output outputs/mdb_sector
```

The sector database and CSV reports are separate from the financing ledger. They include project classifications, unique source labels, project-group memberships and country counts. The input is reconciled before classification. No sector financing totals are calculated because source labels alone provide no defensible allocation weights. Current API amount fields remain subject to the financing reconciliation caveats above. Historical three-country audit workflows continue to use their original archived snapshot.

## AIIB authorized-data import (synthetic verification only)

The [AIIB official project list](https://www.aiib.org/en/projects/list/index.html) and detail pages expose project-level approval metadata. The [website copyright notice](https://www.aiib.org/en/general/copyright/index.html) restricts use and redistribution; no applicable open redistribution permission for the complete project dataset has been established. Consult the [AIIB public information contact](https://www.aiib.org/en/contact/index.html) before publishing any derived project data. This repository contains original import code and fictional test records only, not AIIB project data.

```bash
python -m unittest -v test_aiib_projects
python aiib_projects.py --input examples/aiib_synthetic.json --output outputs/aiib_synthetic
```

The input JSON envelope requires a dataset kind, timezone-aware retrieval timestamp, rights basis, evidence reference and project records. For authorized local inputs, the operator must independently establish permission before supplying data; the declaration is recorded, not authenticated by software. Keep private input and output files outside version control. The importer performs no network requests. It accepts only explicitly approved records with a financing approval date, keeps six-digit IDs as strings, separates currency and source unit, normalizes decimal amounts without FX conversion, preserves missing amounts and unallocated member records, and flags discrepancies between URL year and approval year. It refuses duplicate IDs and output overwrites. The amount basis is AIIB-reported approved funding, not World Bank API current commitment fields, disbursements or net exposure. No financing sums across currencies, institutions or measures are calculated. CI runs fictional input only and uploads no data artifacts. This is a tested adapter, **not a live AIIB database or a verified cross-MDB comparison**.

## ADB IATI Bangladesh transaction pilot

The [ADB Data Library Bangladesh activity dataset](https://data.adb.org/dataset/adb-projects-bangladesh) is licensed CC BY 3.0 IGO. The original sovereign CSV catalog returned HTTP 403 in CI; this module instead uses ADB-published IATI 2.03 data from the official [IATI Bulk Data Service](https://bulk-data.iatistandard.org/), a separately provided public distribution channel. Attribution: Asian Development Bank, ADB Projects in Bangladesh, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/). Transformations: selected transaction types, ISO3 mapping, precise decimal storage and annual aggregation; no endorsement implied.

```bash
python -m unittest -v test_adb_projects
python adb_projects.py --output outputs/adb_iati
# For an original downloaded XML snapshot:
python adb_projects.py --input /path/to/asdb-bd.xml --output outputs/adb_archived
```

This Bangladesh-only pilot validates publisher XM-DAC-46004, unique IATI activity IDs, recipient country, dates and currency; preserves signed values and source ordinals for outgoing commitment (type 2) and disbursement (type 3) transactions, and counts excluded types. The annual summary uses **transaction years 2020–2024**, not approval years, and never pools currencies or different transaction types. Activity identifiers can represent individual loans or grants; activity counts are not unique projects. The source includes earlier activities and may omit other funds or forms of assistance. No disbursement ratio, net exposure, sector allocation or directly comparable World Bank/ADB financing total is inferred. Data generation date, retrieval date, raw XML SHA-256, source and license are recorded in the quality report. SQLite and annual CSV are generated artifacts, not committed source records. Reproducing an exact vintage requires retaining the original XML. See [IATI transaction types](https://reference.iatistandard.org/en/iati-standard/203/codelists/transactiontype/).

### Multi-country ADB transaction panel and archived audit

The same 12 WDI economies are requested from the ADB publisher's country files in the [IATI Bulk Data Service](https://bulk-data.iatistandard.org/). ADB's [Data Library terms](https://data.adb.org/terms-use-data) specify CC BY 3.0 IGO unless otherwise stated; the [IATI publisher dashboard](https://merged.dashboard.iatistandard.org/publishers/asdb/) identifies the publisher and its country resources. Attribution: Asian Development Bank, country IATI activity files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/). The source covers reported OCR/ADF activities, not all assistance, and does not imply ADB endorsement.

```bash
python -m unittest -v
python adb_panel.py --output outputs/adb_panel
python adb_panel.py --audit-only --output outputs/adb_panel
```

The panel saves unmodified XML files, source-generation and retrieval timestamps, SHA-256 hashes and per-country coverage in a manifest. It creates a separate SQLite ledger and a 2020–2024 transaction-year CSV grouped by ISO3, transaction type and native currency. Only HTTP 404/410 are recorded as unavailable source files; other access or schema errors stop publication. Duplicate activities across files are rejected rather than counted twice. An independent XML-to-database/CSV reconciliation is required before publishing the output directory. The audit checks internal consistency, not the publisher's financial accuracy. Source files are archived as workflow artifacts (90-day requested retention, subject to repository policy), not committed to Git. Download and retain the artifact locally for long-term reproducibility. Activity counts are not unique projects; missing country/year groups are not zero finance. No cross-currency or cross-type sums, net exposure estimates, approval-cohort attribution or World Bank amount comparisons are made.

### ADB commitment-to-first-reported-disbursement research

[Read the English research brief](docs/adb_disbursement_lag.md) · [Audited aggregate results](results/2026-12-22/adb_disbursement_lag.json).

The archived twelve-economy ADB IATI panel supports a fixed-horizon descriptive study of first positive outgoing commitment in 2020–2024 and first positive disbursement within the same reported activity. A common 2025-12-31 cutoff provides at least 365 days of calendar follow-up for every eligible activity. Zero/negative amounts are not events; precommitment positive payouts and mixed positive transaction currencies are excluded. Of 577 eligible activities, 288 (49.91%) show a reported positive disbursement within 365 days. No reported event does not establish actual non-disbursement. The unit is an activity, not a unique project; observed gaps are not loan effectiveness or performance measures.

```bash
python -m unittest -v
# Extract the archived ADB panel to archive/ before running:
python adb_disbursement_lag.py --archive archive
```

The module verifies the composite snapshot hash and independently reconciles all twelve original XML files with the database and annual CSV before analysis. Outputs include activity-level screening CSV (artifact only), aggregate JSON and generated English brief. The published files are byte-compared against regenerated outputs in CI. The archive is available in [run 51070656085](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085) subject to artifact retention. No causal claims, funding-adequacy rankings, or currency aggregation.

### Survival analysis of first reported disbursement

![Kaplan–Meier cumulative reported-event curve](assets/adb_survival.svg)

[Read the research brief](docs/adb_survival.md) · [Audited aggregate results](results/2026-12-23/adb_survival.json).

The same 577 eligible ADB activities are analyzed using exact product-limit Kaplan–Meier arithmetic, administrative right censoring at 2025-12-31 or the specified horizon, and restricted mean event-free days. The common 365-day estimate is 49.91%; the pooled 730-day estimate is 60.60%, with an estimated median of 369 days. The 2020–2023 sensitivity cohort (431 activities with full 730-day calendar follow-up) has a day-730 estimate of 58.47%. After day 365, pooled estimates depend on noninformative censoring, which may fail when cohort timing differs. These are descriptive reported-event measures, not verified cash receipt or execution performance. No confidence intervals, competing-risk adjustment or causal claims.

```bash
python -m unittest -v
# Extract the original archived ADB panel to archive/ before running:
python adb_survival.py --archive archive
```

The script rebuilds the prior activity-level dataset after verifying all twelve source hashes, reconciles fixed-horizon counts, and generates the exact step curve, risk-set CSV, aggregate JSON and brief. CI byte-compares the published files with regenerated outputs. The original [archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085/artifacts/17552041550) remains subject to retention.

### Candidate covariates for ADB event-time modeling

[Read the readiness brief](docs/adb_covariates.md) · [Audited aggregate results](results/2026-12-23/adb_covariates.json).

The same 577 eligible activities are linked to first-day positive commitment amounts, native currency, reported financing type (transaction override or activity default), conservative DAC sector candidates and six prior-reference-year WDI indicators. There are 550 USD activities; 520 have USD amounts and all six WDI indicators. Sector candidates are assigned for 448 activities; 97 have tied maximum shares and 32 have duplicate DAC codes (the latter are conservatively flagged as unrecognized). An identifier-pattern proxy yields 444 candidate groups, 102 with multiple activities and one crossing countries; it is not an official project count or a validated clustering unit. All classifications are retrospective and WDI observations may have been revised. No point-in-time availability, predictive validity, fitted regression or causal effects are claimed.

```bash
python -m unittest -v
# Extract the original ADB and WDI artifacts to archive/ and wdi/:
python adb_covariates.py --archive archive --wdi wdi
```

The pipeline reconstructs the audited ADB cohort, pins the WDI panel hash, preserves non-USD and missing values, and does not use later commitments, payout outcomes or completion status as explanatory features. CI verifies the published aggregate JSON and Markdown against regeneration. The activity-level candidate dataset is an artifact only. Sources: [ADB panel archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085), [WDI archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579); artifact retention applies.

### Exploratory Cox regression of reported disbursement timing

[Read the Cox research brief](docs/adb_cox.md) · [Full coefficient and diagnostic results](results/2026-12-23/adb_cox.json).

The fixed-365-day activity cohort contains 577 observations and 288 events. All 24 common-equity activities have zero observed events in this window; they remain in descriptive counts but are excluded from ordinary unpenalized regression to avoid separation. The 553 loan/grant sample and common 530-observation USD sample are compared before adding log2 first-day USD commitment, country and commitment-year indicators, and an exploratory prior-year real GDP-per-capita sensitivity. In M3, grant versus loan HR is 0.568 and the HR per doubling of initial USD commitment is 1.301. These are descriptive retrospective associations, not causal effects or cash receipt. Candidate project-prefix cluster intervals are exploratory; group IDs are not independently validated. A non-preregistered day-90 split finds time variation in the amount association, so constant HRs are only summaries; this is not a comprehensive proportional-hazards validation. No sector model, competing-risk model or predictive validity claim.

```bash
python -m pip install -r requirements-cox.txt
python -m unittest -v
# Extract archived covariate and lag outputs to covariates/ and lags/:
python adb_cox.py --covariates covariates --lags lags
```

Four input hashes and the audited upstream source fingerprint are verified before fitting; CI checks rank, fitted scores, information matrix, sandwich covariance and split risk-set equivalence. Two numerical tests are skipped in the dependency-free offline workflow and run in full in the Cox workflow. Generated Markdown and JSON are byte-compared against regeneration. Sources: [covariate archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [lag archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436); artifact retention applies.

### Project-group corroboration and sector labeling sensitivity

[Read the evidence audit](docs/adb_project_sector_audit.md) · [Aggregate audit results](results/2026-12-23/adb_project_sector_audit.json).

All 577 eligible IATI activities were checked against their archived ADB project-page and document-path links: 442 exact page matches, 132 document-path matches, two page conflicts and one unmatched record. The three exceptions were manually corroborated by official project pages and loan identifiers; the cross-country group 48118-002 was corroborated as regional. No candidate identifier was changed. The remaining links provide internal corroboration, not independent verification of all 444 candidate groups or statistical independence.

The strict five-digit DAC label screen assigns 448 activities. Aggregating unique-code shares by three-digit prefix assigns 489; a separately labeled duplicate-code summation sensitivity assigns 521. The latter assumes repeated entries are additive, not verified with ADB. Original labels remain untouched; no financing amounts are allocated or new regression fitted.

```bash
python -m unittest -v
# Extract the archived panel and covariate artifacts to archive/ and covariates/:
python adb_project_sector_audit.py --archive archive --covariates covariates
```

The audit rechecks the twelve original XML files, pins the upstream covariate CSV and emits activity-level evidence and sector attributes in an artifact; CI verifies the published aggregate JSON and Markdown. Sources: [ADB panel](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085), [covariates](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), official project links in the brief and [IATI sector specification](https://reference.iatistandard.org/en/iati-standard/203/activity-standard/iati-activities/iati-activity/sector/). Artifact retention applies.

### Sector-adjusted Cox and event-time sensitivity

[Research brief](docs/adb_sector_cox.md) · [Full estimates and diagnostics](results/2026-12-23/adb_sector_cox.json).

Using 530 USD loan/grant observations and 287 events, the strict sector-adjusted HR per doubling of the first-day positive USD commitment is 1.303 (M3: 1.301). Duplicate-code sensitivity yields 1.303; the strict complete-label subset (444 activities) yields 1.274. Grant versus loan intervals include 1 in the complete-label subset. These overlapping retrospective models are not independent confirmations. Broad sector groups are analytical rather than official; rare ICT belongs to other assigned, unassigned labels remain separate, and duplicate share summation is sensitivity only.

Raw Breslow Schoenfeld residuals are independently checked against weighted risk-set means, statsmodels and fitted scores. Scaled-residual rank correlations are descriptive, not formal PH tests. The previously explored day-90 split gives amount HRs of 1.568 and 1.215 under strict grouping; nominal joint interaction p=0.0066. This cut point was not preregistered. Other coefficients are held constant; candidate project group dependence is not independently validated. No causal, predictive or verified receipt claim.

```bash
python -m pip install -r requirements-cox.txt
python -m unittest -v
python adb_sector_cox.py --covariates covariates --lags lags --sector sector
```

Extract the pinned artifacts from [covariate](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [lag](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436) and [sector audit](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51247974468) workflows into the corresponding directories. Source fingerprints and input hashes are checked; CI byte-compares publication files. Three numerical tests are optional in dependency-free CI and run in the dedicated workflow. Artifact retention applies.

## Independent snapshot audit

The archived WDI panel can be reconciled independently against the published coverage, matched-country trends and GIS summaries without importing the ingestion code. The SHA-256 identifies the exact original panel rather than a revised WDI vintage.

```bash
python archive_audit.py --artifact infrastructure-live-data-and-maps.zip --expected-sha256 685423aa6a174b22704640b1a0e48168197257fed6edd5db7a2dcdbc0337c8e1
```

Download the original ZIP from [workflow run 50973016579](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579) (artifact retention applies), or supply its extracted root. The script rejects incomplete grids, duplicate keys, nonfinite/invalid values, mismatched summaries and a different snapshot hash; it independently recalculates matched samples, per-country rounded population gaps and coverage. The audit uses explicit decimal half-up rounding to two decimal places for trends, canonical ISO3 country ordering, and half-up whole-person rounding before summing population gaps. The archive originally listed IND before IDN; the canonical ordering was corrected without changing any country membership or published statistics. Outputs are local `outputs/archive_audit.json`. Offline fixture tests are included; a separate manually runnable archive workflow requires the historical artifact to remain available. This verifies internal consistency, not external source accuracy, current WDI values or causal conclusions. Source attribution: World Bank, World Development Indicators (including original indicator providers); [dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets). No raw WDI panel is newly redistributed in this revision.

## Research methodology

For a valid percentage indicator, the access gap is 100 minus the reported percentage. The estimated population without access is the same-year population multiplied by the gap divided by 100. Missing or invalid inputs remain null, not zero. Status distinguishes observed, missing (API null), not_returned (absent key) and invalid (failed validation). Coverage is calculated over the explicit expected grid.

These proxies describe service access or usage, not engineering capacity, cost, quality, financing requirements or bankable projects. Internet use also reflects adoption and affordability. Population estimates are approximate; cross-country definitions and reference periods require review. A fixed comparison year reduces but does not eliminate comparability problems. No composite ranking, causal inference or investment recommendation is made.

## Data sources

- [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/)
- [World Bank Indicators API](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392)
- [API call structure](https://datahelpdesk.worldbank.org/knowledgebase/articles/898581-api-basic-call-structures)
- [Indicator metadata glossary](https://databank.worldbank.org/metadataglossary/world-development-indicators)

The code license does not override upstream data licensing and attribution requirements. Consult source metadata before redistributing data.

## Verified live results (22 December 2026)

[Successful live workflow and downloadable artifacts](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579). Permanent summaries: [coverage CSV](results/2026-12-22/coverage.csv) and [GIS summary with provenance](results/2026-12-22/gis_summary.json).

| 2022 access/usage gap | Economies with valid observations | Estimated population gap (million) |
|---|---:|---:|
| Electricity access | 12 | 34.51 |
| Internet usage | 11 | 916.12 |
| At least basic drinking water | 12 | 150.53 |
| At least basic sanitation | 12 | 525.82 |

Results describe this selected sample, not all Asian economies. Populations overlap, and the counts cannot be added. Internet non-use is not necessarily absence of physical digital connectivity. No investment-financing gap is inferred. Data are subject to source revisions.

## GIS module

The pipeline joins ISO3 identifiers to Natural Earth Admin-0 boundaries (1:110m, version 5.1.2), verifies all selected economies have geometries, records the source file SHA-256, and produces four SVG maps plus machine-readable GeoJSON. Fixed percentage-point bins preserve comparability. Missing is gray. These country-level maps illustrate national differences; they are not subnational accessibility or distance analyses. The simplified boundary representation does not imply an institutional position.

## AI modules

`examples/project_summaries.json` contains ten manually paraphrased public World Bank project objectives, URLs and manually assigned demonstration sector labels. This small convenience sample is not a representative benchmark. It includes a digital policy operation, not necessarily a physical investment. The project objectives are summaries, not original PDF text or verbatim evidence.

- `ai_triage.py`: open-source DeBERTa zero-shot classification, keyword baseline, model scores, uncertainty-based abstention and source-linked review evidence. Evaluation reports top-1 accuracy, baseline accuracy, acceptance coverage and accepted accuracy. Review evidence is a sentence from the input, not a verified model explanation.
- `llm_extract.py`: local Qwen instruct model extracts four candidate fields from text (intervention, target population, location, financing amount). JSON schema and literal-evidence gates reject unsupported spans. Human review remains mandatory; exact span matching alone does not establish semantic correctness. The raw model response and rejection reason are retained.

```bash
pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
pip install transformers==4.51.3 sentencepiece protobuf
python ai_triage.py
python llm_extract.py --limit 4
# Optional: extract from a public text excerpt supplied by the researcher
python llm_extract.py --text-file project_excerpt.txt --source-url https://example.org/public-project
```

No paid API credentials are required. Model weights are downloaded from Hugging Face. Run the AI workflows to reproduce inference and inspect output artifacts.

**Verified model runs (22 December 2026):** [zero-shot evaluation](results/2026-12-22/ai_evaluation.json) ([workflow](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973696338)) and [generative extraction validation](results/2026-12-22/generative_validation.json) ([workflow](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973543755)). On ten manually labeled summaries, zero-shot classification and the keyword baseline both achieved 10/10 top-1 accuracy; 9/10 were accepted at the selected confidence thresholds. This is not evidence of improvement over the baseline. In four generative trials, all outputs passed JSON schema checks, but only three non-null candidate fields passed literal grounding checks and eleven fields were rejected. Semantic correctness has not been independently established. Small-model results motivate evidence gating and human review, not automated database publication.

Additional sources: [Natural Earth](https://www.naturalearthdata.com/downloads/110m-cultural-vectors/110m-admin-0-countries/), [World Bank Projects & Operations](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations), [DeBERTa model card](https://huggingface.co/MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33), [Qwen model card](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct). Code licensing does not override upstream model or data licenses.

## Validation and limitations

Offline tests use synthetic fixtures for pagination, missingness, duplicates, refresh behavior, map bins, model abstention and evidence validation. The push and PR workflow runs the offline suite. Install `requirements-cox.txt` to include the optional Cox tests locally. Live WDI and GIS integration and both model-inference workflows succeeded. Inference success is not semantic accuracy; this is a research prototype. Future extensions include original-document ingestion and chunking, independent human-labeled benchmark, sector-level investment pipeline linkage, richer geospatial accessibility metrics and temporal data vintages.

Independent portfolio project; not affiliated with or endorsed by AIIB or the World Bank.
