"""Descriptive Kaplan–Meier analysis of first reported positive disbursement.

Activity-level data, administrative right censoring, not actual cash receipt.
No inference assuming independent projects; no extrapolation beyond support.
"""
import argparse
from collections import Counter
import csv
from datetime import date
from fractions import Fraction
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from adb_disbursement_lag import build as build_lags, CUTOFF
from adb_panel import require

HORIZONS=(30,90,180,365,730)


def observations(rows, horizon=None):
    """Return (duration, event) for eligible activities, inclusive event at censor time."""
    require(horizon is None or type(horizon) is int and horizon>=0,"Invalid horizon")
    result=[];seen=set()
    for r in rows:
        if r["status"]!="eligible":continue
        aid=r["activity_id"]
        require(aid not in seen,"Duplicate eligible activity");seen.add(aid)
        start=date.fromisoformat(r["first_positive_commitment"])
        available=(CUTOFF-start).days
        require(available>=365,"Less than 365 days administrative follow-up")
        end=available if horizon is None else min(available,horizon)
        lag=int(r["lag_days"]) if r["lag_days"] not in (None,"") else None
        require(lag is None or 0<=lag<=available,"Invalid event time")
        result.append((lag,1) if lag is not None and lag<=end else (end,0))
    return result


def km(data):
    """Exact product-limit arithmetic. Events precede censoring at tied times."""
    counts={}
    for duration,event in data:
        require(type(duration) is int and duration>=0 and type(event) is int and event in (0,1),"Invalid survival observation")
        counts.setdefault(duration,Counter())[event]+=1
    risk=len(data);s=Fraction(1);steps=[]
    for day,c in sorted(counts.items()):
        d,z=c[1],c[0]
        require(risk>=d+z and risk>0,"Invalid risk set")
        s*=Fraction(risk-d,risk)
        steps.append({"day":day,"at_risk_before":risk,"events":d,"censored":z,"survival":s})
        risk-=d+z
    require(risk==0,"Risk accounting mismatch")
    return steps


def at(steps,day):
    require(bool(steps) and 0<=day<=steps[-1]["day"],"Horizon beyond observed support")
    s=Fraction(1)
    for row in steps:
        if row["day"]>day:break
        s=row["survival"]
    return s


def rmst(steps,tau):
    """Integral of right-continuous event-free KM curve over [0,tau]."""
    at(steps,tau)
    total=Fraction(0);last=0;s=Fraction(1)
    for row in steps:
        t=row["day"]
        if t>tau:break
        total+=(t-last)*s
        last=t;s=row["survival"]
    return total+(tau-last)*s


def summary(data,horizons):
    steps=km(data)
    require(bool(steps),"Empty survival sample")
    checkpoints={}
    for h in horizons:
        if h>steps[-1]["day"]:
            checkpoints[str(h)]=None;continue
        s=at(steps,h)
        checkpoints[str(h)]={"reported_event_pct":round(float(1-s)*100,4),
                             "at_risk_before_day":sum(t>=h for t,e in data),
                             "observed_events_by_day":sum(e for t,e in data if t<=h),
                             "censored_before_day":sum(not e and t<h for t,e in data),
                             "restricted_mean_event_free_days":round(float(rmst(steps,h)),4)}
    return {"n":len(data),"events":sum(e for _,e in data),"censored":sum(not e for _,e in data),
            "median_days":next((r["day"] for r in steps if r["survival"]<=Fraction(1,2)),None),
            "max_observed_day":steps[-1]["day"],"checkpoints":checkpoints}


