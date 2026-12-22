# Infrastructure service access in selected Asian economies
**Research brief | 22 December 2026 | Independent portfolio research**

## Executive findings

A live World Bank WDI data pipeline retrieved 1,077 valid observations out of 1,080 expected keys (99.72% coverage) across 12 Asian economies, six indicators and 2010–2024. The analysis uses 2022 as the comparison year and separates **service coverage rates** from **population-scale service gaps**. It is descriptive, not a project appraisal or financing-needs estimate.

### 1. Long-term progress, uneven remaining needs

Using only economies observed at both endpoints, the unweighted mean coverage rates improved between 2010 and 2022:

| Indicator | Matched economies | 2010 mean (%) | 2022 mean (%) | Change (percentage points) |
|---|---:|---:|---:|---:|
| Electricity access | 12 | 77.43 | 97.66 | +20.23 |
| Internet use | 11 | 12.13 | 64.60 | +52.47 |
| At least basic drinking water | 12 | 84.60 | 91.92 | +7.32 |
| At least basic sanitation | 12 | 58.78 | 81.88 | +23.10 |

These are averages across countries, not population-weighted regional access rates. Internet use excludes Pakistan because its 2022 observation is absent. Differences are not causal estimates.

### 2. Rate and absolute scale point to different questions

| 2022 indicator | Largest percentage gap | Largest estimated population gap | Total in observed sample |
|---|---|---|---:|
| Electricity | Nepal (8.7%) | Pakistan (12.19m) | 34.51m |
| Internet use | Bangladesh (58.4%) | India (628.61m) | 916.12m |
| Basic drinking water | Cambodia (19.1%) | India (79.55m) | 150.53m |
| Basic sanitation | Bangladesh (36.3%) | India (316.21m) | 525.82m |

For electricity, Pakistan and India together represent approximately 68.3% of the observed population gap, while Nepal has the highest relative deficit in the sample. For internet use, India accounts for 68.6% of the population gap among the 11 observed economies. These contrasts motivate a two-dimensional screening approach: relative deprivation may help identify underserved settings, while absolute scale informs the potential reach of interventions. Neither criterion alone establishes project viability or priorities.

### 3. Implications for development-finance research

- **Electricity:** distinguish grid access from reliability, generation capacity, affordability and transmission constraints; examine utility data and subnational coverage.
- **Digital connectivity:** distinguish use from physical availability; investigate affordability, devices, skills, network quality and broadband infrastructure.
- **Water and sanitation:** disaggregate basic services from safely managed services, water quality, continuity and wastewater treatment; consider urban/rural disparities.
- **Project screening:** combine these demand-side proxies with cost estimates, government investment pipelines, procurement readiness, economic rates of return, climate risks, institutional capacity and debt sustainability before drawing financing conclusions.

### 4. AI-enabled project intelligence: feasibility, not validation at scale

A separate pilot classifies ten manually paraphrased public project objectives. Both zero-shot DeBERTa and a keyword baseline classified 10/10 correctly; 9/10 were accepted at selected thresholds. This convenience sample does not establish incremental model benefit. Qwen generated valid JSON for four sample texts, but only three non-null candidate fields passed literal evidence checks and eleven were rejected. Human verification remains mandatory. These outputs are not automatically merged into the trusted WDI database.

## Data and reproducibility

- Source: [World Bank WDI](https://datatopics.worldbank.org/world-development-indicators/); [Natural Earth boundaries](https://www.naturalearthdata.com/downloads/110m-cultural-vectors/110m-admin-0-countries/).
- Snapshot: [live workflow and artifacts](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579), retrieved 22 December 2026. [Coverage](../results/2026-12-22/coverage.csv) · [GIS summary](../results/2026-12-22/gis_summary.json) · [Matched trends](../results/2026-12-22/matched_trends.json).
- Formula: gap = 100 minus the reported access/use rate; estimated population gap = same-year population multiplied by gap/100. Missing observations remain null. Populations overlap across indicators and must not be added.
- Reproduce matched trends: `python analysis_brief.py --panel outputs/panel.csv`.
- Source revisions may change subsequent runs. The 12 economies are a selected sample, not all of Asia or all AIIB members. National indicators conceal subnational inequalities. The analysis does not estimate capital expenditure, returns, fiscal space or bankable demand.

Independent research prototype; no institutional endorsement or investment recommendation.
