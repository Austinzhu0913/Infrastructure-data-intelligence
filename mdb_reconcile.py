"""Audit an archived World Bank project snapshot, without altering source values.

An original approval or later budget is not a same-date net commitment.
Differences are flags, not automatically corrected amounts.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def csv_value(value):
    if value is None:
        return ""
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@","\t","\r")):
        return "'" + value
    return str(value)


def nullable_sum(values):
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def reconcile(root, references):
    root = Path(root)
    meta = json.loads((root/"quality.json").read_text(encoding="utf-8"))
    db = (root/"projects.sqlite").resolve()
    require(db.is_file(), "Missing SQLite archive")
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as con:
        require(con.execute("PRAGMA integrity_check").fetchone()[0]=="ok","SQLite integrity failure")
        cursor = con.execute("SELECT * FROM projects ORDER BY project_id")
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
        embedded = {k:json.loads(v) for k,v in con.execute("SELECT key,value FROM metadata")}
    require(meta==embedded,"Database metadata differs from quality.json")
    actual_hash = hashlib.sha256(json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    require(actual_hash==meta["normalized_rows_sha256"],"Normalized row hash mismatch")
    require(len(rows)==meta["included_projects"],"Project count mismatch")
    expected_csv = [dict(zip(columns,map(csv_value,row))) for row in rows]
    require(expected_csv==read_csv(root/"projects.csv"),"Project CSV differs from SQLite")
    records = [dict(zip(columns,row)) for row in rows]
    index = {r["project_id"]:r for r in records}
    require(len(index)==len(records),"Duplicate project IDs")
    require(sum(r["current_total_usd"] is None for r in records)==meta["missing_total"],"Missing amount count mismatch")
    require(nullable_sum([r["current_total_usd"] for r in records])==meta["reported_current_total_usd"],"Aggregate mismatch")
    groups = {}
    countries = {}
    for r in records:
        groups.setdefault((r["iso3"],r["approval_year"]),[]).append(r)
        countries.setdefault(r["iso3"],[]).append(r)
    require(set(countries)=={c for c,q in meta["quality"].items() if q["included"]>0},"Country coverage mismatch")
    for c,q in meta["quality"].items():
        group=countries.get(c,[])
        require(len(group)==q["included"] and q["included"]+sum(q["excluded"].values())==q["api_total"],f"Country count mismatch: {c}")
    summary=[]
    for (c,y),group in sorted(groups.items()):
        missing=sum(r["current_total_usd"] is None for r in group)
        summary.append(dict(zip(("iso3","approval_year","project_count","projects_with_total","projects_missing_total",
            "reported_current_total_usd","reported_current_ibrd_usd","reported_current_ida_usd"),
            map(csv_value,(c,y,len(group),len(group)-missing,missing,
                nullable_sum([r["current_total_usd"] for r in group]),
                nullable_sum([r["current_ibrd_usd"] for r in group]),
                nullable_sum([r["current_ida_usd"] for r in group]))))))
    require(summary==read_csv(root/"country_year.csv"),"Country-year CSV mismatch")
    differences=[]
    incomplete=0
    for r in records:
        a,b,c=(r["current_total_usd"],r["current_ibrd_usd"],r["current_ida_usd"])
        if any(v is None for v in (a,b,c)):
            incomplete+=1
            continue
        delta=a-b-c
        if delta:
            differences.append({"project_id":r["project_id"],"iso3":r["iso3"],"api_total_usd":a,
                                "api_ibrd_usd":b,"api_ida_usd":c,"unexplained_field_difference_usd":delta})
    checks=[]
    for ref in references:
        require(ref["project_id"] in index,"Reference project not in archive")
        require(type(ref["amount_usd"]) is int and ref["amount_usd"]>=0,"Invalid reference amount")
        require(ref["basis"] in ("original_approval","later_net_ida_commitment","later_project_budget"),"Unknown comparison basis")
        r=index[ref["project_id"]]
        field="current_ida_usd" if ref["basis"]=="later_net_ida_commitment" else "current_total_usd"
        actual=r[field]
        diff=None if actual is None else actual-ref["amount_usd"]
        checks.append({**ref,"api_field":field,"api_amount_usd":actual,"difference_usd":diff,
                       "assessment":"missing_api" if diff is None else "same_number_different_basis" if diff==0 else "different_number_different_basis_review_required"})
    return {"archive_retrieved_utc":meta["retrieved_utc"],"normalized_rows_sha256":actual_hash,
            "internal_reconciliation":"pass","project_count":len(records),
            "country_totals":[{"iso3":c,"project_count":len(g),"api_total_usd":nullable_sum([r["current_total_usd"] for r in g])} for c,g in sorted(countries.items())],
            "api_total_usd":meta["reported_current_total_usd"],
            "component_checks":{"complete_triplets":len(records)-incomplete,"incomplete_triplets":incomplete,
                                "nonzero_differences":len(differences),"signed_difference_usd":sum(r["unexplained_field_difference_usd"] for r in differences),
                                "interpretation":"Total minus IBRD minus IDA is an unexplained field difference, not a confirmed co-financing amount."},
            "component_differences":differences,"external_reference_checks":checks,
            "external_validity":"not_established; selected cross-basis checks only, no same-date current net commitment verification"}


def run(artifact, references):
    artifact=Path(artifact)
    if artifact.is_dir():
        return reconcile(artifact,references)
    # Extract only the four expected root files; no arbitrary ZIP paths.
    with TemporaryDirectory() as d, ZipFile(artifact) as z:
        root=Path(d)
        for name in ("projects.sqlite","projects.csv","country_year.csv","quality.json"):
            (root/name).write_bytes(z.read(name))
        return reconcile(root,references)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact",required=True)
    p.add_argument("--references",default="examples/mdb_reference_checks.json")
    p.add_argument("--output",default="outputs/mdb_reconciliation.json")
    a=p.parse_args()
    result=run(a.artifact,json.loads(Path(a.references).read_text(encoding="utf-8")))
    output=Path(a.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="component_differences"},indent=2,allow_nan=False))
