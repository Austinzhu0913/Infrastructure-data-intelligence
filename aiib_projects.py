"""Offline import of explicitly authorized AIIB project metadata, or synthetic fixtures.

No network requests. No AIIB source data bundled. User-supplied rights declarations
are recorded, not independently authenticated. Outputs are for local research only.
"""
import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

BASIS = "aiib_reported_approved_funding"
UNITS = {"unit": Decimal(1), "million": Decimal(1000000), "billion": Decimal(1000000000)}
SOURCE_FIELDS = ("project_id","member","iso3","sector","financing_type","approval_date",
                 "amount","currency","unit","source_url")
SCHEMA = """
CREATE TABLE projects (
 project_id TEXT PRIMARY KEY, member TEXT NOT NULL, iso3 TEXT,
 sector TEXT NOT NULL, financing_type TEXT NOT NULL, approval_date TEXT NOT NULL,
 approval_year INTEGER NOT NULL, source_amount TEXT, currency TEXT, source_unit TEXT,
 amount_currency_units TEXT, amount_basis TEXT NOT NULL,
 source_url TEXT NOT NULL, url_year INTEGER, url_year_mismatch INTEGER,
 CHECK((source_amount IS NULL AND currency IS NULL AND source_unit IS NULL AND amount_currency_units IS NULL)
 OR (source_amount IS NOT NULL AND currency IS NOT NULL AND source_unit IS NOT NULL AND amount_currency_units IS NOT NULL))
);
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonblank(value, name):
    require(isinstance(value,str) and bool(value.strip()),f"Invalid {name}")
    return value.strip()


def source_url(value, synthetic):
    u=urlsplit(nonblank(value,"source_url"))
    require(u.scheme=="https" and not u.username and not u.password and u.port is None,
            "Expected plain HTTPS source URL")
    if synthetic:
        require(u.hostname=="example.invalid","Synthetic records must use example.invalid")
        return None
    require(u.hostname in {"www.aiib.org","aiib.org"},"Expected official AIIB domain")
    match=re.fullmatch(r"/en/projects/details/(\d{4})/approved/[^/]+\.html",u.path)
    require(match is not None,"Expected approved-project detail URL")
    return int(match.group(1))


def normalize_amount(amount,currency,unit):
    if amount is None:
        require(currency is None and unit is None,"Missing amount requires null currency and unit")
        return None
    require(isinstance(amount,str) and re.fullmatch(r"\d{1,15}(?:\.\d{1,6})?",amount) is not None,
            "Amount must be a decimal string without separators or qualifiers")
    require(isinstance(currency,str) and re.fullmatch(r"[A-Z]{3}",currency) is not None,
            "Expected three-letter uppercase currency label")
    require(isinstance(unit,str) and unit in UNITS,"Unknown source amount unit")
    try:
        value=Decimal(amount)*UNITS[unit]
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc
    require(value.is_finite() and 0<=value<=Decimal("1e18"),"Amount out of range")
    return format(value.normalize(),"f")


def normalize(record, synthetic, retrieved_date):
    require(isinstance(record,dict) and set(record)==set(SOURCE_FIELDS)|{"status"},
            "Unexpected project record schema")
    pid=nonblank(record["project_id"],"project_id")
    pattern=r"SYN-\d{3,}" if synthetic else r"\d{6}"
    require(re.fullmatch(pattern,pid) is not None,"Invalid project identifier")
    require(record["status"]=="Approved","Only explicitly approved projects accepted")
    member=nonblank(record["member"],"member")
    iso=record["iso3"]
    require(iso is None or isinstance(iso,str) and re.fullmatch(r"[A-Z]{3}",iso) is not None,
            "Expected ISO3 or null; no inferred country allocation")
    sector=nonblank(record["sector"],"sector")
    ft=record["financing_type"]
    require(ft in ("Sovereign","Nonsovereign"),"Unsupported financing type")
    raw_date=record["approval_date"]
    require(isinstance(raw_date,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",raw_date) is not None,
            "Approval date must be an explicit ISO date")
    approved=date.fromisoformat(raw_date)
    require(approved<=retrieved_date,"Approval date later than retrieval date")
    url_year=source_url(record["source_url"],synthetic)
    amount=normalize_amount(record["amount"],record["currency"],record["unit"])
    return (pid,member,iso,sector,ft,approved.isoformat(),approved.year,record["amount"],
            record["currency"],record["unit"],amount,BASIS,record["source_url"],url_year,
            None if url_year is None else int(url_year!=approved.year))


def prepare(payload):
    require(isinstance(payload,dict) and set(payload)=={"dataset_kind","retrieved_utc","rights_basis","rights_reference","projects"},
            "Unexpected dataset envelope")
    kind=payload["dataset_kind"]
    require(kind in ("synthetic","authorized_local"),"Explicit synthetic or authorized-local declaration required")
    synthetic=kind=="synthetic"
    rights=nonblank(payload["rights_basis"],"rights_basis")
    ref=nonblank(payload["rights_reference"],"rights_reference")
    if not synthetic:
        require(len(rights)>=20 and len(ref)>=8,"Record specific permission scope and evidence reference")
    dt=datetime.fromisoformat(payload["retrieved_utc"])
    require(dt.utcoffset() is not None,"Timezone-aware retrieval timestamp required")
    projects=payload["projects"]
    require(isinstance(projects,list) and bool(projects),"Nonempty project list required")
    rows=sorted(normalize(r,synthetic,dt.date()) for r in projects)
    require(len({r[0] for r in rows})==len(rows),"Duplicate project identifier")
    report={"dataset_kind":kind,"rights_basis":rights,"rights_reference":ref,
            "rights_verification":"user-declared; not independently verified",
            "publication_policy":"local research only; do not upload output without separate rights review",
            "retrieved_utc":payload["retrieved_utc"],"project_count":len(rows),
            "by_approval_year":dict(sorted(Counter(str(r[6]) for r in rows).items())),
            "by_financing_type":dict(sorted(Counter(r[4] for r in rows).items())),
            "reported_currency_counts":dict(sorted(Counter(r[8] for r in rows if r[8] is not None).items())),
            "missing_amounts":sum(r[10] is None for r in rows),
            "unallocated_member_records":sum(r[2] is None for r in rows),
            "url_year_mismatches":sum(r[14]==1 for r in rows),
            "amount_basis":BASIS,
            "normalized_rows_sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()).hexdigest(),
            "limitations":"No FX, commitment/disbursement inference, sector allocation, exhaustive coverage claim or cross-MDB amount aggregation. Currency and ISO3 labels are format-checked, not registry-validated."}
    return rows,report


def build(payload,output):
    rows,report=prepare(payload)
    out=Path(output)
    # Require a fresh directory; never overwrite an earlier source snapshot.
    out.mkdir(parents=True,exist_ok=False)
    db=out/"aiib_projects.sqlite"
    with sqlite3.connect(db) as con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO projects VALUES("+",".join("?" for _ in rows[0])+")",rows)
        con.executemany("INSERT INTO metadata VALUES(?,?)",[(k,json.dumps(v)) for k,v in report.items()])
        require(con.execute("PRAGMA integrity_check").fetchone()[0]=="ok","SQLite integrity failure")
    (out/"quality.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    # Do not print user-supplied rights evidence or individual source records.
    print(json.dumps({k:report[k] for k in ("dataset_kind","project_count","missing_amounts","unallocated_member_records","url_year_mismatches","reported_currency_counts")},indent=2))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True,help="Local JSON envelope; synthetic or explicitly authorized")
    p.add_argument("--output",default="outputs/aiib_local")
    a=p.parse_args()
    build(json.loads(Path(a.input).read_text(encoding="utf-8")),a.output)
