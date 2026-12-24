# Local MDB record catalog

Use the catalog to find source records and review their underlying financial observations. All operations after downloading inputs are offline. Python 3.11 and the standard library suffice.

## Run without external data

```bash
python -m unittest -v test_mdb_catalog
python mdb_catalog.py build --aiib examples/aiib_synthetic.json --output outputs/demo
python mdb_catalog.py search outputs/demo --source-id SYN-003 --details
```

The example is fictional. The result retains null country, amount and currency. A synthetic AIIB input must be the only input. For real use, pass a private `authorized_local` JSON envelope as described in the [AIIB import guide](../README.md#aiib-authorized-data-import-synthetic-verification-only). The catalog reuses the importer validation and omits the rights evidence text. Retain the original evidence privately. All catalogs containing AIIB inputs and their query results are for local use only.

## Reproduce the public archive check

Download the [World Bank expanded project archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51018337962/artifacts/17528609562) and the [ADB country panel archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085/artifacts/17552041550). GitHub requires sign-in and artifacts expire. With GitHub CLI authenticated for Actions read access, the equivalent extraction from a repository checkout is

```bash
gh run download 51018337962 -n mdb-expanded-country-sector -D outputs/wb
gh run download 51070656085 -n adb-multicountry-panel -D outputs/panel
python mdb_catalog.py build --wb outputs/wb/mdb_expanded --adb outputs/panel --output outputs/catalog
python mdb_catalog.py search outputs/catalog --counts
python mdb_catalog.py search outputs/catalog --iso3 IND --year 2022 --counts
python mdb_catalog.py search outputs/catalog --flagged --counts
python mdb_catalog.py search outputs/catalog --institution WB --source-id P161086 --details
python mdb_catalog.py search outputs/catalog --iso3 BGD --year 2022 --text water --basis disbursement --limit 3
```

For manual downloads, compare the ZIP SHA-256 digests before extracting to the same directories.

| Archive | SHA-256 |
|---|---|
| World Bank | `c735beafa1890240204c8a0b4ae7b260ea9eb349a6dca728bec04355bb955b5d` |
| ADB | `e6688f4a0456a05617519e61aa29369d3cc57e5b71109e7c0c8679eb5cc22ea2` |

For a new vintage, use [World Bank ingestion](../README.md#expanded-country-and-sector-coverage) and [ADB panel ingestion](../README.md#multi-country-adb-transaction-panel-and-archived-audit). Supply either or both output directories to the builder. Counts may change.

### Results for the two December 22, 2026 archives

| Source | All records | Observations | India, 2022 | Review flags |
|---|---:|---:|---|---|
| World Bank | 295 projects | 885 API fields | 15 approved projects, 45 fields | 45 component differences |
| ADB | 2,039 activities | 90,696 transactions | 155 activities with 1,620 selected transactions | 13 activities without selected transactions |

The World Bank extract covers approvals during 2020–2024. Thailand returned no eligible records. The archived [sector screen](mdb_wdi_research_brief.md) lists 51 projects with missing or unrecognized sector information. Counts include all sectors. The 45 differences above refer to the expanded sample. The original three-country pilot has a different denominator.

ADB supplied all 12 country files. The catalog includes the entire selected transaction history in those files, including years outside the panel's 2020–2024 annual summary. An activity may be a loan or grant within a project. The two rows therefore answer different questions. Neither the activity counts nor the project counts measure investment size.

## Query and data contract

- Each build accepts one snapshot per institution. It stages `catalog.sqlite` and `coverage.json` in a private directory, checks SQLite integrity and foreign keys, then publishes to a fresh output directory. Keep inputs unchanged during a build. Search opens the catalog read-only.
- Default JSON results contain one record per `(institution, source_id)` and a matching observation count. `--counts` groups by institution, dataset kind, record type and date basis. `--details` returns individual observations. Use `--limit` (default 20, maximum 1000) and zero-based `--offset` for deterministic pages. Pagination applies to result rows after grouping.
- Combine `--institution WB|ADB|AIIB`, `--iso3`, `--year`, `--source-id`, `--text`, `--basis` and `--flagged`. Text matches a literal ID or title substring with SQLite's ASCII case folding. ADB titles use the first XML title narrative. The AIIB input schema has no title. An empty page or missing country means no matching records in scope. Check coverage before drawing conclusions.
- `event_date` uses the approval date for WB and AIIB and the transaction date for ADB. WB and AIIB use ordinal 0. ADB keeps the original one-based transaction position within the activity, including gaps from excluded types. Apply year and basis to the same observation. ADB activities without selected transactions appear in unfiltered record searches and flag counts, with no detail rows.
- Amounts are decimal strings in currency units or JSON null. WB uses three overlapping fields (`api_reported_total`, `api_reported_ibrd`, `api_reported_ida`) observed at retrieval. Their financial effective dates remain unknown. AIIB uses `aiib_reported_approved_funding`. ADB uses signed `outgoing_commitment` and `disbursement` transactions. Never sum across these measures or currencies. No FX or sector allocations are applied.
- `component_difference` marks a nonzero WB total minus IBRD minus IDA. The cause is unresolved. `incomplete_triplet` indicates missing fields. `no_selected_transactions` identifies an ADB activity without type 2 or 3 transactions. `url_year_mismatch` flags AIIB URL years that differ from approval years. A clear flag field provides no assurance of external accuracy.

## Lineage and use

World Bank [Projects & Operations](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations) (CC BY 4.0) passes through SQLite, CSV, metadata and normalized-row reconciliation. Asian Development Bank [IATI country files](https://bulk-data.iatistandard.org/) ([CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/)) pass through XML hash checks and ledger and summary reconciliation. The catalog selects fields, joins identifiers and indexes records for search. No endorsement is implied.

Each result record carries its source URL, retrieval timestamp and `source_sha256`. The hash covers the normalized snapshot rows for WB and AIIB, or the individual country XML for ADB. These internal checks do not authenticate upstream claims. Use the original files for omitted metadata and retain their manifests. The catalog performs no cross-institution identity matching.
