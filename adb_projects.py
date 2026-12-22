"""ADB Bangladesh IATI transaction pilot (source-reported, not approval cohorts).

Uses the official IATI Bulk Data Service. Preserves activity IDs (which can
represent individual financing instruments), signed values and native currency.
No FX conversion, inferred net exposure, or cross-bank sums.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

URL="https://bulk-data.iatistandard.org/asdb/asdb-bd.xml"
CATALOG="https://data.adb.org/dataset/adb-projects-bangladesh"
LICENSE="https://creativecommons.org/licenses/by/3.0/igo/"
ORG="XM-DAC-46004"
LIMIT=40_000_000
TYPES={"2":"outgoing_commitment","3":"disbursement"}
START,END=2020,2024

def require(ok,message):
    if not ok: raise ValueError(message)

def fetch():
    with urlopen(Request(URL,headers={"User-Agent":"IndependentResearchPortfolio/1.0"}),timeout=60) as r:
        u=urlsplit(r.geturl())
        require(u.scheme=="https" and u.hostname=="bulk-data.iatistandard.org","Unexpected source host")
        raw=r.read(LIMIT+1)
    require(len(raw)<=LIMIT,"Source exceeds size limit")
    return raw

def iso_date(value):
    require(isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value) is not None,"Invalid date")
    return date.fromisoformat(value).isoformat()

def amount(value):
    require(isinstance(value,str) and re.fullmatch(r"[+-]?\d{1,20}(?:\.\d{1,10})?",value.strip()) is not None,"Invalid transaction amount")
    try: x=Decimal(value.strip())
    except InvalidOperation as exc: raise ValueError("Invalid amount") from exc
    require(x.is_finite(),"Nonfinite value")
    return format(x,"f")

def parse(raw, country="BD", iso3="BGD"):
    require(len(raw)<=LIMIT,"Source exceeds size limit")
    # The publisher supplies UTF-8 XML. Reject DTD/entity declarations before parse.
    text=raw.decode("utf-8-sig")
    require(not re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I),"DTD/entity declarations prohibited")
    root=ET.fromstring(text)
    require(root.tag=="iati-activities" and root.get("version")=="2.03","Unsupported IATI document")
    generated=root.get("generated-datetime")
    require(bool(generated) and datetime.fromisoformat(generated).utcoffset() is not None,"Missing source generation timestamp")
    activities=[];transactions=[];seen=set();counts=Counter();non_selected=Counter()
    for act in root.findall("iati-activity"):
        aid=(act.findtext("iati-identifier") or "").strip()
        require(aid.startswith(ORG+"-") and aid not in seen,"Invalid or duplicate activity ID")
        seen.add(aid)
        org=act.find("reporting-org")
        require(org is not None and org.get("ref")==ORG,"Unexpected publisher")
        require([r.get("code") for r in act.findall("recipient-country")]==[country] and not act.findall("recipient-region"),f"Not a single {country} activity")
        status=act.find("activity-status")
        status_code=status.get("code") if status is not None else None
        activities.append((aid,iso3,status_code,act.get("default-currency")))
        for ordinal,tx in enumerate(act.findall("transaction"),1):
            kind=tx.find("transaction-type")
            require(kind is not None and bool(kind.get("code")),"Missing transaction type")
            code=kind.get("code");counts[code]+=1
            if code not in TYPES:
                non_selected[code]+=1;continue
            dt=tx.find("transaction-date");v=tx.find("value")
            require(dt is not None and v is not None,"Missing date or value")
            day=iso_date(dt.get("iso-date"));vd=iso_date(v.get("value-date"))
            cur=v.get("currency") or act.get("default-currency")
            require(isinstance(cur,str) and re.fullmatch(r"[A-Z]{3}",cur) is not None,"Missing or invalid currency")
            val=amount(v.text)
            transactions.append((aid,ordinal,tx.get("ref"),code,TYPES[code],day,vd,cur,val))
    require(bool(activities) and bool(transactions),"Empty source")
    require(len(transactions)+sum(non_selected.values())==sum(counts.values()),"Transaction count mismatch")
    return activities,transactions,{"source_generated_datetime":generated,"source_sha256":hashlib.sha256(raw).hexdigest(),
        "activity_count":len(activities),"transaction_type_counts":dict(sorted(counts.items())),
        "excluded_type_counts":dict(sorted(non_selected.items())),"selected_transactions":len(transactions)}

def summaries(transactions):
    """Group by transaction year, type and currency, not activity approval date."""
    groups=defaultdict(list)
    for t in transactions:
        year=int(t[5][:4])
        if START<=year<=END: groups[(year,t[3],t[4],t[7])].append(t)
    rows=[]
    with localcontext() as ctx:
        ctx.prec=50
        for (year,code,label,cur),group in sorted(groups.items()):
            values=[Decimal(t[8]) for t in group]
            rows.append({"transaction_year":year,"transaction_type":code,"measure":label,"currency":cur,
                "transaction_count":len(group),"activity_count":len({t[0] for t in group}),
                "negative_count":sum(v<0 for v in values),
                "signed_reported_amount":format(sum(values,Decimal(0)),"f")})
    return rows

def build(raw,output):
    activities,transactions,report=parse(raw)
    rows=summaries(transactions)
    report.update({"dataset":"ADB IATI Bangladesh activity file","publisher":"Asian Development Bank",
        "source_url":URL,"catalog_url":CATALOG,"license":"CC BY 3.0 IGO","license_url":LICENSE,
        "retrieved_utc":datetime.now(timezone.utc).isoformat(),
        "summary_window":[START,END],"summary_rows":rows,
        "summary_transaction_count":sum(r["transaction_count"] for r in rows),
        "limitations":"Activity IDs may represent financing instruments; counts are not unique projects. Signed reported transactions grouped by transaction year, not approval year. Commitments and disbursements are separate measures, not net exposure; no FX conversion or cross-bank totals. Other transaction types counted but excluded. Source revisions may change figures."})
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    with sqlite3.connect(out/"adb_iati.sqlite") as c:
        c.execute("PRAGMA foreign_keys=ON")
        c.executescript("""
        CREATE TABLE activities(activity_id TEXT PRIMARY KEY,iso3 TEXT NOT NULL,status_code TEXT,default_currency TEXT);
        CREATE TABLE transactions(activity_id TEXT REFERENCES activities(activity_id),ordinal INTEGER,source_ref TEXT,
            type_code TEXT,measure TEXT,transaction_date TEXT,value_date TEXT,currency TEXT,signed_amount TEXT,
            PRIMARY KEY(activity_id,ordinal));
        CREATE INDEX transaction_year_type ON transactions(transaction_date,type_code,currency);
        CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        """)
        c.executemany("INSERT INTO activities VALUES(?,?,?,?)",activities)
        c.executemany("INSERT INTO transactions VALUES(?,?,?,?,?,?,?,?,?)",transactions)
        c.executemany("INSERT INTO metadata VALUES(?,?)",[(k,json.dumps(v)) for k,v in report.items()])
        require(c.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not c.execute("PRAGMA foreign_key_check").fetchall(),"SQLite integrity failure")
        require(c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]==len(transactions),"SQLite count mismatch")
    with (out/"annual_transactions.csv").open("w",encoding="utf-8",newline="") as f:
        fields=["transaction_year","transaction_type","measure","currency","transaction_count","activity_count","negative_count","signed_reported_amount"]
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    (out/"quality.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",help="Previously downloaded original XML")
    p.add_argument("--output",default="outputs/adb_iati")
    a=p.parse_args()
    raw=Path(a.input).read_bytes() if a.input else fetch()
    build(raw,a.output)
