# Infrastructure Data Intelligence roadmap

## Current capabilities

| Source | Available today | Limits on interpretation |
|---|---|---|
| World Bank WDI | Service coverage, country panels, GIS and archived audits | Current refreshes replace observations. Historical comparisons need preserved vintages. |
| World Bank Projects & Operations | Paginated ingestion, country exclusions, sector screening, financing field reconciliation, dashboard and [versioned change reports](docs/wb_snapshots.md) | Active and closed single-country projects across sectors. Coverage and amount definitions limit exposure estimates. |
| Asian Development Bank | Country IATI XML archive, signed transactions, reconciliation and event-time research | Activities may be individual instruments. Country files have scope limits and reported disbursement dates do not establish receipt. |
| AIIB | Rights-aware local validation and approved funding normalization | Synthetic verification only. Real records require evidence of authorized use. |
| Cross-MDB discovery | [Audited local catalog](docs/mdb_catalog.md), grouped counts, source detail and review flags | One snapshot per input. Identity remains institution-specific. |

## Infrastructure project finance and investment analysis

The [synthetic solar SPV](docs/project_finance.md) adds annual limited-recourse financing, linked statements,
project and sponsor valuation, credit tests, editable Excel schedules, stress cases and a reproducible investment memo.
Keep analytical assumptions separate from the observed MDB datasets.

The next proposed milestone is a funded replacement reserve and debt resizing comparison. Measure its effect
on annual coverage, sponsor NPV, trapped cash and downside shortfalls. Require explicit reserve funding and release
rules before comparing alternative debt structures. Monthly liquidity and default recovery remain outside this version.

## World Bank snapshot monitoring

Implemented immutable local archives, verification, country coverage checks and field-level JSON and CSV comparisons. The two-snapshot method distinguishes reported new approvals from records first seen in the comparison. A missing record alone cannot establish cancellation.

### Live monitoring for 2025–2027

The [live collector](docs/wb_live.md) uses the v3 API and a UTC cutoff. It tracks first and last sightings, reappearances, field revisions, uncertain absences and coverage warnings across verified versions. See the [first live brief](results/2026-12-24/wb_live_brief.md).

### Next milestone — corroborate revisions

Follow the stage conflicts and financing discrepancies over longer intervals. Link reported changes to dated approval, restructuring and cancellation documents. Retain the source observations and review decisions separately.

## Later milestones

- Exercise the documented World Bank restore procedure on approved persistent storage. Some research workflows depend on expiring Actions artifacts and branch-specific triggers. Add reproducibility checks using retained inputs and the optional model dependencies.
- Link ADB instruments to documented projects with evidence and unresolved cases. Review World Bank and ADB sector mappings before publishing a common infrastructure filter. Preserve ambiguous and missing labels.
- Confirm AIIB use and redistribution permissions before expanding beyond local inputs. Keep any restricted data out of public artifacts.
- Expose read-only search over approved public snapshots with documented version, coverage and pagination. Add authorization boundaries before serving restricted records.
