"""Collect recent World Bank v3 projects and trace observations across verified versions."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from datetime import date, timedelta
from html import escape
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import mdb_projects as wb
import wb_snapshots as snapshots
from mdb_reconcile import require


def collect(store, countries=tuple(wb.COUNTRY_MAP)):
    """Only publish a completed, independently reconciled archive."""
    with TemporaryDirectory() as work, redirect_stdout(sys.stderr):
        wb.build(work, *wb.RECENT_WINDOW, countries=countries, allow_empty_country=True, recent=True)
        return snapshots.seal(work, store)


def coverage_alerts(old, new, changes):
    """Treat even one unexplained loss as uncertain, including offsetting additions."""
    alerts = []
    missing = Counter(e["iso3"] for e in changes if e["change_type"] == "record_disappeared")
    for iso in sorted(old.coverage.keys() | new.coverage.keys()):
        a, b = old.coverage.get(iso, "not_requested"), new.coverage.get(iso, "not_requested")
        if a != b:
            alerts.append({"type": "coverage_changed", "iso3": iso, "before": a, "after": b})
        if a != "observed" or b != "observed":
            continue
        before, after = old.meta["quality"][iso], new.meta["quality"][iso]
        if missing[iso]:
            alerts.append({"type": "possible_partial_coverage", "iso3": iso, "absent_ids": missing[iso]})
        for field in ("api_total", "included"):
            if after[field] < before[field]:
                # Escalate a decline of at least 20%, even in a small country panel.
                large = 5 * after[field] <= 4 * before[field]
                alerts.append({"type": "large_count_drop" if large else "count_drop",
                               "iso3": iso, "field": field, "before": before[field], "after": after[field]})
    return [dict(a, old_version=old.version, new_version=new.version) for a in alerts]


def observation(snapshot, pid):
    row = snapshot.projects[pid]
    return {"version": snapshot.version, "observed_utc": snapshot.meta["retrieved_utc"],
            "approval_stage": snapshot.meta.get("approval_stages", {}).get(pid),
            "approval_supported": snapshots.approval_supported(snapshot, pid),
            **{k: row[k] for k in ("iso3", "status", "approval_date", *snapshots.FINANCE)}}


def analyze(paths, days=30):
    """Track sightings and verified field transitions without inferring cancellation."""
    require(1 <= days <= 366, "Choose a recent period of 1 to 366 days")
    versions = {s.version: s for s in map(snapshots.verify, paths)}
    series = sorted(versions.values(), key=lambda s: s.observed)
    require(series, "Supply at least one verified snapshot")
    projects, events, alerts = {}, [], []
    last_seen = {}
    previous_risk = set()
    for i, current in enumerate(series):
        require(all(date.fromisoformat(r["approval_date"]) <= current.observed.date()
                    for r in current.projects.values()), "Future approval in supplied snapshot")
        previous = series[i - 1] if i else None
        changes = snapshots.compare(previous, current)["changes"] if previous else []
        warnings = coverage_alerts(previous, current, changes) if previous else []
        alerts.extend(warnings)
        risk = {a["iso3"] for a in warnings}
        uncertain = risk | previous_risk
        arrivals = {}
        for event in changes:
            pid = event["project_id"]
            if event["change_type"] in ("first_observed", "new_approval"):
                arrivals[pid] = event
            else:
                events.append(event)

        # Compare a returning ID to its last actual sighting, never to an imputed zero.
        gaps = defaultdict(set)
        for pid, row in current.projects.items():
            point = observation(current, pid)
            entry = arrivals.get(pid)
            if pid not in projects:
                reason = "baseline" if not previous else "first_observed"
                if entry and row["iso3"] not in uncertain and point["approval_supported"]:
                    if entry["change_type"] == "new_approval":
                        reason = "new_approval"
                    elif date.fromisoformat(row["approval_date"]) < previous.observed.date():
                        reason = "backfill_candidate"
                projects[pid] = {"project_id": pid, "source_url": row["source_url"],
                                 "first_seen": point["observed_utc"], "first_seen_type": reason,
                                 "history": []}
                if entry:
                    events.append(dict(entry, change_type=reason))
            elif last_seen[pid] < i - 1:
                prior = last_seen[pid]
                gaps[prior].add(pid)
                # A whole-country gap provides no evidence the ID disappeared.
                reason = "reappearance" if projects[pid]["presence"] == "absent" else "coverage_resumed"
                events.append({"project_id": pid, "iso3": row["iso3"], "change_type": reason,
                               "old_version": series[prior].version, "new_version": current.version,
                               "old_observed_utc": projects[pid]["last_seen"],
                               "new_observed_utc": point["observed_utc"], "source_url": row["source_url"]})
            record = projects[pid]
            record["history"].append(point)
            record.update(iso3=row["iso3"], title=row["title"], last_seen=point["observed_utc"],
                          latest_observed_status=row["status"], reported_approval_date=row["approval_date"],
                          presence="observed")
            last_seen[pid] = i

        for pid, record in projects.items():
            if pid not in current.projects and record["presence"] == "observed":
                record["presence"] = ("absent" if current.coverage.get(record["iso3"]) == "observed"
                                      else "coverage_unknown")
        for prior, ids in gaps.items():
            for event in snapshots.compare(series[prior], current)["changes"]:
                if event["project_id"] in ids:
                    events.append(dict(event, observation_gap=True))
        previous_risk = risk

    latest = series[-1]
    end = latest.observed.date()
    start = end - timedelta(days=days - 1)
    recent = []
    review = []
    for pid, row in latest.projects.items():
        if not snapshots.approval_supported(latest, pid):
            review.append(pid)
        elif start <= date.fromisoformat(row["approval_date"]) <= end:
            recent.append(pid)
    recent.sort(key=lambda pid: (projects[pid]["reported_approval_date"], pid), reverse=True)
    return {"dataset_kind": latest.kind, "as_of_utc": latest.meta["retrieved_utc"],
            "latest_component_checks": latest.component_checks,
            "recent_start": start.isoformat(), "recent_approvals": recent, "stage_review": sorted(review),
            "financing_fields": {k: {"basis": b, "source_field": f, "currency": "USD"}
                                 for k, (b, f) in snapshots.FINANCE.items()},
            "versions": [s.evidence() for s in series], "projects": projects,
            "events": events, "coverage_warnings": alerts}


def project_link(project):
    title = escape(" ".join(project["title"].split())).replace("[", "\\[").replace("]", "\\]")
    return f'[{project["project_id"]}]({project["source_url"]}) · {project["iso3"]} · {title}'


def brief(report):
    versions = report["versions"]
    meta = versions[-1]["metadata"]
    projects, recent = report["projects"], report["recent_approvals"]
    first = versions[0]["metadata"]["retrieved_utc"]
    cutoff = meta.get("query_cutoff", f'{meta["approval_year_end"]}-12-31')
    counts = Counter(e["change_type"] for e in report["events"])
    lines = ["# World Bank project activity", "",
             f'**{report["dataset_kind"].upper()}** · {len(versions)} snapshots · {first} to {report["as_of_utc"]}',
             "", f'{meta["included_projects"]} active or closed records in the latest extract. '
             f'Approval dates queried from {meta["approval_year_start"]}-01-01 through {cutoff}.',
             "", f'{counts["new_approval"]} new reported approvals during monitoring, '
             f'{counts["reappearance"]} reappearances and {counts["record_disappeared"]} unconfirmed absences.',
             "", f'## Recent reported approvals since {report["recent_start"]} ({len(recent)})', "",
             "Selected by reported date, independently of when the record first appeared. Up to ten shown.", ""]
    for pid in recent[:10]:
        p = projects[pid]
        lines.append(f'- {p["reported_approval_date"]} · {project_link(p)}')
    if len(versions) == 1:
        lines += ["", "Only a baseline is available. Changes cannot yet be assessed."]
    for label, kind in (("Financing field revisions", "amount_changed"), ("Status transitions", "status_changed")):
        matches = [e for e in report["events"] if e["change_type"] == kind]
        lines += ["", f"## {label} ({len(matches)})", ""]
        for e in reversed(matches[-5:]):
            lines.append(f'- {e["new_observed_utc"][:10]} · {project_link(projects[e["project_id"]])} · '
                         f'{e["field"]} {e["old_value"]} → {e["new_value"]}')
        if not matches and len(versions) > 1:
            lines.append("No changes observed between the supplied snapshots.")
    lines += ["", "## Quality and coverage", ""]
    for item in report["coverage_warnings"][-8:]:
        lines.append(f'- {item["iso3"]} · {item["type"]} · {item.get("field", "")} '
                     + (f'{item["before"]} → {item["after"]}' if "before" in item
                        else f'{item["absent_ids"]} previously seen IDs absent'))
    if not report["coverage_warnings"]:
        lines.append("- No coverage transitions flagged.")
    unobserved = [iso for iso, state in versions[-1]["coverage"].items() if state != "observed"]
    if unobserved:
        lines.append("- No eligible observations or missing coverage for " + ", ".join(unobserved))
    checks = report["latest_component_checks"]
    lines.append(f'- {checks["incomplete_triplets"]} incomplete financing records, including '
                 f'{meta["missing_total"]} missing totals. Null amounts remain unknown.')
    lines.append(f'- {checks["nonzero_differences"]} complete records have a total different from IBRD plus IDA.')
    lines.append(f'- {len(report["stage_review"])} records excluded from the approvals list pending stage review.')
    for pid in report["stage_review"][:5]:
        stage = projects[pid]["history"][-1]["approval_stage"] or "Stage unavailable"
        lines.append(f'- {project_link(projects[pid])} · {escape(" ".join(stage.split()))}')
    lines += ["", "Absence cannot establish cancellation. USD fields overlap and can change after approval. "
              "Observation dates do not establish effective dates.", "",
              f'[World Bank Projects & Operations]({wb.SOURCE}) · [API]({meta["api"]}) · '
              "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · "
              "Country and status filters, normalized dates and field comparisons.", ""]
    return "\n".join(lines)


def publish(paths, output, days=30):
    output = Path(output)
    require(not output.exists(), "Use a new report directory")
    report = analyze(paths, days)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "report"
        stage.mkdir()
        (stage / "lifecycle.json").write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                                        allow_nan=False) + "\n", encoding="utf-8")
        (stage / "brief.md").write_text(brief(report), encoding="utf-8")
        stage.rename(output)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("collect")
    fetch.add_argument("--store", default="outputs/wb-recent")
    fetch.add_argument("--countries", nargs="+", choices=wb.COUNTRY_MAP, default=list(wb.COUNTRY_MAP))
    build = commands.add_parser("report")
    build.add_argument("snapshots", nargs="+")
    build.add_argument("--output", required=True)
    build.add_argument("--days", type=int, default=30)
    query = commands.add_parser("query")
    query.add_argument("report")
    query.add_argument("--project-id")
    query.add_argument("--iso3", type=str.upper)
    query.add_argument("--event")
    query.add_argument("--recent", action="store_true")
    args = cli.parse_args()
    try:
        if args.command == "collect":
            print(collect(args.store, args.countries))
        elif args.command == "report":
            data = publish(args.snapshots, args.output, args.days)
            print(f'{len(data["versions"])} snapshots, {len(data["projects"])} distinct IDs, '
                  f'{len(data["events"])} events')
        else:
            data = json.loads((Path(args.report) / "lifecycle.json").read_text(encoding="utf-8"))
            rows = data["events"] if args.event else data["projects"].values()
            result = [r for r in rows if (not args.project_id or args.project_id == r["project_id"])
                      and (not args.iso3 or args.iso3 == r["iso3"])
                      and (not args.event or r["change_type"] == args.event)
                      and (not args.recent or r["project_id"] in data["recent_approvals"])]
            print(json.dumps({"dataset_kind": data["dataset_kind"], "results": result}, indent=2,
                             ensure_ascii=False))
    except (ValueError, OSError, KeyError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
