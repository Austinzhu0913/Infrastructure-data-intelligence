# World Bank Snapshot & Change Intelligence

This offline module compares completed World Bank Projects & Operations extracts. It uses the Python standard library. Use Python 3.11 or later. Each archive preserves the project table, including the normalized status, the two CSV exports and the original quality metadata. The source API can revise historical records. Preserve the actual extracts used for analysis.

## Capture and replay

From the repository root, collect the same approval cohort into a fresh working directory. The following example uses an ignored local archive. For ongoing retention, point `store` at an existing, authorized persistent directory outside the checkout on a filesystem that supports hard links.

```bash
set -e
store=outputs/wb-history
mkdir -p outputs
work=$(mktemp -d outputs/wb-extract.XXXXXXXX)
python mdb_projects.py --start 2020 --end 2024 \
  --countries BD KH IN ID LA MN NP PK PH LK TH VN \
  --allow-empty-country --output "$work"
current=$(python wb_snapshots.py seal "$work" --store "$store")
python wb_snapshots.py verify "$current"
python wb_snapshots.py compare "$current" "$current" --output "$work/replay"
```

The replay should produce an empty `changes` array and a CSV with only column names. Save the printed version and retrieval time. On the next collection, repeat the capture in a new directory and compare the earlier ZIP with the new one. For an existing [expanded Actions archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51018337962), extract it first and pass its `mdb_expanded` directory to `seal`.

```bash
previous=$(python wb_snapshots.py seal outputs/wb/mdb_expanded --store "$store")
python wb_snapshots.py compare "$previous" "$current" --output "$work/changes"
python -m unittest -v test_wb_snapshots
```

Use `seal --synthetic` for fictional fixtures. The ZIP comment, report metadata and each event identify the dataset kind. The program rejects comparisons between public and synthetic inputs. The operator supplies this label.

## Version and integrity

- `wb-v1-<sha256>.zip` identifies the complete archive bytes, including retrieval time, coverage and dataset kind. Keep that name. The separate `normalized_rows_sha256` measures the project rows only. The same data observed twice can have different versions.
- Sealing stages the four expected files, then validates that copy using the existing SQLite, CSV, embedded metadata, country count, amount and row-hash checks. It validates the source, ISO codes, approval window, status and financing contract. The read-only file is published via an atomic hard link that cannot replace another version. Resealing the same bytes revalidates an existing archive.
- Verification recomputes the archive hash and repeats the inner checks. Local write permissions and hashes protect against accidental overwrites and detect changes relative to a retained ID. File owners can still remove or relabel files. Keep a separate inventory of trusted IDs. Use trusted inputs only.
- Both extracts must use the same approval window, eligibility rules, amount unit and basis label. The historical three-country pilot label is accepted for like-for-like replay only. Different timestamps must be chronological. Equal times require the identical version. The source is the normalized extract, so the archive cannot recover raw values or rejected project IDs.

## Interpretation

Only compare countries with eligible rows in **both** snapshots. A changed country state produces one `coverage_changed` event with a null project ID. The states distinguish `observed`, `not_requested`, `missing_query_evidence`, `empty_api_result` and `no_eligible_records`. An unchanged empty country remains visible in the JSON metadata. If `comparable_countries` is empty there is no project-level inference. The upstream collector aborts on failed or incomplete pagination and rejects all-empty runs. Never seal an earlier working directory after a failed collection.

Match exact project IDs across the extracts. A change of country on the same ID is a field change when both countries are comparable. The module suppresses project events involving a country without comparable coverage.

