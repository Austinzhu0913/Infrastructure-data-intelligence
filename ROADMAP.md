# Infrastructure Data Intelligence roadmap

## Current capabilities

| Source | Available today | Limits on interpretation |
|---|---|---|
| World Bank WDI | Service coverage, country panels, GIS and archived audits | Current refreshes replace observations. Historical comparisons need preserved vintages. |
| World Bank Projects & Operations | Paginated ingestion, country exclusions, sector screening, financing field reconciliation and dashboard | Active and closed single-country projects across sectors. Coverage and amount definitions limit exposure estimates. |
| Asian Development Bank | Country IATI XML archive, signed transactions, reconciliation and event-time research | Activities may be individual instruments. Country files have scope limits and reported disbursement dates do not establish receipt. |
| AIIB | Rights-aware local validation and approved funding normalization | Synthetic verification only. Real records require evidence of authorized use. |
| Cross-MDB discovery | [Audited local catalog](docs/mdb_catalog.md), grouped counts, source detail and review flags | One snapshot per input. Identity remains institution-specific. |

## Next milestone — track changes between snapshots

Analysts need to distinguish newly disclosed records, revisions and coverage gaps. Start with two reconciled World Bank extracts, then extend the comparison to ADB.

1. Persist a version identifier, extraction scope, source hashes, retrieval times and per-country availability for each snapshot. Retain immutable inputs where rights permit.
2. Compare exact institution and source IDs. Capture old and new status, dates, field values and missingness with links to both versions. Separate scope changes from records absent in comparable queries.
3. Verify that replaying the same snapshot yields no changes, that a missing country cannot trigger mass removals and that a revised field can be traced to both inputs. Review the flagged component differences against dated evidence before interpreting revisions.

## Later milestones

- Establish durable, rights-reviewed archive retention. Some research workflows depend on expiring Actions artifacts and branch-specific triggers. Add reproducibility checks using retained inputs and the optional model dependencies.
- Link ADB instruments to documented projects with evidence and unresolved cases. Review World Bank and ADB sector mappings before publishing a common infrastructure filter. Preserve ambiguous and missing labels.
- Confirm AIIB use and redistribution permissions before expanding beyond local inputs. Keep any restricted data out of public artifacts.
- Expose read-only search over approved public snapshots with documented version, coverage and pagination. Add authorization boundaries before serving restricted records.
