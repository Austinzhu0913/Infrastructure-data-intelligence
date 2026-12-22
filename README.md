# Infrastructure Data Intelligence

An independent, open-source research prototype for infrastructure economics and development finance. The project builds a country-year panel from the World Bank's World Development Indicators (WDI), quantifies service-access gaps, and makes data limitations visible.

**Research question:** Where do gaps in basic infrastructure services persist across selected Asian economies, and what evidence is available for further development-finance analysis?

## Scope (v0.2)

- 12 selected economies: Bangladesh, Cambodia, India, Indonesia, Lao PDR, Mongolia, Nepal, Pakistan, Philippines, Sri Lanka, Thailand and Viet Nam. This is an illustrative sample, not the full AIIB membership.
- Annual observations, 2010–2024 by default; common comparison year 2022.
- Six WDI indicators: electricity access (EG.ELC.ACCS.ZS), internet use (IT.NET.USER.ZS), at least basic drinking water (SH.H2O.BASW.ZS), at least basic sanitation (SH.STA.BASS.ZS), population (SP.POP.TOTL), GDP per capita in constant US dollars (NY.GDP.PCAP.KD).
- Expected panel: 12 × 15 × 6 = 1,080 country-year-indicator keys. A live run on 22 December 2026 retrieved 1,077 valid observations (99.72%); 3 internet-use observations were missing.

## Architecture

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
```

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

Offline tests use synthetic fixtures for pagination, missingness, duplicates, refresh behavior, map bins, model abstention and evidence validation. All eleven offline regression tests passed after a syntax correction in the AI triage module. Live WDI and GIS integration and both model-inference workflows succeeded. Inference success is not semantic accuracy; this is a research prototype. Future extensions include original-document ingestion and chunking, independent human-labeled benchmark, sector-level investment pipeline linkage, richer geospatial accessibility metrics and temporal data vintages.

Independent portfolio project; not affiliated with or endorsed by AIIB or the World Bank.
