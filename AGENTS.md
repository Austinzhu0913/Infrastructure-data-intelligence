# Repository development guide

## Architecture

- Python scripts and their `test_*.py` modules live at the repository root. Run commands there. Keep offline ingestion, validation and search usable with the standard library on Python 3.11.
- `pipeline.py` builds WDI country-year data. `archive_audit.py`, `geospatial.py` and `portfolio_assets.py` verify and present snapshots. Model experiments are separate.
- World Bank projects flow from `mdb_projects.py` through `mdb_reconcile.py`. Reuse `mdb_finance_basis.py` for amount labels and `mdb_sector_coverage.py` for sector screening. Keep the v3 whole-USD series in `wb_live.py` separate from the historical v2 million-USD source. Use `wb_snapshots.py` to seal and compare completed World Bank extracts. Keep versioned ZIPs outside Git and mark fictional inputs with `--synthetic`.
- `adb_projects.py` parses IATI. `adb_panel.py` archives country XML and reconciles it with the ledger. Downstream event studies and `working_paper.py` depend on specific vintages.
- `aiib_projects.py` validates local envelopes. `mdb_catalog.py` builds an independent searchable SQLite snapshot from these adapters. Preserve the original source identifiers and the distinction between projects and activities.
- `docs/`, `assets/` and dated `results/` hold reviewed publications and aggregates. Regenerate dependent outputs when methods change. Explain any new data vintage and keep its lineage.

## Workflow and verification

Use a separate branch from the current default branch and open a PR for review. Leave merging to the owner. Preserve unrelated work. Run the relevant offline tests and then the complete suite.

```bash
python -m unittest -v test_wb_live test_wb_snapshots test_mdb_catalog test_mdb_projects test_mdb_reconcile test_adb_panel test_aiib_projects
python -m unittest -v
python working_paper.py --check
git diff --check
```

The push and PR workflow runs unittest on Python 3.11. In a local virtual environment, install `python -m pip install -r requirements-cox.txt` to include the optional model tests. Report skips. PDF rendering uses `requirements-paper.txt`. Check the corresponding workflow in `.github/workflows/` for pinned input runs and additional checks. Use small labeled fixtures in offline tests. Verify integration against authorized, identified snapshots when available.

## Data and publication

- Keep downloaded archives, SQLite files and generated catalogs in ignored `outputs/` or outside the repository. Keep credentials, private evidence and authorized AIIB material outside Git and CI. Use synthetic AIIB fixtures only for tests. A declaration alone cannot establish rights.
- Record source, license, retrieval time, hash scope, geographic coverage and exclusions. Preserve unknown values, native currency, precision, signed transactions and original dates. Reject malformed or inconsistent snapshots before publishing a result.
- Keep approval years, transaction years and retrieval dates distinct. Do not pool overlapping amount fields, currencies or institutions. Flag unexplained differences for review. Avoid inferring co-financing, exposure or causal effects.
- Keep network and model jobs separate from offline tests. Obtain authorization before incurring costs or provisioning resources.