def analyze(rows,previous):
    full=observations(rows)
    fixed=observations(rows,365)
    extended=observations(rows,730)
    early=[r for r in rows if r["status"]=="eligible" and int(r["cohort_year"])<=2023]
    early730=observations(early,730)
    require(len(full)==previous["pooled"]["eligible_activities"],"Prior cohort mismatch")
    p=summary(fixed,HORIZONS[:-1])
    for h in HORIZONS[:-1]:
        require(p["checkpoints"][str(h)]["observed_events_by_day"]==previous["pooled"]["reported_event_counts"][str(h)],"Prior horizon mismatch")
        require(p["checkpoints"][str(h)]["censored_before_day"]==0,"Unexpected early censoring")
    require(all(t==730 for t,e in early730 if not e),"Early cohort not fully observed to 730 days")
    pooled=summary(extended,HORIZONS)
    require(pooled["checkpoints"]["365"]==p["checkpoints"]["365"],"365-day estimates differ")
    require(sum(e for t,e in full)==len(full)-previous["pooled"]["no_positive_event_by_cutoff"],"Full cutoff event mismatch")
    return {"source_fingerprint":previous["source_fingerprint"],"source_audit":previous["source_audit"],
            "cutoff":CUTOFF.isoformat(),"fixed_365":p,"pooled_730":pooled,
            "early_2020_2023_fixed_730":summary(early730,HORIZONS),
            "full_cutoff_counts":{"n":len(full),"events":sum(e for t,e in full),"censored":sum(not e for t,e in full)},
            "by_cohort_year":{str(y):summary(observations([r for r in rows if r["status"]=="eligible" and int(r["cohort_year"])==y],365),HORIZONS[:-1]) for y in range(2020,2025)},
            "method":"Kaplan–Meier product limit; administrative censoring, events before tied censoring; RMST is area under event-free curve",
            "limitations":"Reported activity events only; no verified cash receipt. Administrative follow-up does not guarantee complete reporting. Pooled estimates after day 365 require noninformative censoring; cohort mix may violate this. Earlier-cohort sensitivity changes population. No confidence intervals, p-values or causal comparisons; correlated financing instruments and competing cancellation risks not modeled."}


def chart(data):
    """Exact step curve to day 730, with observed-support ticks and denominator table."""
    steps=km(data)
    w,h=850,435
    x=lambda t:85+710*t/730
    y=lambda s:340-270*float(1-s)
    path=f"M {x(0)} {y(Fraction(1))}"
    for r in steps:
        path+=f" H {x(r['day']):.3f} V {y(r['survival']):.3f}"
    if steps[-1]["day"]<730:require(False,"Chart lacks 730-day support")
    a=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 435" role="img"><title>First reported positive disbursement: Kaplan–Meier cumulative event curve</title>',
       '<rect width="850" height="435" fill="#f7fafc"/>']
    def t(x0,y0,s,size=13,anchor="start",weight="normal"):
        a.append(f'<text x="{x0}" y="{y0}" font-family="Arial,sans-serif" font-size="{size}" fill="#20394b" text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>')
    t(25,30,"First reported positive disbursement",23,weight="bold")
    t(25,51,"ADB IATI activities | first commitment 2020–24 | administrative cutoff 31 Dec 2025")
    for p in range(0,101,20):
        yy=340-2.7*p
        a.append(f'<line x1="85" y1="{yy}" x2="795" y2="{yy}" stroke="#d8e2e8"/>')
        t(72,yy+4,f"{p}%",12,"end")
    a.append(f'<path d="{path}" fill="none" stroke="#127b77" stroke-width="2.7"/>')
    for r in steps:
        if r["censored"] and r["day"]<730:
            xx=x(r["day"]);yy=y(r["survival"])
            a.append(f'<line x1="{xx:.2f}" y1="{yy-3:.2f}" x2="{xx:.2f}" y2="{yy+3:.2f}" stroke="#71869a" stroke-opacity=".55"/>')
    for day in (0,90,180,365,730):
        t(x(day),360,day,12,"middle")
        t(x(day),384,sum(d>=day for d,e in data),12,"middle")
    t(25,384,"At risk",11)
    t(440,405,"Days since first positive commitment",13,"middle")
    t(25,425,"After day 365: unequal calendar follow-up; estimates depend on censoring assumptions.",12)
    a.append("</svg>")
    return "\n".join(a)+"\n"


