"""Retrospective ADB Cox regression, fixed 365-day follow-up; no causal claims."""
import argparse
from collections import Counter
import csv
from datetime import date
import hashlib
import io
import json
import math
from pathlib import Path
import warnings

from adb_panel import require
from adb_disbursement_lag import CUTOFF, HASH
from adb_covariates import WDI_HASH

INPUT_HASHES={
    "candidate_covariates.csv":"18519b50f315a0a75a588255fc919422f3df7a99d7b7ea7b20414c7cab518d71",
    "activity_lags.csv":"d9ecea1268cc61216859552c2985d1e1e908a9d92bfa6082a352ba21cec3a235",
    "adb_covariates.json":"d91ce8420ef7d4b1609b1825955413c04bb94f6764a136a42fc8944f77dfadfa",
    "adb_disbursement_lag.json":"7a0aaa12540280ec2ef82b8af5f153497165671f2099066934e1388553459409"}
TYPES=("standard_loan","standard_grant","common_equity")


def read_pinned(path):
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==INPUT_HASHES[path.name],f"Unexpected source vintage: {path.name}")
    return raw.decode("utf-8")


def unique(rows):
    result={}
    for r in rows:
        aid=r["activity_id"]
        require(aid and aid not in result,"Duplicate or missing activity ID")
        result[aid]=r
    return result


def join_rows(covariates,lags):
    c=unique(covariates);l=unique(lags)
    eligible={k:r for k,r in l.items() if r["status"]=="eligible"}
    require(set(c)==set(eligible),"Cohort identifiers mismatch")
    result=[]
    for aid in sorted(c):
        x,y=c[aid],eligible[aid]
        for key in ("iso3","cohort_year","first_positive_commitment"):
            require(x[key]==y[key],f"Join mismatch: {key}")
        start=date.fromisoformat(x["first_positive_commitment"])
        require(start.year==int(x["cohort_year"]) and 2020<=start.year<=2024 and (CUTOFF-start).days>=365,"Incomplete window")
        lag=int(y["lag_days"]) if y["lag_days"]!="" else None
        require(lag is None or 0<=lag<=(CUTOFF-start).days,"Invalid lag")
        require((lag is None and not y["first_positive_disbursement"]) or
                (lag is not None and (date.fromisoformat(y["first_positive_disbursement"])-start).days==lag),"Event date mismatch")
        require(x["finance_type_label"] in TYPES and bool(x["candidate_project_group"]),"Unknown finance type or cluster proxy")
        require(int(x["wdi_reference_year"])==start.year-1,"Wrong WDI reference year")
        amt=float(x["first_day_positive_amount"])
        require(math.isfinite(amt) and amt>0,"Invalid commitment amount")
        log_amount=None
        if x["native_currency"]=="USD":
            require(math.isclose(float(x["log_first_day_usd"]),math.log(amt),rel_tol=1e-10),"Amount mismatch")
            log_amount=math.log2(amt)
        else:require(not x["log_first_day_usd"],"Unexpected non-USD log amount")
        gdp=float(x["gdp_per_capita_constant_usd"])
        require(math.isfinite(gdp) and gdp>0,"Invalid GDP per capita")
        result.append({**x,"time":min(lag,365) if lag is not None else 365,
                       "event":int(lag is not None and lag<=365),"log2_amount":log_amount,
                       "log2_gdp_pc":math.log2(gdp)})
    return result


def group_counts(rows,key):
    out={}
    for value in sorted({r[key] for r in rows}):
        s=[r for r in rows if r[key]==value]
        out[value]={"n":len(s),"events":sum(r["event"] for r in s)}
    return out


def design(rows,amount=False,controls=False,macro=False):
    import numpy as np
    names=["grant_vs_loan"]
    cols=[[int(r["finance_type_label"]=="standard_grant") for r in rows]]
    require(all(r["finance_type_label"] in TYPES[:2] for r in rows),"Loan/grant sample only")
    if amount:
        names.append("doubling_initial_usd")
        require(all(r["log2_amount"] is not None for r in rows),"USD-only amount model")
        cols.append([r["log2_amount"] for r in rows])
    if controls:
        for key,prefix in (("iso3","country"),("cohort_year","year")):
            levels=sorted({r[key] for r in rows})
            require(all(v["events"]>0 for v in group_counts(rows,key).values()),"No-event control level")
            for v in levels[1:]:
                names.append(prefix+"_"+v)
                cols.append([int(r[key]==v) for r in rows])
    if macro:
        names.append("doubling_gdp_pc")
        cols.append([r["log2_gdp_pc"] for r in rows])
    x=np.asarray(cols,dtype=float).T
    return names,x-x.mean(axis=0)