| Event | Evidence and limits |
|---|---|
| `new_approval` | Newly present ID with a reported board approval date after the earlier UTC observation day and on or before the later day. This is evidence of a reported approval within the interval. Project creation time remains unknown. |
| `first_observed` | All other newly present IDs, including earlier approvals, backfills, reappearances and ambiguous same-day approvals. First observed refers only to this pair. |
| `record_disappeared` | Previously present ID absent from a comparable query. Eligibility filters, corrections or partial source coverage could explain absence. Never infer cancellation or deletion. |
| `status_changed` | A retained ID changes between the existing eligible statuses `active` and `closed`. Missing or excluded statuses cannot be recovered from the upstream extract. |
| `amount_changed` | Two reported values differ within the same field, in whole USD. Zero is a value. The fields can overlap and must never be summed together. |
| `field_missing`, `field_restored` | A value becomes unavailable or reappears. Null financing, blank instrument and empty sector data are treated as missing. |
| `field_changed` | Other differences in ISO3, approval date, title, instrument or stored sector JSON. Sector revisions can reflect changes in representation. |

`changes.json` preserves both versions, their full quality metadata, comparable countries and ordered events. `changes.csv` has one row per event. Each includes project or coverage context, field, old and new values, observed timestamps, version IDs and source URLs. When a project is absent, its side points to the API and versioned query metadata. Membership events carry the full available project row, encoded as JSON in CSV. CSV blanks represent unavailable values and potentially executable text is escaped. Use JSON for exact source text.

Amount events carry `basis`, `currency` and the original API field from `mdb_finance_basis.API_FIELDS`. The historical v2 collector converts reported USD millions to whole USD. The [live v3 collector](wb_live.md) receives whole USD directly. Keep API generations separate. Observation time does not establish a financial effective date. A changed API field alone cannot establish disbursement, net exposure, co-financing or a cancellation. The v2 `projectstatusdisplay` or fallback `status` and the v3 `status` are normalized to lowercase. Rebuild older local catalogs to expose the World Bank `status` column.

## Verified public inputs

The [version inventory](../results/2026-12-24/wb_snapshot_inventory.json) records the retained ZIP IDs and collection evidence. Recompression can change ZIP hashes even with identical rows. The following pairs were checked separately. Both reported zero changes. This describes these particular extracts only. Positive event tests use explicitly synthetic records.

| Pair | Retrieval times in UTC | Coverage and normalized rows SHA-256 |
|---|---|---|
| [Earlier pilot](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50998237419) and [later pilot](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50998356334) | 2026-12-22 07:15:24 and 07:16:05 | 159 projects across 3 countries, `95c52973c80247e850b620455faa3bea101cca59fd405d6b393021c05fa26f1e` |
| [Expanded archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51018337962) and fresh query using the commands above | 2026-12-22 09:08:11 and 2026-12-24 06:01:37 | 295 projects across 11 comparable countries, `90a0f21672943594baaa30ec424a27d7f0ec307f1e06a2f2018980791b313614` |

Thailand returned no API rows in either expanded query. The absence of changes does not resolve the existing differences between reported total and component fields. A later live query may differ.

## Low-cost retention and restore

1. Use GitHub Actions artifacts only for transfer. Before expiry download each selected extract to an existing approved device, record the run URL and original artifact digest, verify it, and seal the extracted directory. For direct collection retain the query command and code revision. Keep the ZIP, its version, the output of `verify` and the comparison reports together.
2. Keep an independent inventory of trusted version IDs. Copy new versions to a second existing authorized disk or institutional backup with separate access controls. Do not overwrite old versions. Keep source records, databases and private material out of public Git. No storage service, schedule or paid runner is provisioned by this module.
3. After copying, verify the replica against the inventory. Periodically restore two copies into a fresh directory and rerun `compare` against the archived JSON and CSV. Quarantine failures, recover a known-good copy and log gaps. Keep tested Python and repository revisions with the inventory. A workstation or an ephemeral Cloud workspace alone is insufficient long-term retention.
4. Credit the World Bank, [Projects & Operations](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as identified in the catalog. Retain the [dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets), retrieval dates and transformation notes. The extracts apply eligibility filters, ISO mapping, status normalization and USD scaling. Review exceptions, third-party rights and any changed terms before redistribution. No World Bank endorsement is implied.