def brief(r):
    p=r["pooled_730"];fixed=r["fixed_365"];early=r["early_2020_2023_fixed_730"]
    lines=["# Time to first reported disbursement: survival analysis of ADB activities",
           "**Independent AI-assisted portfolio research | 23 December 2026**","",
           "## Method","Kaplan–Meier estimates the probability of remaining without a reported positive event, S(t) = product of (1 − events / risk set). Events precede censoring on the same day. We report 1 − S(t) and restricted mean event-free days (area under S up to the horizon). Administrative censoring is at the earlier of the common 2025-12-31 cutoff or the analysis horizon. An event exactly on that date is included. Same eligibility as the prior fixed-window study. No extrapolation beyond observed support.","",
           f"All {p['n']} eligible activities have at least 365 days of calendar follow-up. The 365-day KM estimate equals the prior observed proportion: {fixed['checkpoints']['365']['reported_event_pct']:.2f}%. The median is not reached within 365 days. The restricted mean event-free duration through day 365 is {fixed['checkpoints']['365']['restricted_mean_event_free_days']:.2f} days.",
           f"Extending the pooled curve to 730 days gives a KM estimated median of {p['median_days']} days and a day-730 cumulative reported-event estimate of {p['checkpoints']['730']['reported_event_pct']:.2f}%. {p['checkpoints']['730']['at_risk_before_day']} activities remain at risk immediately before day 730. The 2020–2023 cohort sensitivity (all with 730 calendar days) contains {early['n']} activities and has a day-730 estimate of {early['checkpoints']['730']['reported_event_pct']:.2f}%. This is a different cohort, not a causal adjustment.","",
           "| Horizon (days) | Pooled KM event % | At risk before day | Events by day | Censored before day | Restricted mean event-free days |",
           "|---:|---:|---:|---:|---:|---:|---:|"]
    for key,v in p["checkpoints"].items():
        lines.append(f"| {key} | {v['reported_event_pct']:.2f} | {v['at_risk_before_day']} | {v['observed_events_by_day']} | {v['censored_before_day']} | {v['restricted_mean_event_free_days']:.2f} |")
    lines += ["","## Interpretation","The conditional median among observed first-year events from the previous brief is not the KM median for the cohort. Administrative follow-up is not evidence of complete reporting. After 365 days, calendar follow-up differs by cohort; the pooled curve assumes noninformative censoring, which may fail if event timing varies by year. Earlier-cohort sensitivity changes the population. Cancellation and other competing events are unmodeled. Activity IDs may refer to related instruments, not independent projects. No confidence intervals or significance tests are reported; no causal, performance or cash-receipt claim.","",
              "## Sources and reproducibility","- Asian Development Bank, IATI country files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/). [Audited archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085).",
              "- [Kaplan–Meier methodology](https://pmc.ncbi.nlm.nih.gov/articles/PMC8478547/). Source fingerprint: `"+r["source_fingerprint"]+"`. All twelve XML files reconciled by prior pipeline before fitting. No institutional endorsement.",""]
    return "\n".join(lines)


def build(archive,output):
    out=Path(output);require(not out.exists(),"Output already exists")
    with TemporaryDirectory() as d:
        temp=Path(d)/"lag"
        prior=build_lags(archive,temp)
        with (temp/"activity_lags.csv").open(newline="",encoding="utf-8") as f:rows=list(csv.DictReader(f))
    r=analyze(rows,prior)
    out.mkdir(parents=True)
    data=observations(rows,730)
    with (out/"km_steps.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=["day","at_risk_before","events","censored","survival"]);w.writeheader()
        for v in km(data):w.writerow({**v,"survival":float(v["survival"])})
    (out/"adb_survival.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_survival.md").write_text(brief(r),encoding="utf-8")
    (out/"adb_survival.svg").write_text(chart(data),encoding="utf-8")
    print(json.dumps(r,indent=2,allow_nan=False))
    return r

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",required=True);p.add_argument("--output",default="outputs/adb_survival")
    a=p.parse_args();build(a.archive,a.output)