def fit(t,e,x,groups,entry=None,ties="breslow",robust=True):
    import numpy as np
    from statsmodels.duration.hazard_regression import PHReg
    require(np.isfinite(x).all() and np.all(x.std(axis=0)>0),"Nonfinite or constant covariate")
    # An intercept is unidentified in a Cox model.
    centered=x-x.mean(axis=0)
    require(np.linalg.matrix_rank(centered)==x.shape[1],"Rank-deficient design")
    model=PHReg(t,x,status=e,entry=entry,ties=ties,missing="raise")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res=model.fit(groups=groups if robust else None,disp=0,maxiter=100)
    require(not caught,"Model warning: "+"; ".join(str(w.message) for w in caught))
    beta=np.asarray(res.params);info=-model.hessian(beta)
    require(np.isfinite(beta).all() and np.max(np.abs(beta))<15,"Unstable coefficients")
    require(np.linalg.eigvalsh(info).min()>1e-8,"Singular information matrix")
    require(np.max(np.abs(model.score(beta)))<1e-5,"Nonzero fitted score")
    cov=np.asarray(res.cov_params())
    require(np.isfinite(cov).all() and np.all(np.diag(cov)>0),"Invalid covariance")
    if robust:
        # Verify score-residual aggregation and sandwich numerically.
        sr=model.score_residuals(beta)
        require(np.isfinite(sr).all() and np.max(np.abs(sr.sum(axis=0)-model.score(beta)))<1e-6,"Score residual reconciliation failure")
        gs=np.asarray([sr[np.asarray(groups)==g].sum(axis=0) for g in sorted(set(groups))])
        inv=np.linalg.inv(info)
        require(np.allclose(cov,inv@gs.T@gs@inv,rtol=1e-7,atol=1e-9),"Cluster covariance mismatch")
    return model,res


def effect(beta,var):
    require(math.isfinite(var) and var>0,"Invalid effect variance")
    se=math.sqrt(var)
    return {"beta":round(float(beta),6),"se":round(se,6),"hr":round(math.exp(beta),6),
            "ci_low":round(math.exp(beta-1.95996398454*se),6),
            "ci_high":round(math.exp(beta+1.95996398454*se),6)}


def arrays(rows):
    import numpy as np
    return (np.array([r["time"] for r in rows]),np.array([r["event"] for r in rows]),
            np.array([r["candidate_project_group"] for r in rows]))


def model_summary(rows,amount=False,controls=False,macro=False):
    import numpy as np
    names,x=design(rows,amount,controls,macro)
    t,e,g=arrays(rows)
    require(all(v["events"]>0 for v in group_counts(rows,"finance_type_label").values()),"No-event finance type")
    m,r=fit(t,e,x,g)
    cov=r.cov_params();naive=np.linalg.inv(-m.hessian(r.params))
    return {"n":len(rows),"events":int(e.sum()),"clusters_proxy":len(set(g)),
            "parameters":len(names),"log_partial_likelihood":round(float(r.llf),6),
            "standardized_design_condition_number":round(float(np.linalg.cond(x/x.std(axis=0))),4),
            "score_max_abs":round(float(np.max(np.abs(m.score(r.params)))),8),
            "finance_counts":group_counts(rows,"finance_type_label"),
            "effects":{name:{**effect(r.params[j],cov[j,j]),"model_based_se":round(float(math.sqrt(naive[j,j])),6)} for j,name in enumerate(names)},
            "reference_country":min(r["iso3"] for r in rows) if controls else None,
            "reference_year":min(r["cohort_year"] for r in rows) if controls else None}


