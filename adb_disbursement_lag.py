"""First reported positive commitment to first reported positive disbursement.

Fixed 365-day follow-up; unit is a published IATI activity, not a unique project.
No causal, performance-ranking, or actual cash-receipt claim.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median

from adb_panel import independent_audit, require
from mdb_projects import COUNTRY_MAP

HASH="22d690717bec32685290238345b83bc251b89b318210a64a4c0c40468a3e585a"
START, END=2020, 2024
CUTOFF=date(2025,12,31)
HORIZONS=(30,90,180,365)


def activity_result(aid,iso3,transactions):
    """Transactions are (type_code, transaction_date, currency, signed_amount)."""
    parsed=[]
    for kind,day,currency,amount in transactions:
        require(kind in ("2","3"),"Unexpected type")
        d=date.fromisoformat(day)
        v=Decimal(amount)
        require(v.is_finite(),"Nonfinite transaction")
        if d<=CUTOFF:
            parsed.append((kind,d,currency,v))
    commits=sorted((d,c) for k,d,c,v in parsed if k=="2" and v>0)
    paid=sorted((d,c) for k,d,c,v in parsed if k=="3" and v>0)
    row={"activity_id":aid,"iso3":iso3,"cohort_year":None,
         "first_positive_commitment":None,"first_positive_disbursement":None,
         "lag_days":None,"status":None,
         "zero_disbursement_records":sum(k=="3" and v==0 for k,d,c,v in parsed),
         "negative_disbursement_records":sum(k=="3" and v<0 for k,d,c,v in parsed)}
    if not commits:
        row["status"]="no_positive_commitment"
        return row
    start=commits[0][0]
    row.update(cohort_year=start.year,first_positive_commitment=start.isoformat())
    if not START<=start.year<=END:
        row["status"]="outside_cohort"
        return row
    require(start+timedelta(days=max(HORIZONS))<=CUTOFF,"Incomplete follow-up window")
    # Conservative exclusions: cannot infer which instrument or currency a payout serves.
    if paid and paid[0][0]<start:
        row["status"]="precommitment_positive_disbursement"
        return row
    if len({c for d,c in commits+paid})!=1:
        row["status"]="mixed_positive_transaction_currencies"
        return row
    row["status"]="eligible"
    if paid:
        row["first_positive_disbursement"]=paid[0][0].isoformat()
        row["lag_days"]=(paid[0][0]-start).days
    return row


def summarize(rows):
    eligible=[r for r in rows if r["status"]=="eligible"]
    lags=[r["lag_days"] for r in eligible if r["lag_days"] is not None]
    n=len(eligible)
    hits={str(h):sum(d<=h for d in lags) for h in HORIZONS}
    within=[d for d in lags if d<=365]
    return {"eligible_activities":n,
            "reported_event_counts":hits,
            "reported_event_pct":{k:round(v*100/n,2) if n else None for k,v in hits.items()},
            "no_positive_event_within_365":n-hits["365"],
            "first_event_after_365_by_cutoff":sum(d>365 for d in lags),
            "no_positive_event_by_cutoff":n-len(lags),
            "median_days_among_events_within_365":median(within) if within else None}


def analyze(activities,transactions):
    by_id={}
    for aid,iso in activities:
        require(aid not in by_id,"Duplicate activity")
        by_id[aid]=(iso,[])
    for aid,*tx in transactions:
        require(aid in by_id,"Orphan transaction")
        by_id[aid][1].append(tx)
    rows=[activity_result(aid,iso,tx) for aid,(iso,tx) in sorted(by_id.items())]
    cohort=[r for r in rows if r["cohort_year"] is not None and START<=r["cohort_year"]<=END]
    report={"activity_count":len(rows),"status_counts":dict(sorted(Counter(r["status"] for r in rows).items())),
            "cohort_before_exclusions":len(cohort),
            "cohort_with_zero_disbursement_records_by_cutoff":sum(r["zero_disbursement_records"]>0 for r in cohort),
            "cohort_with_negative_disbursement_records_by_cutoff":sum(r["negative_disbursement_records"]>0 for r in cohort),
            "cutoff":CUTOFF.isoformat(),"horizons_days":list(HORIZONS),
            "pooled":summarize(rows),
            "by_cohort_year":{str(y):summarize([r for r in rows if r["cohort_year"]==y]) for y in range(START,END+1)},
            "by_country":{iso:summarize([r for r in rows if r["iso3"]==iso]) for iso in sorted({r["iso3"] for r in rows})}}
    require(sum(r["eligible_activities"] for r in report["by_cohort_year"].values())==report["pooled"]["eligible_activities"],"Cohort mismatch")
    require(sum(r["eligible_activities"] for r in report["by_country"].values())==report["pooled"]["eligible_activities"],"Country mismatch")
    return rows,report


def fmt(v):
    return "NA" if v is None else str(v)


def brief(r):
    p=r["pooled"]
    lines=["# From commitment to first reported disbursement: ADB activity evidence",
           "**Independent AI-assisted portfolio research | 22 December 2026**","",
           "## Research question and method",
           "How quickly do published ADB IATI activities show a first positive disbursement after their first positive outgoing commitment? The unit is an IATI activity identifier, potentially a financing instrument rather than a unique project. Use transaction-date, not approval, value or publication date. First positive commitments in 2020–2024 define the cohort; ignore zero and negative amounts as event markers (not as irrelevant financial adjustments). Apply a common data cutoff of 2025-12-31 and an inclusive 365-day follow-up. Exclude activities with a positive payout before the first positive commitment or mixed positive transaction currencies through the cutoff. No amounts are pooled or converted.","",
           "## Results",
           f"Of {r['activity_count']:,} activities, {r['cohort_before_exclusions']:,} are in the initial cohort; {p['eligible_activities']:,} meet the analysis rules. Status counts: "+", ".join(f"{k}: {v}" for k,v in r["status_counts"].items())+".",
           f"Within 365 days, {p['reported_event_counts']['365']} activities ({fmt(p['reported_event_pct']['365'])}%) have a reported positive disbursement. {p['no_positive_event_within_365']} have no reported positive event within that window; of those, {p['first_event_after_365_by_cutoff']} have a later reported event by the cutoff and {p['no_positive_event_by_cutoff']} have none by the cutoff.",
           f"Among only the activities with an event within 365 days, the median observed gap is {fmt(p['median_days_among_events_within_365'])} days. This conditional median is not the median for the entire cohort.","",
           "| First commitment year | Eligible activities | By day 30 | By day 90 | By day 180 | By day 365 | Day 365 % |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for year,s in r["by_cohort_year"].items():
        lines.append("| "+" | ".join([year,str(s["eligible_activities"]),*[str(s["reported_event_counts"][str(h)]) for h in HORIZONS],fmt(s["reported_event_pct"]["365"])])+" |")
    lines+=["","## Interpretation and limitations",
            "A reported positive transaction is not proof of cash received, loan effectiveness, project readiness or successful implementation. No reported event does not establish non-disbursement; reporting gaps, revisions, cancellations and rounded reporting dates can affect estimates. Selection by first observed positive commitment does not establish that the full history is available. Positive commitment/disbursement dates are descriptive within an activity, not a verified matched contractual payment schedule. Cohorts differ in instrument, country and project composition; no causal inference, efficiency ranking or statistical generalization is warranted. Fixed-window proportions keep all eligible activities in the denominator; longer observed follow-up varies by cohort and the later-event counts are descriptive only.","",
            "## Data and reproducibility",
            "- Asian Development Bank, IATI country activity files, CC BY 3.0 IGO ([license](https://creativecommons.org/licenses/by/3.0/igo/)); [IATI transaction types](https://reference.iatistandard.org/en/iati-standard/203/codelists/transactiontype/).",
            "- [Archived panel](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085), source generation dates 2026-11-24, retrieved 2026-12-22. All twelve raw XML files independently reconciled with SQLite and CSV. Composite source-hash fingerprint: `"+r["source_fingerprint"]+"`.",
            "- Transformations: positive-event screening, fixed-window date differences and aggregation. Not endorsed by ADB. See code and README for reproduction.",""]
    return "\n".join(lines)


def build(archive,output):
    archive=Path(archive);out=Path(output)
    meta=json.loads((archive/"manifest.json").read_text())
    require(set(meta["countries"])==set(COUNTRY_MAP),"Unexpected country scope")
    require(all(v["status"]=="observed" for v in meta["countries"].values()),"Incomplete source coverage")
    for v in meta["countries"].values():
        require(datetime.fromisoformat(v["source_generated_datetime"]).date()>CUTOFF,"Source predates cutoff")
    fingerprint=hashlib.sha256(json.dumps({k:v["source_sha256"] for k,v in meta["countries"].items()},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    require(fingerprint==HASH,"Wrong archived source vintage")
    audit=independent_audit(archive)
    require(audit["status"]=="pass","Audit failed")
    with sqlite3.connect((archive/"adb_panel.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as c:
        a=c.execute("SELECT activity_id,iso3 FROM activities").fetchall()
        t=c.execute("SELECT activity_id,type_code,transaction_date,currency,signed_amount FROM transactions").fetchall()
    rows,report=analyze(a,t)
    report.update(source_fingerprint=fingerprint,source_audit=audit,
                  method="first positive type 2 to first positive type 3; fixed 365-day follow-up; reported events only")
    out.mkdir(parents=True,exist_ok=False)
    with (out/"activity_lags.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"adb_disbursement_lag.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_disbursement_lag.md").write_text(brief(report),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True)
    p.add_argument("--output",default="outputs/adb_lags")
    a=p.parse_args();build(a.archive,a.output)
