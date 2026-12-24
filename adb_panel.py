"""ADB IATI country transaction panel with immutable source archives and explicit coverage."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from adb_projects import parse, summaries, require, LIMIT, ORG, TYPES, START, END
from mdb_projects import COUNTRY_MAP

SOURCE="https://bulk-data.iatistandard.org/asdb/asdb-{}.xml"
LICENSE="https://creativecommons.org/licenses/by/3.0/igo/"
TERMS="https://data.adb.org/terms-use-data"

def fetch(code):
    require(code in COUNTRY_MAP,"Unsupported country")
    with urlopen(Request(SOURCE.format(code.lower()),headers={"User-Agent":"IndependentResearchPortfolio/1.0"}),timeout=60) as r:
        u=urlsplit(r.geturl())
        require(u.scheme=="https" and u.hostname=="bulk-data.iatistandard.org","Unexpected source host")
        raw=r.read(LIMIT+1)
    require(len(raw)<=LIMIT,"Source exceeds size limit")
    return raw

def independent_audit(root):
    """Re-read archived XML and independently reconcile rows, counts and annual sums."""
    report, _ = audit_with_titles(root)
    return report


def audit_with_titles(root):
    """Return the audit and first title narrative per activity from the same verified XML."""
    titles = {}
    root=Path(root)
    meta=json.loads((root/"manifest.json").read_text())
    expected_activities=[]; expected_tx=[]; groups=defaultdict(list)
    for code,info in sorted(meta["countries"].items()):
        if info["status"]!="observed":
            require(info["status"]=="source_not_found" and not (root/"raw"/(code+".xml")).exists(),"Invalid missing-source status")
            continue
        raw=(root/"raw"/(code+".xml")).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==info["source_sha256"],"Raw XML hash mismatch")
        # Source already validated; refuse changed or unsafe XML before parsing.
        require(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(),"Unsafe XML")
        doc=ET.fromstring(raw.decode("utf-8-sig"))
        type_counts=Counter(); a_count=0; t_count=0
        for node in doc.findall("iati-activity"):
            aid=node.findtext("iati-identifier").strip()
            titles[aid] = (node.findtext("title/narrative") or "").strip() or None
            require(node.find("reporting-org").get("ref")==ORG,"Unexpected publisher")
            require([x.get("code") for x in node.findall("recipient-country")]==[code] and not node.findall("recipient-region"),"Country mismatch")
            status=node.find("activity-status")
            expected_activities.append((aid,COUNTRY_MAP[code],status.get("code") if status is not None else None,node.get("default-currency")))
            a_count+=1
            for i,tx in enumerate(node.findall("transaction"),1):
                kind=tx.find("transaction-type").get("code"); type_counts[kind]+=1
                if kind not in TYPES: continue
                v=tx.find("value"); day=tx.find("transaction-date").get("iso-date")
                cur=v.get("currency") or node.get("default-currency")
                val=Decimal(v.text.strip())
                expected_tx.append((aid,i,tx.get("ref"),kind,TYPES[kind],day,v.get("value-date"),cur,format(val,"f")))
                t_count+=1
                if START<=int(day[:4])<=END:
                    groups[(COUNTRY_MAP[code],int(day[:4]),kind,TYPES[kind],cur)].append((aid,val))
        require(a_count==info["activity_count"] and t_count==info["selected_transactions"] and dict(type_counts)==info["transaction_type_counts"],"Source count mismatch")
    db=(root/"adb_panel.sqlite").resolve()
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as c:
        require(c.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not c.execute("PRAGMA foreign_key_check").fetchall(),"Database integrity")
        require(c.execute("SELECT * FROM activities ORDER BY activity_id").fetchall()==sorted(expected_activities),"Activity reconciliation mismatch")
        require(c.execute("SELECT * FROM transactions ORDER BY activity_id,ordinal").fetchall()==sorted(expected_tx),"Transaction reconciliation mismatch")
    with localcontext() as ctx:
        ctx.prec=50
        expected=[{"iso3":k[0],"transaction_year":k[1],"transaction_type":k[2],"measure":k[3],"currency":k[4],
                   "transaction_count":len(g),"activity_count":len({a for a,v in g}),"negative_count":sum(v<0 for a,v in g),
                   "signed_reported_amount":format(sum((v for a,v in g),Decimal(0)),"f")} for k,g in sorted(groups.items())]
    with (root/"country_year_transactions.csv").open(newline="",encoding="utf-8") as f:
        actual=list(csv.DictReader(f))
    require(actual==[{k:str(v) for k,v in row.items()} for row in expected],"Annual summary reconciliation mismatch")
    require(len(expected_activities)==meta["activity_count"] and len(expected_tx)==meta["selected_transactions"],"Manifest totals mismatch")
    require(sum(r["transaction_count"] for r in expected)==meta["window_transactions"],"Window count mismatch")
    return {"status":"pass","source_hashes_verified":sum(v["status"]=="observed" for v in meta["countries"].values()),
            "activities_reconciled":len(expected_activities),"transactions_reconciled":len(expected_tx),"summary_rows":len(expected)}, titles

def build(output, countries=tuple(COUNTRY_MAP), getter=fetch):
    require(bool(countries) and len(set(countries))==len(countries) and set(countries)<=set(COUNTRY_MAP),"Invalid country selection")
    output=Path(output); require(not output.exists(),"Output exists; use a fresh directory")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        root=Path(temp)/"snapshot";root.mkdir();(root/"raw").mkdir()
        activities=[];transactions=[];annual=[];meta={};seen=set()
        for code in countries:
            try:
                raw=getter(code)
            except HTTPError as exc:
                if exc.code not in (404,410):raise
                meta[code]={"status":"source_not_found","http_status":exc.code,"source_url":SOURCE.format(code.lower()),"iso3":COUNTRY_MAP[code]}
                continue
            a,t,report=parse(raw,code,COUNTRY_MAP[code])
            ids={r[0] for r in a}
            require(not seen.intersection(ids),"Activity ID overlaps country files; no double count")
            seen.update(ids);activities.extend(a);transactions.extend(t)
            annual.extend({"iso3":COUNTRY_MAP[code],**r} for r in summaries(t))
            (root/"raw"/(code+".xml")).write_bytes(raw)
            meta[code]={"status":"observed","iso3":COUNTRY_MAP[code],"source_url":SOURCE.format(code.lower()),
                        "retrieved_utc":datetime.now(timezone.utc).isoformat(),**report}
        require(bool(activities),"No country data; refusing empty publication")
        annual.sort(key=lambda r:(r["iso3"],r["transaction_year"],r["transaction_type"],r["measure"],r["currency"]))
        report={"publisher":"Asian Development Bank","license":"CC BY 3.0 IGO","license_url":LICENSE,"terms":TERMS,
                "countries":meta,"requested_countries":len(countries),"observed_countries":sum(v["status"]=="observed" for v in meta.values()),
                "activity_count":len(activities),"selected_transactions":len(transactions),
                "window":[START,END],"window_transactions":sum(r["transaction_count"] for r in annual),
                "limitations":"Country-file coverage only; regional and special-fund exclusions; activities may represent instruments. No cross-currency or cross-type sums, missing years are not zero. Source-reported transactions, not net exposure or externally verified financial statements."}
        with sqlite3.connect(root/"adb_panel.sqlite") as c:
            c.execute("PRAGMA foreign_keys=ON")
            c.executescript("""
            CREATE TABLE activities(activity_id TEXT PRIMARY KEY,iso3 TEXT NOT NULL,status_code TEXT,default_currency TEXT);
            CREATE TABLE transactions(activity_id TEXT REFERENCES activities(activity_id),ordinal INTEGER,source_ref TEXT,type_code TEXT,measure TEXT,transaction_date TEXT,value_date TEXT,currency TEXT,signed_amount TEXT,PRIMARY KEY(activity_id,ordinal));
            CREATE INDEX tx_date ON transactions(transaction_date,type_code,currency);
            """)
            c.executemany("INSERT INTO activities VALUES(?,?,?,?)",activities)
            c.executemany("INSERT INTO transactions VALUES(?,?,?,?,?,?,?,?,?)",transactions)
        fields=["iso3","transaction_year","transaction_type","measure","currency","transaction_count","activity_count","negative_count","signed_reported_amount"]
        with (root/"country_year_transactions.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(annual)
        (root/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        report["audit"]=independent_audit(root)
        (root/"audit.json").write_text(json.dumps(report["audit"],indent=2)+"\n",encoding="utf-8")
        root.rename(output)
    print(json.dumps(report,indent=2,allow_nan=False))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--countries",nargs="+",choices=tuple(COUNTRY_MAP),default=list(COUNTRY_MAP))
    p.add_argument("--output",default="outputs/adb_panel")
    p.add_argument("--audit-only",action="store_true")
    a=p.parse_args()
    if a.audit_only: print(json.dumps(independent_audit(a.output),indent=2))
    else: build(a.output,tuple(a.countries))
