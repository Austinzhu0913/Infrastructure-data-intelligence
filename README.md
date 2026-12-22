# Infrastructure Data Intelligence

An independent, open-source research prototype for infrastructure economics and development finance. The initial release builds a country-year panel from the World Bank's World Development Indicators (WDI), quantifies service-access gaps, and makes data limitations visible.

**Research question:** Where do gaps in basic infrastructure services persist across selected Asian economies, and what evidence is available for further development-finance analysis?

## Scope (v0.1)

- 12 selected economies: Bangladesh, Cambodia, India, Indonesia, Lao PDR, Mongolia, Nepal, Pakistan, Philippines, Sri Lanka, Thailand and Viet Nam. This is an illustrative sample, not the full AIIB membership.
- Annual observations, 2010–2024 by default; common comparison year 2022.
- Six WDI indicators: electricity access (EG.ELC.ACCS.ZS), internet use (IT.NET.USER.ZS), at least basic drinking water (SH.H2O.BASW.ZS), at least basic sanitation (SH.STA.BASS.ZS), population (SP.POP.TOTL), GDP per capita in constant US dollars (NY.GDP.PCAP.KD).
- Expected panel: 12 × 15 × 6 = 1,080 country-year-indicator keys. This is the expected grid size, not a claim that 1,080 nonmissing values exist.

## Architecture

```text
World Bank WDI API (JSON, source 2)
  -> paginated acquisition with retries
  -> schema and key validation, range checks
  -> complete country-year-indicator grid (no silent imputation)
  -> SQLite + ingestion provenance
  -> CSV panel, coverage report, access-gap report
```

## Reproduce

Python 3.10+; standard library only. Internet access is required to fetch WDI; no API key.

```bash
python -m unittest -v
python pipeline.py --start 2010 --end 2024 --year 2022
python pipeline.py --report-only --year 2022
```

Generated files:

| File | Purpose |
|---|---|
| data/infrastructure.sqlite | Normalized observations, indicator dictionary, ingestion-run metadata |
| outputs/panel.csv | Full observation grid with value, status and provenance |
| outputs/coverage.csv | Coverage and missingness by indicator |
| outputs/access_gaps.csv | Fixed-year access rates and approximate populations without access |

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

## Validation and roadmap

Offline unit tests use explicitly synthetic fixtures, covering pagination, duplicates, missingness, range checks, refresh behavior and reports. Live API validation and publication of actual empirical findings remain separate tasks.

Planned extensions: indicator metadata and country-level geographic joins, visualization, and evidence-linked extraction from public infrastructure project documents with manual verification and evaluation. These are not implemented in v0.1.

This is an independent portfolio project, not affiliated with or endorsed by AIIB or the World Bank.