def split_arrays(t,e,x,g,split=90):
    import numpy as np
    late=t>split
    xx=np.concatenate([np.column_stack([x,np.zeros((len(t),2))]),np.column_stack([x[late],x[late,:2]])])
    return np.r_[np.minimum(t,split),t[late]],np.r_[e*(t<=split),e[late]],xx,np.r_[g,g[late]],np.r_[np.zeros(len(t)),np.full(sum(late),split+1)]


def time_diagnostic(rows):
    import numpy as np
    from scipy.stats import chi2
    names,x=design(rows,True,True)
    t,e,g=arrays(rows)
    m,r=fit(t,e,x,g)
    tt,ee,xx,gg,entry=split_arrays(t,e,x,g)
    # With no interaction the split risk sets must recover the unsplit likelihood.
    _,null=fit(tt,ee,xx[:,:-2],gg,entry=entry)
    require(np.allclose(null.params,r.params,atol=1e-6) and abs(null.llf-r.llf)<1e-6,"Split risk set mismatch")
    _,alt=fit(tt,ee,xx,gg,entry=entry)
    cov=alt.cov_params();beta=alt.params
    q=beta[-2:];vc=cov[-2:,-2:]
    wald=float(q@np.linalg.solve(vc,q))
    effects={}
    for j,name in enumerate(names[:2]):
        k=len(beta)-2+j
        effects[name]={"days_0_90":effect(beta[j],cov[j,j]),
                       "days_91_365":effect(beta[j]+beta[k],cov[j,j]+cov[k,k]+2*cov[j,k]),
                       "late_vs_early_hr_ratio":effect(beta[k],cov[k,k])}
    _,efron=fit(t,e,x,g,ties="efron",robust=False)
    return {"split_day":90,"early_events":int((e*(t<=90)).sum()),"late_events":int((e*(t>90)).sum()),
            "late_risk_set":int((t>90).sum()),"joint_proxy_cluster_wald":round(wald,6),
            "joint_exploratory_p":round(float(chi2.sf(wald,2)),6),
            "effects":effects,"efron_point_estimates":{name:round(math.exp(efron.params[j]),6) for j,name in enumerate(names[:2])},
            "interpretation":"Exploratory two-coefficient time interaction screen, not a full PH test. Grouping proxy unverified; no confirmatory p-value. Efron sensitivity only point estimates."}


def analyze(rows):
    require(len(rows)==577 and sum(r["event"] for r in rows)==288,"Prior fixed-window count mismatch")
    finance=group_counts(rows,"finance_type_label")
    require(finance["common_equity"]["events"]==0,"Equity exclusion rule must be revisited")
    base=[r for r in rows if r["finance_type_label"] in TYPES[:2]]
    usd=[r for r in base if r["log2_amount"] is not None]
    return {"n_full":len(rows),"events_full":sum(r["event"] for r in rows),"finance_counts":finance,
            "exclusion":"No observed 365-day equity events; ordinary unpenalized equity HR not estimable. Excluded from loan/grant models; retain descriptive counts.",
            "models":{"M1_all_loan_grant":model_summary(base),"M1_USD_same_sample":model_summary(usd),
                      "M2_amount":model_summary(usd,True),"M3_country_year":model_summary(usd,True,True),
                      "M4_gdp_sensitivity":model_summary(usd,True,True,True)},
            "time_diagnostic":time_diagnostic(usd),
            "limitations":"Retrospective metadata and revised WDI; association only. No verified project clusters; sandwich intervals and Wald screen are exploratory, may understate uncertainty. First-day positive commitments not net exposure. Country/year indicators not causal identification; GDP sensitivity has limited within-country/year variation. No sector model due to ambiguous/sparse labels. No prediction, competing-risk or complete PH validation."}


