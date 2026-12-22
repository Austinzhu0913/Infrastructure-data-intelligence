"""Typed financing observations and guarded aggregation of one audited MDB snapshot.

An API retrieval timestamp is not a financial effective date. Reference evidence
is descriptive and may never be substituted for API fields or summed with them.
"""
import argparse
from collections import Counter
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile
from mdb_reconcile import reconcile, require
from mdb_projects import write_csv

API_FIELDS = {
    "api_reported_total": ("current_total_usd", "curr_total_commitment"),
    "api_reported_ibrd": ("current_ibrd_usd", "curr_ibrd_commitment"),
    "api_reported_ida": ("current_ida_usd", "curr_ida_commitment"),
}
REFERENCE_BASES = {"original_approval", "later_net_ida_commitment", "later_project_budget"}
SCHEMA = """
CREATE TABLE projects(
  project_id TEXT PRIMARY KEY, iso3 TEXT NOT NULL, approval_year INTEGER NOT NULL
);
CREATE TABLE observations(
  observation_id INTEGER PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(project_id),
  basis TEXT NOT NULL,
  amount_usd INTEGER CHECK(amount_usd IS NULL OR amount_usd >= 0),
  currency TEXT NOT NULL CHECK(currency='USD'),
  source_kind TEXT NOT NULL CHECK(source_kind IN ('api','document')),
  source_url TEXT NOT NULL,
  source_field TEXT,
  retrieved_utc TEXT,
  reference_date TEXT,
  date_precision TEXT CHECK(date_precision IN ('day','month') OR date_precision IS NULL),
  financial_effective_date TEXT,
  note TEXT NOT NULL,
  CHECK((source_kind='api' AND source_field IS NOT NULL AND retrieved_utc IS NOT NULL
    AND reference_date IS NULL AND date_precision IS NULL)
    OR (source_kind='document' AND source_field IS NULL AND retrieved_utc IS NULL
    AND reference_date IS NOT NULL AND date_precision IS NOT NULL)),
  CHECK(financial_effective_date IS NULL),
  UNIQUE(project_id,basis,source_kind,source_url,reference_date)
);
CREATE UNIQUE INDEX unique_api_basis ON observations(project_id,basis) WHERE source_kind='api';
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
"""
COLS = ("project_id","basis","amount_usd","currency","source_kind","source_url","source_field",
        "retrieved_utc","reference_date","date_precision","financial_effective_date","note")


def precision(value):
    require(isinstance(value,str),"Reference date must be a string")
    if re.fullmatch(r"\d{4}-\d{2}",value):
        date.fromisoformat(value+"-01")
        return "month"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        date.fromisoformat(value)
        return "day"
    raise ValueError("Reference date must be ISO month or day")


def official_url(value):
    require(isinstance(value,str),"Invalid source URL")
    u=urlsplit(value)
    require(u.scheme=="https" and u.hostname in {"www.worldbank.org","documents1.worldbank.org",
            "projects.worldbank.org","search.worldbank.org"} and not u.username and not u.password
            and u.port is None,"Expected official HTTPS World Bank source")
    return value


def normalize(projects, references, retrieved_utc, api_url):
    """Return one observation per source field or dated document reference."""
    dt=datetime.fromisoformat(retrieved_utc)
    require(dt.utcoffset() is not None,"Retrieval timestamp must be timezone-aware")
    official_url(api_url)
    indexed={r["project_id"]:r for r in projects}
    require(len(indexed)==len(projects),"Duplicate project")
    observations=[]
    for pid,r in sorted(indexed.items()):
        for basis,(field,source_field) in API_FIELDS.items():
            v=r[field]
            require(v is None or type(v) is int and v>=0,"Invalid API amount")
            observations.append((pid,basis,v,"USD","api",api_url,source_field,retrieved_utc,
                                 None,None,None,"API field label only; effective date unverified"))
    seen=set()
    for ref in references:
        pid,basis,amount,when,source= (ref[k] for k in ("project_id","basis","amount_usd","as_of","source"))
        require(pid in indexed,"Reference project absent")
        require(basis in REFERENCE_BASES,"Unsupported documentary basis")
        require(type(amount) is int and amount>=0,"Invalid documentary amount")
        granularity=precision(when)
        official_url(source)
        key=(pid,basis,when,source)
        require(key not in seen,"Duplicate documentary observation")
        seen.add(key)
        observations.append((pid,basis,amount,"USD","document",source,None,None,when,granularity,None,
                             ref["note"]))
    return observations


