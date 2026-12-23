"""Sector-adjusted exploratory Cox models and event-time diagnostics.

Uses pinned outputs of the prior audited studies, fixed 365-day follow-up,
and explicit nonofficial sector groupings. No causal or predictive claim.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from adb_panel import require
from adb_cox import (read_pinned, unique, join_rows, design, arrays, fit, effect,
                     group_counts, split_arrays, TYPES, HASH, WDI_HASH)

SECTOR_HASHES={
    "activity_evidence.csv":"9c2ffe601f42049f2b03fef640a0a8d8e33ca6edc1c6ffa780329bd91ffa68b6",
    "adb_project_sector_audit.json":"dc0e96d6ee25c2c34a703da665c2a4a161b1deb402d717ac3c47bb0260e97ef1",
}
MAP={"140":"water","210":"transport","240":"finance",
     **{str(i):"energy" for i in range(231,237)}}
PRIMARY="strict_prefix"
SENSITIVITY="aggregate_prefix_sensitivity"


def sector_group(prefix):
    require(not prefix or isinstance(prefix,str) and len(prefix)==3 and prefix.isascii() and prefix.isdigit(),"Invalid DAC prefix")
    return MAP.get(prefix,"other_assigned" if prefix else "unassigned")


def sector_read(path):
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==SECTOR_HASHES[path.name],"Sector artifact hash mismatch")
    return raw.decode("utf-8")


def merge(rows,evidence):
    a=unique(rows);s=unique(evidence)
    require(set(a)==set(s),"Sector cohort mismatch")
    merged=[]
    for key in sorted(a):
        r,v=a[key],s[key]
        require(all(r[k]==v[k] for k in ("iso3","candidate_project_group")),"Sector identity mismatch")
        require(r["sector_code_candidate"]==v["strict_code"],"Strict exact code mismatch")
        merged.append({**r,PRIMARY:v[PRIMARY],SENSITIVITY:v[SENSITIVITY]})
    return merged


def design_sector(rows,field=None):
    import numpy as np
    names,x=design(rows,True,True)
    if field is None:return names,x,{}
    require(field in (PRIMARY,SENSITIVITY),"Unsupported sector policy")
    labeled=[{**r,"sector_group":sector_group(r[field])} for r in rows]
    groups=group_counts(labeled,"sector_group")
    require("other_assigned" in groups,"Missing reference sector")
    # Minimum event and non-event counts guard sparse exploratory categories.
    require(all(v["events"]>=5 and v["n"]-v["events"]>=5 for v in groups.values()),"Sparse sector group")
    for group in sorted(groups):
        if group=="other_assigned":continue
        names.append("sector_"+group)
        col=np.array([int(r["sector_group"]==group) for r in labeled])
        x=np.column_stack((x,col-col.mean()))
    return names,x,groups


def schoenfeld(model,result,t,e,names):
    """Breslow event residuals checked directly against weighted risk-set means.

    Descriptive scaled residual / ranked-time correlations; not a formal
    Grambsch–Therneau test or cluster-valid significance calculation.
    """
    import numpy as np
    from scipy.stats import spearmanr
    x=model.exog
    eta=x@result.params
    event_mask=e==1
    event_times=t[event_mask]
    expected=[]
    for xi,day in zip(x[event_mask],event_times):
        mask=t>=day
        weights=np.exp(eta[mask]-eta[mask].max())
        expected.append(xi-np.average(x[mask],axis=0,weights=weights))
    raw=np.asarray(expected)
    require(np.allclose(raw,result.schoenfeld_residuals[event_mask],atol=1e-8),"Schoenfeld residual mismatch")
    require(np.allclose(raw.sum(axis=0),model.score(result.params),atol=1e-6),"Residual score mismatch")
    info=-model.hessian(result.params)
    scaled=len(raw)*raw@np.linalg.inv(info)
    require(np.isfinite(scaled).all(),"Nonfinite scaled residual")
    correlations={}
    for j,name in enumerate(names):
        rho=float(spearmanr(event_times,scaled[:,j]).statistic)
        correlations[name]=round(rho,6) if math.isfinite(rho) else None
    return {"event_residual_count":len(raw),"scaled_residual_spearman_rho":correlations,
            "score_max_abs":round(float(np.max(np.abs(raw.sum(axis=0)))),8),
            "interpretation":"Descriptive correlation, not a formal PH test; no residual p-values. Ties and unverified group dependence matter."}


def fit_model(rows,field=None,diagnostic=False):
    import numpy as np
    from scipy.stats import chi2
    names,x,counts=design_sector(rows,field)
    t,e,g=arrays(rows)
    require(sum(e)>=10*len(names),"Insufficient events per parameter for this exploratory specification")
    model,r=fit(t,e,x,g)
    cov=r.cov_params()
    report={"n":len(rows),"events":int(e.sum()),"candidate_clusters":len(set(g)),
            "parameters":len(names),"events_per_parameter":round(float(sum(e)/len(names)),4),
            "sector_counts":counts,"sector_reference":"other_assigned" if field else None,
            "condition_number":round(float(np.linalg.cond(x/x.std(axis=0))),4),
            "log_partial_likelihood":round(float(r.llf),6),
            "effects":{name:effect(r.params[j],cov[j,j]) for j,name in enumerate(names)}}
    if diagnostic:
        report["schoenfeld"]=schoenfeld(model,r,t,e,names)
        tt,ee,xx,gg,entry=split_arrays(t,e,x,g,90)
        _,null=fit(tt,ee,xx[:,:-2],gg,entry=entry)
        require(np.allclose(null.params,r.params,atol=1e-6) and abs(null.llf-r.llf)<1e-6,"Split null model differs")
        _,alt=fit(tt,ee,xx,gg,entry=entry)
        beta=alt.params;vc=alt.cov_params();q=beta[-2:]
        wald=float(q@np.linalg.solve(vc[-2:,-2:],q))
        effects={}
        for j,name in enumerate(names[:2]):
            k=len(beta)-2+j
            effects[name]={"days_0_90":effect(beta[j],vc[j,j]),
                           "days_91_365":effect(beta[j]+beta[k],vc[j,j]+vc[k,k]+2*vc[j,k]),
                           "late_vs_early_hr_ratio":effect(beta[k],vc[k,k])}
        report["time_interaction"]={"split_day":90,"joint_wald":round(wald,6),
            "nominal_exploratory_p":round(float(chi2.sf(wald,2)),6),"effects":effects,
            "interpretation":"Previously explored split, not independently preregistered. Proxy-cluster inference only; sector and other control coefficients held constant."}
    return report


def analyze(rows):
    require(len(rows)==577 and sum(r["event"] for r in rows)==288,"Prior cohort mismatch")
    usd=[r for r in rows if r["finance_type_label"] in TYPES[:2] and r["log2_amount"] is not None]
    require(len(usd)==530 and sum(r["event"] for r in usd)==287,"Prior USD sample mismatch")
    strict=fit_model(usd,PRIMARY,True)
    sensitivity=fit_model(usd,SENSITIVITY,True)
    base=fit_model(usd)
    # A complete-label analysis can change sample composition. Repeat its baseline.
    classified=[r for r in usd if r[PRIMARY]]
    models={"M3_same_sample":base,"M5_strict_sector":strict,"M5_duplicate_sensitivity":sensitivity}
    # The subset is optional only if sparse groups or insufficient events prevent a stable fit.
    # Fail visibly rather than silently bypassing a numerical failure.
    models["classified_only_baseline"]=fit_model(classified)
    models["classified_only_sector"]=fit_model(classified,PRIMARY)
    require(base["n"]==strict["n"]==sensitivity["n"],"Common sample changed")
    return {"cohort_n":len(rows),"usd_loan_grant_n":len(usd),"models":models,
            "grouping":{"mapping":MAP,"other_assigned":"All other nonempty prefixes, including rare ICT 220",
                        "unassigned":"No unique prefix under the relevant policy",
                        "reference":"other_assigned","minimum_events_and_nonevents_per_group":5},
            "limitations":"Retrospective sector metadata; selected coarse grouping is analytical, not official taxonomy. Duplicates assumed additive only in sensitivity. Unassigned category is heterogeneous; complete-label analysis changes sample. Candidate project groups not fully validated. Residual rank correlations are descriptive, not a full formal PH test. Time split selected in prior exploratory work, not preregistered. No competing risks, verified receipt, forecasting or causal inference."}


def brief(r):
    def f(v):
        return f"{v['hr']:.3f} ({v['ci_low']:.3f}–{v['ci_high']:.3f})"
    lines=["# Sector sensitivity and time-varying associations in ADB disbursement research",
           "**Independent AI-assisted portfolio research | 23 December 2026**","",
           "## Design","Re-estimate the fixed-365-day USD loan/grant sample using country/year controls and log2 initial USD commitments. Add coarse analytical DAC-prefix groups: water 140, transport 210, finance 240, energy 231–236, other assigned (including sparse ICT 220), and unassigned. Reference is other assigned. Keep the strict and duplicate-summation classifications separate. Compare a strict complete-label subset with its own baseline. All intervals are exploratory candidate-ID-prefix cluster sandwiches.","",
           "| Model | N | Events | Grant vs loan HR (95% interval) | Doubling initial USD HR (interval) |",
           "|---|---:|---:|---|---|"]
    for k,v in r["models"].items():
        lines.append(f"| {k} | {v['n']} | {v['events']} | {f(v['effects']['grant_vs_loan'])} | {f(v['effects']['doubling_initial_usd'])} |")
    lines+=["","## Event-time diagnostics","Raw Breslow Schoenfeld event residuals are independently recomputed from risk sets and checked against statsmodels and the fitted score. Correlations of scaled residuals with ranked event time are descriptive, without residual p-values. Repeat the previously explored day-90 interaction on both sector policies.","",
            "| Sector policy | Amount HR 0–90 days | Amount HR 91–365 days | Late/early HR ratio | Joint nominal p | Amount residual rho |",
            "|---|---|---|---|---:|---:|"]
    for k in ("M5_strict_sector","M5_duplicate_sensitivity"):
        m=r["models"][k];d=m["time_interaction"];v=d["effects"]["doubling_initial_usd"]
        lines.append(f"| {k} | {f(v['days_0_90'])} | {f(v['days_91_365'])} | {f(v['late_vs_early_hr_ratio'])} | {d['nominal_exploratory_p']:.4f} | {m['schoenfeld']['scaled_residual_spearman_rho']['doubling_initial_usd']:.3f} |")
    lines+=["","## Interpretation and limitations",r["limitations"],
            "A hazard ratio describes the relative instantaneous rate of a reported positive event, not the actual share disbursed. These are overlapping sensitivity models, not independent confirmations.","",
            "## Provenance","- Asian Development Bank IATI country files, CC BY 3.0 IGO; World Bank WDI. [Sector audit](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51247974468), [covariates](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [lag archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436). All inputs pinned by SHA-256. No institutional endorsement.",
            "- [statsmodels PHReg](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html). Reproduce with requirements-cox.txt and the three archived outputs.",""]
    return "\n".join(lines)


def build(cov,lag,sector,output):
    import numpy,scipy,pandas,statsmodels
    c,l,s,out=map(Path,(cov,lag,sector,output))
    require(not out.exists(),"Output exists")
    cm=json.loads(read_pinned(c/"adb_covariates.json"));lm=json.loads(read_pinned(l/"adb_disbursement_lag.json"))
    sm=json.loads(sector_read(s/"adb_project_sector_audit.json"))
    require(cm["source_fingerprint"]==lm["source_fingerprint"]==sm["source_fingerprint"]==HASH and cm["wdi_sha256"]==WDI_HASH and cm["source_audit"]==lm["source_audit"]==sm["source_audit"] and sm["source_audit"]["status"]=="pass","Source lineage mismatch")
    rows=join_rows(list(csv.DictReader(io.StringIO(read_pinned(c/"candidate_covariates.csv")))),
                   list(csv.DictReader(io.StringIO(read_pinned(l/"activity_lags.csv")))))
    merged=merge(rows,list(csv.DictReader(io.StringIO(sector_read(s/"activity_evidence.csv")))))
    require(sum(bool(r[PRIMARY]) for r in merged)==sm["strict_aggregate_prefix_assigned"] and sum(bool(r[SENSITIVITY]) for r in merged)==sm["sensitivity_aggregate_prefix_assigned"],"Sector coverage mismatch")
    r=analyze(merged)
    r.update(source_fingerprint=HASH,wdi_sha256=WDI_HASH,sector_hashes=SECTOR_HASHES,
             versions={"numpy":numpy.__version__,"scipy":scipy.__version__,"pandas":pandas.__version__,"statsmodels":statsmodels.__version__})
    out.mkdir(parents=True)
    (out/"adb_sector_cox.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_sector_cox.md").write_text(brief(r),encoding="utf-8")
    print(json.dumps(r,indent=2,allow_nan=False))
    return r


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("covariates","lags","sector"):p.add_argument("--"+arg,required=True)
    p.add_argument("--output",default="outputs/adb_sector_cox")
    a=p.parse_args();build(a.covariates,a.lags,a.sector,a.output)
