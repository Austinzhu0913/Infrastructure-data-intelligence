# World Bank live project intelligence

The live series tracks reported approval dates from 1 January 2025 through 31 December 2027. Each collection caps the actual API query at the current UTC day or the window end, whichever comes first. A 2026 collection never treats 2027 as observed. Keep the window fixed for comparability and start a separate series after 2027. The original 2020–2024 v2 research commands and archives remain available.

## Collect, track and query

Use Python 3.11+ from the repository root. No dependencies beyond the standard library are needed. Collection is manual and read-only against the public API. Only sealed, verified archives enter the store.

```bash
python wb_live.py collect --store outputs/wb-recent
python wb_live.py report outputs/wb-recent/wb-v1-*.zip --days 30 --output outputs/live-report
python wb_live.py query outputs/live-report --recent
python wb_live.py query outputs/live-report --iso3 VNM
python wb_live.py query outputs/live-report --project-id P516693
python wb_live.py query outputs/live-report --event amount_changed
python -m unittest -v test_wb_live test_wb_snapshots
```

One collection establishes a baseline. Repeat `collect` over time into the same store and pass all retained versions to `report` with a **fresh output directory**. The report sorts by UTC observation time and collapses identical archive IDs. It accepts one, two or many observations. A single observation cannot establish change. Retain the ZIPs on approved storage using the [archive and restore procedure](wb_snapshots.md). No scheduler or cloud service is required.

The default countries are BD, KH, IN, ID, LA, MN, NP, PK, PH, LK, TH and VN. Use `--countries BD IN PK` for a smaller collection. These are all-sector, single-country, active or closed project records. Regional projects, other statuses and invalid dates are excluded and counted. Dates after the query cutoff are also rejected locally. An all-empty response or inconsistent pagination aborts publication.

## Interpretation

- `lifecycle.json` contains version evidence, projects keyed by World Bank ID, field definitions, events, stage review IDs and coverage warnings. Each project retains first and last actual sightings, presence, latest observed status, reported approval date, source URL and dated history with three separate USD fields. A record missing from the latest query keeps its last observed values. Never treat them as newly observed.
- The first extract is a baseline. A first sighting after a comparable query with an older reported date is a `backfill_candidate`. A same-day or uncertain entry remains `first_observed`. A `new_approval` requires a first sighting, an approval date strictly after the preceding observation day and through the current day, stage support and no current or immediately preceding coverage warning for that country. This indicates a reported approval in the interval. Project creation time remains unknown.
- A `record_disappeared` event means an unconfirmed absence in a still-observed country. A previously absent ID that returns is a `reappearance`. When only country coverage was lost, its return is `coverage_resumed`. Keys are matched globally. A returning ID cannot become a new approval. Revisions across a gap compare the last and next observed values and carry `observation_gap=true`. The actual change date and any intermediate revisions remain unknown.
- An entire country missing or returning generates a coverage event. Project membership alerts are suppressed for that transition. Any unexplained ID loss in a comparable country triggers a possible partial coverage warning, even when additions mask it. Decreases in either API results or eligible rows are flagged. A decline of at least 20% receives a stronger warning. This operational threshold is a screening choice. Neither source incompleteness nor cancellation can be established from counts alone.
- `brief.md` shows up to ten recent projects and five changes per field category. The recent list uses the latest observed records and the last 30 inclusive UTC calendar days by default. It can include baseline projects. Use `--days` from 1 to 366. For v3, only `Board Approved`, `CD Approved` and `RVP Approved` stages support the approvals list. Conflicting or missing stages stay in the history for review. A date or active status alone is insufficient.
- An event query filters by event country. A project query uses the latest observed country. `--recent` restricts IDs to the current recent list. The versioned metadata provides the API URL, country counts, exclusions, hashes and date limits. Mixing API generations, financing basis labels, approval windows or synthetic and public datasets fails closed.

## Source and scale checks on 24 December 2026

[World Bank Projects & Operations, catalog 0037800](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations) lists the [v3 API](https://search.worldbank.org/api/v3/projects) and the [bulk workbook](https://search.worldbank.org/api/v3/projects/all.xlsx). The description says 1947 to present while its structured temporal coverage ends in 2017. The following live checks establish the observed reach of these endpoints for this run only.

| Check | Observed result |
|---|---|
| Worldwide date filter, 2025-01-01 through 2026-12-24 | [v2](https://search.worldbank.org/api/v2/projects?format=json&strdate=2025-01-01&enddate=2026-12-24&rows=2) returned 0. [v3](https://search.worldbank.org/api/v3/projects?format=json&strdate=2025-01-01&enddate=2026-12-24&rows=2) returned an API total of 1,179 before eligibility screening. |
| India v3 query | 29 records before screening. Changing the offset to 2 returned the next IDs in descending ID order. |
| 12-country v3 query | 159 returned, 18 excluded by status, 141 retained. 72 of the retained rows have a 2025 date and 69 a 2026 date. 136 active and 5 closed. |
| Separate same-ID unit checks | The v3 total field for P163328, P181032 and P181423 was 82,000,000, 1,500,000,000 and 1,000,000,000 respectively. These match the scale of the [official approval references](../examples/mdb_reference_checks.json). The v2 values were 82, 1,500 and 1,000. |
| Official workbook | All 141 retained IDs matched the World Bank Projects sheet. Date and financing comparisons matched after normalization, including missing values. Four statuses differed. |

Use `countrycode_exact`, `strdate`, `enddate`, `fl`, `srt=id`, `order=desc`, `rows` and zero-based `os`. The client caps each request at 100 rows and each country at 20 pages, checks offsets, totals, page lengths and duplicate IDs, and retries selected temporary HTTP errors. These are local guardrails. No guaranteed service quota or freshness interval was established. The API can return future pipeline dates without a cutoff. Even bounded results can contain dropped or pipeline records.

The v3 `curr_total_commitment`, `curr_ibrd_commitment` and `curr_ida_commitment` fields are processed as whole USD. The v2 adapter continues scaling millions. Missing amounts stay null. These overlapping API fields are not additive, and the timing of effective commitments remains unverified. Never interpret a v2/v3 difference as a revision.

For the workbook check, join column A to the first live extract, normalize J to an ISO calendar date and D to lowercase, then compare N, O and Q as decimal USD with blanks mapped to null. Column O is labeled `idacommamt` in the workbook. Its observed agreement with the API IDA field does not authorize using it to fill missing observations. The workbook was dated 23 December 2026 14:00:28 EST. The four records in the [brief](../results/2026-12-24/wb_live_brief.md) flagged for stage review were Pipeline in that workbook and Active with Begin Negotiation in v3. The sources have different vintages. The discrepancies are review signals only.

The [inventory](../results/2026-12-24/wb_live_inventory.json) identifies the retained ZIPs and workbook digest. The four live collections spanned about 6 minutes 35 seconds. Zero detected revisions over that interval provide no evidence of longer-term stability. Positive transition tests use synthetic snapshots.

## Rights

World Bank, Projects & Operations, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as listed in the catalog. See the [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) and review any third-party exceptions before redistribution. Transformations include country and status selection, ISO mapping, standardized dates and USD fields, stage screening, comparisons and summary generation. No World Bank endorsement is implied. Keep raw files, databases and archives outside Git.
