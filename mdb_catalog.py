"""Build and search a local cross-MDB record catalog without pooling financing."""
import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import adb_panel
import aiib_projects
from mdb_finance_basis import API_FIELDS, normalize
from mdb_projects import COUNTRY_MAP
from mdb_reconcile import reconcile, require

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE records(
    institution TEXT NOT NULL, source_id TEXT NOT NULL,
    dataset_kind TEXT NOT NULL, record_type TEXT NOT NULL,
    iso3 TEXT, title TEXT, date_basis TEXT NOT NULL, review_flag TEXT,
    source_url TEXT NOT NULL, retrieved_utc TEXT NOT NULL, source_sha256 TEXT NOT NULL,
    status TEXT,
    PRIMARY KEY (institution, source_id)
);
CREATE TABLE observations(
    institution TEXT NOT NULL, source_id TEXT NOT NULL,
    ordinal INTEGER NOT NULL, basis TEXT NOT NULL, event_date TEXT NOT NULL,
    amount TEXT, currency TEXT,
    PRIMARY KEY (institution, source_id, basis, ordinal),
    FOREIGN KEY (institution, source_id) REFERENCES records
);
CREATE INDEX country ON records(iso3, institution);
CREATE INDEX events ON observations(institution, source_id, event_date, basis);
"""
RECORD = """INSERT INTO records (
    institution,source_id,dataset_kind,record_type,iso3,title,date_basis,review_flag,
    source_url,retrieved_utc,source_sha256
) VALUES (?,?,?,?,?,?,?,?,?,?,?)"""
WB_RECORD = "INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
OBSERVATION = "INSERT INTO observations VALUES (?,?,?,?,?,?,?)"
BASES = (*API_FIELDS, *adb_panel.TYPES.values(), aiib_projects.BASIS)


def read_only(path):
    return closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_world_bank(db, root):
    audit = reconcile(root, [])
    meta = read_json(root / "quality.json")
    with read_only(root / "projects.sqlite") as source:
        source.row_factory = sqlite3.Row
        projects = source.execute("SELECT * FROM projects ORDER BY project_id").fetchall()
    different = {row["project_id"] for row in audit["component_differences"]}
    dates = {}
    for row in projects:
        pid = row["project_id"]
        dates[pid] = row["approval_date"]
        flag = None
        if pid in different:
            flag = "component_difference"
        elif any(row[field] is None for field, _ in API_FIELDS.values()):
            flag = "incomplete_triplet"
        db.execute(WB_RECORD, ("WB", pid, "public", "project", row["iso3"], row["title"],
                            "approval", flag, row["source_url"], audit["archive_retrieved_utc"],
                            audit["normalized_rows_sha256"], row["status"]))
    fields = normalize(projects, [], meta["retrieved_utc"], meta["api"])
    db.executemany(OBSERVATION, (("WB", pid, 0, basis, dates[pid], amount, currency)
                                 for pid, basis, amount, currency, *_ in fields))
    return {"license": meta["dataset_license"], "hash_scope": "normalized project rows",
            "approval_window": [meta["approval_year_start"], meta["approval_year_end"]],
            "country_queries": meta["quality"], "component_checks": audit["component_checks"]}


def load_adb(db, root):
    manifest = read_json(root / "manifest.json")
    countries = manifest["countries"]
    require(set(countries) <= COUNTRY_MAP.keys(), "Unknown ADB country")
    sources = {}
    for code, info in countries.items():
        require(info["iso3"] == COUNTRY_MAP[code] and
                info["source_url"] == adb_panel.SOURCE.format(code.lower()), "ADB provenance mismatch")
        if info["status"] == "observed":
            require(datetime.fromisoformat(info["retrieved_utc"]).utcoffset() is not None,
                    "Missing ADB retrieval timezone")
            sources[info["iso3"]] = info
    require(len(countries) == manifest["requested_countries"] and
            len(sources) == manifest["observed_countries"], "ADB coverage mismatch")
    audit, titles = adb_panel.audit_with_titles(root)
    with read_only(root / "adb_panel.sqlite") as source:
        for aid, iso3, has_tx in source.execute("""
                SELECT activity_id, iso3, EXISTS(
                    SELECT 1 FROM transactions t WHERE t.activity_id = a.activity_id)
                FROM activities a ORDER BY activity_id"""):
            info = sources[iso3]
            db.execute(RECORD, ("ADB", aid, "public", "iati_activity", iso3, titles[aid],
                                "transaction", None if has_tx else "no_selected_transactions",
                                info["source_url"], info["retrieved_utc"], info["source_sha256"]))
        db.executemany(OBSERVATION, source.execute("""
            SELECT 'ADB', activity_id, ordinal, measure, transaction_date, signed_amount, currency
            FROM transactions ORDER BY activity_id, ordinal"""))
    return {"license": manifest["license"], "hash_scope": "country XML", "audit": audit,
            "country_files": {info["iso3"]: info["status"] for info in countries.values()}}


def load_aiib(db, path, standalone):
    rows, meta = aiib_projects.prepare(read_json(path))
    require(standalone or meta["dataset_kind"] != "synthetic",
            "Use a separate catalog for synthetic AIIB records")
    for row in rows:
        pid, _, iso3, _, _, approved, _, _, currency, _, amount, basis, url, _, mismatch = row
        db.execute(RECORD, ("AIIB", pid, meta["dataset_kind"], "project", iso3, None,
                            "approval", "url_year_mismatch" if mismatch else None,
                            url, meta["retrieved_utc"], meta["normalized_rows_sha256"]))
        db.execute(OBSERVATION, ("AIIB", pid, 0, basis, approved, amount, currency))
    # Keep user-provided permission evidence in the original private envelope.
    return {"hash_scope": "normalized project rows",
            **{k: meta[k] for k in ("dataset_kind", "rights_verification", "publication_policy",
                                    "missing_amounts", "unallocated_member_records")}}


def build(output, *, wb=None, adb=None, aiib=None):
    require(wb or adb or aiib, "Supply at least one source")
    output = Path(output)
    require(not output.exists(), "Use a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {}
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "catalog"
        stage.mkdir(mode=0o700)
        with closing(sqlite3.connect(stage / "catalog.sqlite")) as db, db:
            db.executescript(SCHEMA)
            if wb:
                report["WB"] = load_world_bank(db, Path(wb))
            if adb:
                report["ADB"] = load_adb(db, Path(adb))
            if aiib:
                report["AIIB"] = load_aiib(db, aiib, not (wb or adb))
            for institution, info in report.items():
                for table in ("records", "observations"):
                    info[table] = db.execute(f"SELECT COUNT(*) FROM {table} WHERE institution=?",
                                             (institution,)).fetchone()[0]
                info["review_flags"] = dict(db.execute("""
                    SELECT review_flag, COUNT(*) FROM records
                    WHERE institution=? AND review_flag IS NOT NULL GROUP BY review_flag""",
                    (institution,)))
            require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                    and not db.execute("PRAGMA foreign_key_check").fetchall(), "Catalog integrity failure")
        (stage / "coverage.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                             encoding="utf-8")
        stage.rename(output)
    return report


def search(catalog, *, institution=None, iso3=None, year=None, source_id=None, text=None,
           basis=None, flagged=False, details=False, counts=False, limit=20, offset=0):
    """Return records, matching observations or per-source counts. Never sum amounts."""
    require(not (details and counts), "Choose details or counts")
    require(1 <= limit <= 1000 and offset >= 0, "Expected limit 1..1000 and nonnegative offset")
    clauses, params = [], []
    for column, value in (("r.institution", institution), ("r.iso3", iso3),
                          ("r.source_id", source_id), ("o.basis", basis)):
        if value is not None:
            clauses.append(column + " = ?")
            params.append(value)
    if year is not None:
        require(1 <= year <= 9999, "Invalid year")
        clauses.append("o.event_date BETWEEN ? AND ?")
        params.extend([f"{year:04d}-01-01", f"{year:04d}-12-31"])
    if text:
        clauses.append("(instr(lower(r.title), lower(?)) OR instr(lower(r.source_id), lower(?)))")
        params.extend([text, text])
    if flagged:
        clauses.append("r.review_flag IS NOT NULL")
    where = " AND ".join(clauses) or "1"
    group = ""
    if counts:
        fields = """r.institution, r.dataset_kind, r.record_type, r.date_basis,
                    COUNT(DISTINCT r.source_id) AS records, COUNT(o.basis) AS observations"""
        join = "LEFT JOIN"
        group = "GROUP BY r.institution, r.dataset_kind, r.record_type, r.date_basis"
        order = "r.institution"
    elif details:
        fields = "r.*, o.basis, o.event_date, o.ordinal, o.amount, o.currency"
        join = "JOIN"
        order = "r.institution, r.source_id, o.event_date, o.ordinal, o.basis"
    else:
        fields = "r.*, COUNT(o.basis) AS matching_observations"
        group = "GROUP BY r.institution, r.source_id"
        join = "LEFT JOIN"
        order = "r.institution, r.source_id"
    sql = f"""SELECT {fields} FROM records r
              {join} observations o USING(institution, source_id)
              WHERE {where} {group} ORDER BY {order} LIMIT ? OFFSET ?"""
    with read_only(Path(catalog) / "catalog.sqlite") as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, [*params, limit, offset])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    create.add_argument("--wb", help="World Bank project snapshot directory")
    create.add_argument("--adb", help="ADB panel directory including raw XML")
    create.add_argument("--aiib", help="Local AIIB input JSON envelope")
    create.add_argument("--output", required=True, help="Fresh local directory")
    query = commands.add_parser("search")
    query.add_argument("catalog")
    query.add_argument("--institution", choices=("WB", "ADB", "AIIB"))
    query.add_argument("--iso3", type=str.upper)
    query.add_argument("--year", type=int, help="Approval year for WB/AIIB, transaction year for ADB")
    query.add_argument("--source-id")
    query.add_argument("--text", help="Literal title or source ID substring")
    query.add_argument("--basis", choices=BASES)
    query.add_argument("--flagged", action="store_true")
    mode = query.add_mutually_exclusive_group()
    mode.add_argument("--counts", action="store_true", help="Counts by institution and date basis")
    mode.add_argument("--details", action="store_true", help="One row per matching observation")
    query.add_argument("--limit", type=int, default=20)
    query.add_argument("--offset", type=int, default=0)
    args = vars(parser.parse_args())
    operation = build if args.pop("command") == "build" else search
    try:
        result = operation(**args)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
