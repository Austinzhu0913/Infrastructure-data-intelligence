"""Seal, verify and compare World Bank Projects & Operations extracts offline."""
import argparse
from contextlib import closing
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

import mdb_projects as wb
from mdb_finance_basis import API_FIELDS, normalize
from mdb_reconcile import csv_value, reconcile, require

FILES = ("quality.json", "projects.sqlite", "projects.csv", "country_year.csv")
CONTRACT = {"api": wb.API, "source_url": wb.SOURCE, "scope": wb.SCOPE,
            "amount_unit": wb.AMOUNT_UNIT, "source": "World Bank Projects & Operations"}
# Retain the original pilot label verbatim and compare only within the same convention.
PILOT_BASIS = ("current commitments at retrieval grouped by calendar approval year, "
               "not original approval amounts or disbursements")
FINANCE = {column: (basis, source) for basis, (column, source) in API_FIELDS.items()}
FIELDS = ("iso3", "approval_date", "status", *FINANCE, "title", "lending_instrument", "sector_raw_json")
COLUMNS = ("dataset_kind", "iso3", "project_id", "change_type", "field", "old_value",
           "new_value", "basis", "currency", "source_field", "old_observed_utc",
           "new_observed_utc", "old_version", "new_version", "old_source_url", "new_source_url")


@dataclass
class Snapshot:
    version: str
    kind: str
    meta: dict
    projects: dict
    coverage: dict
    component_checks: dict

    @property
    def observed(self):
        return datetime.fromisoformat(self.meta["retrieved_utc"]).astimezone(timezone.utc)

    def evidence(self):
        return {"version": self.version, "dataset_kind": self.kind, "coverage": self.coverage,
                "metadata": self.meta}