def brief(r):
    lines=["# Financing instruments and reported disbursement timing: exploratory Cox models",
           "**Independent AI-assisted portfolio research | 23 December 2026**","",
           "## Sample and model",
           "Same audited 577 ADB IATI activities, fixed 365-day follow-up. The 24 common-equity activities have no reported positive event in the window; ordinary unpenalized Cox estimates for equity are not reported because of separation. Models restrict to loans and grants; amount-adjusted models restrict to USD, using log2(first positive commitment day amount). M1 is repeated on the common USD sample. M3 adds country and first-commitment-year indicators; M4 adds log2(prior-year real GDP per capita) as a sensitivity, not a causal design. Breslow ties, no intercept; day-zero events retained. Sandwich intervals group by unverified candidate ID prefix. No verified unique project or cash receipt.","",
           "| Model | N | Events | Grant vs loan HR (exploratory 95% interval) | Doubling USD amount HR (interval) |",
           "|---|---:|---:|---|---|"]
    def fmt(v):
        return "—" if v is None else f"{v['hr']:.3f} ({v['ci_low']:.3f}–{v['ci_high']:.3f})"
    for k,v in r["models"].items():
        lines.append(f"| {k} | {v['n']} | {v['events']} | {fmt(v['effects']['grant_vs_loan'])} | {fmt(v['effects'].get('doubling_initial_usd'))} |")
    d=r["time_diagnostic"]
    lines+=["","## Proportional-hazards sensitivity","An exploratory split at day 90 (not a preregistered test) lets the grant and amount coefficients differ across days 0–90 and 91–365. Risk sets use delayed entry at day 91; the no-interaction split reproduces M3. The joint proxy-cluster Wald screen is descriptive, not confirmatory.","",
             "| Contrast | Days 0–90 HR (interval) | Days 91–365 HR (interval) | Late/early HR ratio (interval) |",
             "|---|---|---|---|"]
    for k,v in d["effects"].items():
        lines.append(f"| {k} | {fmt(v['days_0_90'])} | {fmt(v['days_91_365'])} | {fmt(v['late_vs_early_hr_ratio'])} |")
    lines += ["",f"Joint exploratory Wald statistic: {d['joint_proxy_cluster_wald']:.3f}; nominal p = {d['joint_exploratory_p']:.4f}. The split probes only two coefficients and one cut point; a small p-value is not validation of a causal effect. Efron point estimates for M3 are {d['efron_point_estimates']}.",
              "", "## Limitations", r["limitations"],
              "A hazard ratio concerns the instantaneous reported-event rate conditional on remaining event-free, not the probability of receipt or the fraction of commitment disbursed. Calendar follow-up is not assurance of reporting completeness. Do not interpret these estimates as loan performance or use them for project selection.",
              "", "## Sources and reproducibility",
              "- Asian Development Bank IATI country files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), World Bank WDI. [Audited covariate artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456), [audited event-time artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436). Both CSV and JSON inputs SHA-256 pinned.",
              "- [statsmodels PHReg documentation](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html). See requirements-cox.txt for tested versions. No institutional endorsement.",""]
    return "\n".join(lines)


def build(cov,lag,output):
    import numpy,scipy,pandas,statsmodels
    c,l,out=Path(cov),Path(lag),Path(output)
    require(not out.exists(),"Output exists")
    cm=json.loads(read_pinned(c/"adb_covariates.json"));lm=json.loads(read_pinned(l/"adb_disbursement_lag.json"))
    require(cm["source_fingerprint"]==lm["source_fingerprint"]==HASH and cm["wdi_sha256"]==WDI_HASH and
            cm["source_audit"]==lm["source_audit"] and cm["source_audit"]["status"]=="pass","Source lineage mismatch")
    rows=join_rows(list(csv.DictReader(io.StringIO(read_pinned(c/"candidate_covariates.csv")))),
                   list(csv.DictReader(io.StringIO(read_pinned(l/"activity_lags.csv")))))
    require(len(rows)==cm["n"]==lm["pooled"]["eligible_activities"],"Input count mismatch")
    report=analyze(rows)
    report.update(input_hashes=INPUT_HASHES,source_fingerprint=HASH,wdi_sha256=WDI_HASH,
                  versions={"numpy":numpy.__version__,"scipy":scipy.__version__,"pandas":pandas.__version__,"statsmodels":statsmodels.__version__})
    out.mkdir(parents=True)
    (out/"adb_cox.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_cox.md").write_text(brief(report),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--covariates",required=True);p.add_argument("--lags",required=True)
    p.add_argument("--output",default="outputs/adb_cox");a=p.parse_args();build(a.covariates,a.lags,a.output)