def summarize(con, basis, iso3=None):
    """Only a single API field from this snapshot can be summed, never documents.

    This is an arithmetic field total, not a verified commitment or exposure.
    """
    require(isinstance(basis,str) and basis in API_FIELDS,"Select exactly one API basis; documentary sums prohibited")
    where="WHERE o.source_kind='api' AND o.basis=?"
    params=[basis]
    if iso3 is not None:
        where+=" AND p.iso3=?"
        params.append(iso3)
    sql="""SELECT COUNT(*),COUNT(o.amount_usd),SUM(o.amount_usd),COUNT(DISTINCT o.retrieved_utc)
        FROM observations o JOIN projects p USING(project_id) """+where
    n,reported,total,vintages=con.execute(sql,params).fetchone()
    require(vintages<=1,"Mixed retrieval snapshots")
    return {"basis":basis,"iso3":iso3,"project_count":n,"reported_count":reported,
            "missing_count":n-reported,"api_field_sum_usd":total,
            "interpretation":"arithmetic source-field sum, not verified net exposure"}


def build(root, references, output):
    root=Path(root)
    audit=reconcile(root,references)
    meta=json.loads((root/"quality.json").read_text(encoding="utf-8"))
    db=(root/"projects.sqlite").resolve()
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as con:
        con.row_factory=sqlite3.Row
        projects=[dict(r) for r in con.execute("SELECT * FROM projects ORDER BY project_id")]
    rows=normalize(projects,references,meta["retrieved_utc"],meta["api"])
    out=Path(output)
    out.mkdir(parents=True,exist_ok=True)
    target=out/"finance_basis.sqlite"
    require(not target.exists(),"Use a new output directory to avoid overwriting a snapshot")
    tmp=out/"finance_basis.sqlite.tmp"
    require(not tmp.exists(),"Temporary database already exists")
    try:
        with sqlite3.connect(tmp) as con:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO projects VALUES(?,?,?)",
                [(r["project_id"],r["iso3"],r["approval_year"]) for r in projects])
            con.executemany("INSERT INTO observations("+",".join(COLS)+") VALUES("+",".join("?" for _ in COLS)+")",rows)
            report={"schema_version":1,"source_snapshot_sha256":audit["normalized_rows_sha256"],
                    "retrieved_utc":meta["retrieved_utc"],"project_count":len(projects),
                    "observations":len(rows),"by_basis":dict(sorted(Counter(r[1] for r in rows).items())),
                    "api_observations":sum(r[4]=="api" for r in rows),
                    "documentary_observations":sum(r[4]=="document" for r in rows),
                    "verified_financial_effective_dates":0,
                    "documented_projects":len({r[0] for r in rows if r[4]=="document"}),
                    "api_summaries":[summarize(con,b) for b in API_FIELDS],
                    "country_api_summaries":[summarize(con,b,c) for c in sorted({r["iso3"] for r in projects}) for b in API_FIELDS],
                    "component_difference_projects":audit["component_checks"]["nonzero_differences"],
                    "aggregation_policy":"single API basis and one retrieval snapshot only; no documentary sums or mixed-basis totals",
                    "external_validity":"not established; all source financial effective dates unknown"}
            require(report["api_summaries"][0]["api_field_sum_usd"]==audit["api_total_usd"],"Total reconciliation failure")
            con.executemany("INSERT INTO metadata VALUES(?,?)",[(k,json.dumps(v)) for k,v in report.items()])
            require(con.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Ledger integrity failure")
            require(not con.execute("PRAGMA foreign_key_check").fetchall(),"Ledger foreign key failure")
            write_csv(out/"financing_observations.csv",con.execute(
                "SELECT "+",".join(COLS)+" FROM observations ORDER BY project_id,basis,source_kind,source_url,reference_date"))
        tmp.replace(target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    (out/"finance_basis_report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report


def run(artifact,references,output):
    artifact=Path(artifact)
    if artifact.is_dir():
        return build(artifact,references,output)
    with TemporaryDirectory() as d, ZipFile(artifact) as z:
        root=Path(d)
        for name in ("projects.sqlite","projects.csv","country_year.csv","quality.json"):
            (root/name).write_bytes(z.read(name))
        return build(root,references,output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact",required=True)
    p.add_argument("--references",default="examples/mdb_reference_checks.json")
    p.add_argument("--output",default="outputs/finance_basis")
    a=p.parse_args()
    run(a.artifact,json.loads(Path(a.references).read_text(encoding="utf-8")),a.output)