def validate(root, version, kind):
    """Audit the exact bytes to be retained, including metadata and both CSVs."""
    audit = reconcile(root, [])
    meta = json.loads((root / "quality.json").read_text(encoding="utf-8"))
    recent = meta["api"] == wb.RECENT_API
    contract = dict(CONTRACT, api=wb.RECENT_API, amount_unit=wb.RECENT_UNIT) if recent else CONTRACT
    require(all(meta[k] == v for k, v in contract.items()) and
            (meta["amount_basis"] == wb.AMOUNT_BASIS or not recent and meta["amount_basis"] == PILOT_BASIS),
            "Unsupported World Bank query or amount basis")
    start, end = meta["approval_year_start"], meta["approval_year_end"]
    require(1947 <= start <= end <= 2100, "Invalid approval window")
    codes = meta["countries"]
    require(codes and len(set(codes)) == len(codes) and set(codes) <= wb.COUNTRY_MAP.keys(),
            "Invalid requested countries")
    requested = {wb.COUNTRY_MAP[c] for c in codes}
    require(meta["quality"].keys() <= requested, "Unrequested country in extract")
    coverage = {}
    for iso in sorted(requested):
        q = meta["quality"].get(iso)
        if q is None:
            coverage[iso] = "missing_query_evidence"
            continue
        require(all(type(n) is int and n >= 0 for n in
                    (q["api_total"], q["included"], *q["excluded"].values())), "Invalid query counts")
        coverage[iso] = ("observed" if q["included"] else
                         "no_eligible_records" if q["api_total"] else "empty_api_result")
    with closing(sqlite3.connect((root / "projects.sqlite").as_uri() + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        rows = [dict(row) for row in con.execute("SELECT * FROM projects ORDER BY project_id")]
    require(rows, "Empty project extract")
    normalize(rows, [], meta["retrieved_utc"], meta["api"])
    if recent:
        observed = datetime.fromisoformat(meta["retrieved_utc"]).astimezone(timezone.utc).date()
        cutoff = date.fromisoformat(meta["query_cutoff"])
        require((start, end) == wb.RECENT_WINDOW and date(start, 1, 1) <= cutoff <= min(observed, date(end, 12, 31)),
                "Invalid recent query cutoff or window")
        stages = meta["approval_stages"]
        require(isinstance(stages, dict) and set(stages) == {r["project_id"] for r in rows}
                and all(s is None or isinstance(s, str) for s in stages.values()), "Stage coverage mismatch")
    for row in rows:
        pid = row["project_id"]
        require(re.fullmatch(r"P[0-9]+", pid) and row["source_url"] ==
                f"https://projects.worldbank.org/en/projects-operations/project-detail/{pid}",
                "Project identity or URL mismatch")
        approved = date.fromisoformat(row["approval_date"])
        if recent:
            require(approved <= cutoff, "Approval after query cutoff")
        require(approved.year == row["approval_year"] and start <= approved.year <= end,
                "Project outside approval window")
        require(row["title"].strip(), "Missing project title")
        json.loads(row["sector_raw_json"])
        require(row["status"] in ("active", "closed"), "Unsupported project status")
        require(all(row[k] is None or row[k] <= 10**15 for k in FINANCE), "Amount exceeds USD limit")
    return Snapshot(version, kind, meta, {r["project_id"]: r for r in rows}, coverage, audit["component_checks"])


def version_id(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return "wb-v1-" + digest.hexdigest()


def verify(path):
    path = Path(path)
    with path.open("rb") as stream, TemporaryDirectory() as temp:
        version = version_id(stream)
        require(path.name == version + ".zip", "Snapshot version/hash mismatch")
        root = Path(temp).resolve()
        with ZipFile(stream) as archive:
            require(sorted(archive.namelist()) == sorted(FILES), "Unexpected snapshot members")
            require(archive.comment in (b"public", b"synthetic"), "Unknown dataset kind")
            kind = archive.comment.decode("ascii")
            for name in FILES:
                with archive.open(name) as src, (root / name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        return validate(root, version, kind)


def seal(source, store, synthetic=False):
    """Publish an audited, content-addressed ZIP with atomic no-replace semantics."""
    source, store = Path(source), Path(store)
    store.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=store) as temp:
        draft = Path(temp) / "draft.zip"
        with ZipFile(draft, "w") as archive:
            archive.comment = b"synthetic" if synthetic else b"public"
            for name in FILES:
                # Fixed timestamps and member order make repeated seals reproducible.
                info = ZipInfo(name)
                info.compress_type = ZIP_DEFLATED
                with (source / name).open("rb") as src, archive.open(info, "w") as dst:
                    shutil.copyfileobj(src, dst)
        with draft.open("rb") as stream:
            filename = version_id(stream) + ".zip"
        staged = draft.rename(Path(temp) / filename)
        verify(staged)
        staged.chmod(0o444)
        target = store / filename
        try:
            os.link(staged, target)
        except FileExistsError:
            require(not target.is_symlink(), "Refusing snapshot symlink")
            verify(target)
        return target


def missing(field, value):
    if field == "sector_raw_json":
        return value is None or json.loads(value) in (None, [], {})
    return value is None or (isinstance(value, str) and not value.strip())


def approval_supported(snapshot, pid):
    # An active v3 row can still carry a negotiation stage and a provisional date.
    return (snapshot.meta["api"] != wb.RECENT_API or
            snapshot.meta["approval_stages"][pid] in ("Board Approved", "CD Approved", "RVP Approved"))


def compare(old, new):
    require(old.meta["api"] == new.meta["api"], "Cannot mix API versions")
    if old.meta["api"] == wb.RECENT_API:
        require(old.meta["query_cutoff"] <= new.meta["query_cutoff"], "Query cutoff went backwards")
    require(old.kind == new.kind, "Cannot mix synthetic and public snapshots")
    require(all(old.meta[k] == new.meta[k] for k in ("approval_year_start", "approval_year_end")),
            "Different approval windows")
    require(old.meta["amount_basis"] == new.meta["amount_basis"], "Different amount basis labels")
    require(old.observed < new.observed or old.version == new.version,
            "Expected chronological snapshots or an identical version")
    changes = []

    def emit(iso, event, field, before, after, pid=None):
        basis, source_field = FINANCE.get(field, (None, None))
        changes.append({
            "dataset_kind": old.kind, "iso3": iso, "project_id": pid, "change_type": event,
            "field": field, "old_value": before, "new_value": after, "basis": basis,
            "currency": "USD" if basis else None, "source_field": source_field,
            "old_observed_utc": old.meta["retrieved_utc"], "new_observed_utc": new.meta["retrieved_utc"],
            "old_version": old.version, "new_version": new.version,
            "old_source_url": old.projects[pid]["source_url"] if pid in old.projects else old.meta["api"],
            "new_source_url": new.projects[pid]["source_url"] if pid in new.projects else new.meta["api"],
        })

    comparable = []
    for iso in sorted(old.coverage.keys() | new.coverage.keys()):
        a = old.coverage.get(iso, "not_requested")
        b = new.coverage.get(iso, "not_requested")
        if a == b == "observed":
            comparable.append(iso)
        elif a != b:
            emit(iso, "coverage_changed", "coverage", a, b)

    # Match IDs globally first, so a country recoding cannot create two membership events.
    for pid in sorted(old.projects.keys() | new.projects.keys()):
        a, b = old.projects.get(pid), new.projects.get(pid)
        iso = (b or a)["iso3"]
        if any(r["iso3"] not in comparable for r in (a, b) if r):
            continue
        if a is None:
            approved = date.fromisoformat(b["approval_date"])
            event = ("new_approval" if approval_supported(new, pid) and
                     old.observed.date() < approved <= new.observed.date()
                     else "first_observed")
            emit(iso, event, "record", None, b, pid)
        elif b is None:
            emit(iso, "record_disappeared", "record", a, None, pid)
        else:
            for field in FIELDS:
                x, y = a[field], b[field]
                if x == y:
                    continue
                if missing(field, x):
                    if missing(field, y):
                        continue
                    event = "field_restored"
                elif missing(field, y):
                    event = "field_missing"
                elif field in FINANCE:
                    event = "amount_changed"
                elif field == "status":
                    event = "status_changed"
                else:
                    event = "field_changed"
                emit(iso, event, field, x, y, pid)
    return {"old": old.evidence(), "new": new.evidence(),
            "comparable_countries": comparable, "changes": changes}


def write_report(old, new, output):
    report = compare(verify(old), verify(new))
    output = Path(output)
    require(not output.exists(), "Use a new report directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "report"
        stage.mkdir()
        (stage / "changes.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        with (stage / "changes.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            for event in report["changes"]:
                writer.writerow({k: json.dumps(v, ensure_ascii=False, sort_keys=True)
                                 if isinstance(v, dict) else csv_value(v) for k, v in event.items()})
        stage.rename(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("seal", help="Archive a completed mdb_projects.py extract")
    capture.add_argument("source")
    capture.add_argument("--store", required=True)
    capture.add_argument("--synthetic", action="store_true", help="Label a test fixture")
    check = commands.add_parser("verify")
    check.add_argument("snapshot")
    diff = commands.add_parser("compare")
    diff.add_argument("old")
    diff.add_argument("new")
    diff.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        if args.command == "seal":
            print(seal(args.source, args.store, args.synthetic))
        elif args.command == "verify":
            print(json.dumps(verify(args.snapshot).evidence(), indent=2))
        else:
            report = write_report(args.old, args.new, args.output)
            print(json.dumps({"comparable_countries": report["comparable_countries"],
                              "events": len(report["changes"])}))
    except (OSError, ValueError, KeyError, sqlite3.Error, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
