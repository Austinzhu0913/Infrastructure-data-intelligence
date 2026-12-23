"""Render the integrated working paper from six versioned research summaries."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
FILES={
 "lag":"results/2026-12-22/adb_disbursement_lag.json",
 "survival":"results/2026-12-23/adb_survival.json",
 "covariates":"results/2026-12-23/adb_covariates.json",
 "sector":"results/2026-12-23/adb_project_sector_audit.json",
 "cox":"results/2026-12-23/adb_cox.json",
 "adjusted":"results/2026-12-23/adb_sector_cox.json",
}

def require(ok,message):
    if not ok:raise ValueError(message)

def load(root):
    root=Path(root)
    data={k:json.loads((root/p).read_text(encoding="utf-8")) for k,p in FILES.items()}
    hashes={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in FILES.values()}
    return data,hashes

def validate(d):
    l,s,c,a,x,z=(d[k] for k in FILES)
    n=l["pooled"]["eligible_activities"]; e=l["pooled"]["reported_event_counts"]["365"]
    require(len({v["source_fingerprint"] for v in d.values()})==1,"ADB vintage mismatch")
    require(c["wdi_sha256"]==x["wdi_sha256"]==z["wdi_sha256"],"WDI vintage mismatch")
    audit=l["source_audit"]
    require(audit["status"]=="pass" and audit["source_hashes_verified"]==12 and audit==s["source_audit"]==c["source_audit"]==a["source_audit"],"Audit mismatch")
    require(n==s["fixed_365"]["n"]==c["n"]==a["n"]==x["n_full"]==z["cohort_n"],"Cohort mismatch")
    require(e==s["fixed_365"]["events"]==x["events_full"],"Event count mismatch")
    require(sum(v["n"] for v in x["finance_counts"].values())==n and sum(v["events"] for v in x["finance_counts"].values())==e,"Finance counts mismatch")
    require(sum(v["eligible_activities"] for v in l["by_cohort_year"].values())==n and sum(v["reported_event_counts"]["365"] for v in l["by_cohort_year"].values())==e,"Year counts mismatch")
    for h in ("30","90","180","365"):
        require(l["pooled"]["reported_event_counts"][h]==s["fixed_365"]["checkpoints"][h]["observed_events_by_day"],"Horizon mismatch")
    m=x["models"]["M3_country_year"]; q=z["models"]["M3_same_sample"]
    require(m["n"]==q["n"]==z["usd_loan_grant_n"] and m["events"]==q["events"],"Model sample mismatch")
    for name in ("grant_vs_loan","doubling_initial_usd"):
        require(m["effects"][name]["hr"]==q["effects"][name]["hr"],"Baseline coefficient mismatch")
    for key in ("M5_strict_sector","M5_duplicate_sensitivity"):
        r=z["models"][key]
        require(r["n"]==m["n"] and r["events"]==m["events"],"Sector comparison sample mismatch")
        require(sum(v["n"] for v in r["sector_counts"].values())==m["n"] and sum(v["events"] for v in r["sector_counts"].values())==m["events"],"Sector count mismatch")
    require(z["models"]["classified_only_baseline"]["n"]==z["models"]["classified_only_sector"]["n"] and z["models"]["classified_only_baseline"]["events"]==z["models"]["classified_only_sector"]["events"],"Complete-label comparison mismatch")
    require(sum(a["project_evidence_counts"].values())==n,"Evidence count mismatch")

def hr(v):
    return "—" if v is None else f"{v['hr']:.3f} ({v['ci_low']:.3f}–{v['ci_high']:.3f})"

def render(d,hashes):
    validate(d)
    l,s,c,a,x,z=(d[k] for k in FILES)
    p=l["pooled"]; n=p["eligible_activities"]; e=p["reported_event_counts"]["365"]
    fixed=s["fixed_365"]; long=s["pooled_730"]; early=s["early_2020_2023_fixed_730"]
    m=z["models"]["M5_strict_sector"]; t=m["time_interaction"]; amt=t["effects"]["doubling_initial_usd"]
    lines=[
"# From Commitment to First Reported Disbursement: Financing Instruments, Scale and Timing in Asian Development Bank Activities",
"",
"**Working paper v0.1 | 23 December 2026**",
"",
"Independent, AI-assisted portfolio research. Exploratory, not peer reviewed; not an ADB or World Bank publication. Prepared for human review before external submission or attribution of authorship.",
"",
"## Abstract",
"",
f"Development finance commitments are not the same as transfers of resources. This study examines time to first reported positive disbursement in Asian Development Bank (ADB) activities across 12 selected Asian economies. From {l['activity_count']:,} published International Aid Transparency Initiative (IATI) activities, we identify {n} with a first observed positive commitment in 2020–2024 and at least 365 calendar days of follow-up. At day 365, {e} activities ({p['reported_event_pct']['365']:.2f}%) have a positive reported event. Extending observation to 730 days yields a Kaplan–Meier estimate of {long['checkpoints']['730']['reported_event_pct']:.2f}% and a median of {long['median_days']} days, subject to censoring assumptions. In {m['n']} USD-denominated loan and grant activities, adjusting for financing instrument, country, commitment year and broad sector, the hazard ratio per doubling of the first-day positive commitment is {hr(m['effects']['doubling_initial_usd'])}. A previously explored time split suggests a stronger association before day 91. Financing instrument contrasts are sensitive to sample composition. Results concern reported events, not independently verified receipt, portfolio performance or causal effects. The contribution is an auditable public-data workflow and an exploratory analysis of reported financing timing.",
"",
"**Keywords:** development finance; IATI; disbursement; survival analysis; multilateral development banks; reproducibility.",
"",
"## 1. Introduction",
"",
"Development finance institutions must manage the conversion of commitments into financing flows alongside safeguards, procurement, implementation capacity and fiduciary controls. A commitment can precede the availability of funds by a substantial interval. Aggregate annual commitments and disbursements cannot reveal the waiting time of a given financing activity: a disbursement this year may relate to a commitment made years earlier. Measuring an activity-level event time is one way to complement aggregate monitoring, provided that the unit, date and reporting limitations are explicit.",
"",
"This paper asks three descriptive questions. First, how frequently do activities show their first positive reported disbursement within a common follow-up window? Second, how are financing instrument and first-day commitment size associated with event timing after adjustment for observed composition? Third, do these associations change with elapsed time and alternative sector classification? The paper does not identify a causal effect of project size or financing instrument. The sample contains policy-based and other financing activities as well as infrastructure-related activities; it is not an infrastructure-only sample.",
"",
"## 2. Institutional context and related research",
"",
"ADB's [public-sector project cycle](https://www.adb.org/what-we-do/public-sector-financing/project-cycle) distinguishes approval, signing, effectiveness and implementation; readiness measures can include advance procurement preparation. Its [Loan Disbursement Handbook (2022)](https://www.adb.org/documents/loan-disbursement-handbook) describes withdrawal procedures for investment financing and separate arrangements for policy-based financing. These distinctions suggest that operational milestones and financing modality may affect when a positive transaction appears, but an IATI record alone does not establish the completion of those milestones.",
"",
"Espinoza and Presbitero (2022) study delays in public investment projects using World Bank project-report information, relating implementation timing to preparation and country conditions. Their outcome is project implementation delay, not first reported disbursement. The present study therefore complements rather than replicates that work. Differences by size could reflect readiness, modality, the scheduling of large operations, administrative attention, or reporting conventions. Grant–loan contrasts may reflect different program purposes and transaction practices. These mechanisms are plausible interpretations, not tested mediators; none can be separated with the available covariates.",
"",
"Statistical methods draw on Kaplan and Meier (1958) for censored event-time data and Cox (1972) for regression on the hazard. Grambsch and Therneau (1994) motivate checking time-varying associations through residual diagnostics. Our residual correlations and single time split are intentionally narrower than their formal testing framework. The related-work discussion is selective, not a systematic review or a claim of novelty over the full literature.",
"",
"## 3. Data and analytical sample",
"",
"The original source consists of ADB-published IATI 2.03 country files distributed by the official IATI Bulk Data Service. The 12 economies are Bangladesh, Cambodia, India, Indonesia, Lao PDR, Mongolia, Nepal, Pakistan, Philippines, Sri Lanka, Thailand and Viet Nam. This purposive set aligns with the repository's WDI panel; neither all ADB members nor all funding instruments and regional files are covered. Source files were generated on 24 November 2026 and retrieved on 22 December 2026. The files describe reported ordinary capital resources and/or Asian Development Fund operations, subject to the publisher's coverage.",
"",
f"The archival ingestion checks publisher identity, country codes, unique activity IDs, source hashes, native currencies, dates and signed amounts. Independent reconciliation rereads the twelve source XML files to verify {l['source_audit']['activities_reconciled']:,} activity rows, {l['source_audit']['transactions_reconciled']:,} selected commitment/disbursement transactions and {l['source_audit']['summary_rows']} annual country/type/currency groups against the database and CSV. This establishes internal consistency, not the accuracy of the publisher's financial statements. Nonselected transaction types are not treated as cash flows of either selected measure.",
"",
"The statistical unit is the IATI activity identifier, potentially an individual financing instrument. Time zero is the earliest observed positive type-2 outgoing commitment on its transaction date. The event is the first positive type-3 disbursement in the same activity, rather than the first row labeled as a disbursement. Zero and negative transactions remain in the source ledger but do not trigger the event. This is a screening definition: it does not reconstruct a verified payment schedule, loan approval date, effective date or actual receipt. Positive events preceding time zero or mixed positive transaction currencies through the cutoff would cause exclusions. The calendar cutoff is 31 December 2025; first commitments must fall in 2020–2024. All included activities have at least 365 days of calendar follow-up.",
"",
"| Sample step | Activities |",
"|---|---:|",
f"| Full archived activity file set | {l['activity_count']:,} |",
f"| No positive commitment by cutoff | {l['status_counts']['no_positive_commitment']:,} |",
f"| First positive commitment outside 2020–2024 | {l['status_counts']['outside_cohort']:,} |",
f"| Eligible event-time cohort | {n} |",
f"| Loan/grant model sample | {x['models']['M1_all_loan_grant']['n']} |",
f"| Common USD loan/grant model sample | {m['n']} |",
f"| Strict sector-assigned USD loan/grant subset | {z['models']['classified_only_sector']['n']} |",
"",
"Table 1. Sample construction. The last three rows are nested analysis samples, not additional exclusions to subtract from every preceding row.",
"",
f"By the common cutoff, {l['cohort_with_zero_disbursement_records_by_cutoff']} eligible activities contain zero disbursement entries and {l['cohort_with_negative_disbursement_records_by_cutoff']} contain negative ones. Ignoring signed amounts would misclassify event times. Financing type is the first-day transaction-level classification where present or the activity default otherwise. Initial amount is the sum of positive commitments on the first date, within one currency only; it is not a lifetime commitment, balance, or project cost. The log-base-2 amount is constructed only for USD observations.",
"",
"| Financing instrument | Activities | Events by day 365 | Event proportion |",
"|---|---:|---:|---:|"]
    for k,v in x["finance_counts"].items():
        lines.append(f"| {k.replace('_',' ').title()} | {v['n']} | {v['events']} | {100*v['events']/v['n']:.2f}% |")
    lines += ["","Table 2. Reported financing types, fixed window.",
"",
f"Six World Bank WDI indicators were joined by country and prior reference year. {c['all_wdi_observed']} activities have all six, and {c['usd_and_all_wdi_observed']} have both complete WDI fields and USD amounts. The model uses prior-year real GDP per capita only as a sensitivity. WDI values are revised observations retrieved after the events, not contemporaneous release vintages. Financing and sector labels likewise come from a retrospective publisher snapshot; calendar alignment alone does not establish availability at time zero.",
"",
f"The identifier-pattern proxy yields {a['candidate_group_count']} candidate project groups. Archived links corroborate {a['project_evidence_counts']['exact_page']} activity identifiers directly and {a['project_evidence_counts']['document_match']} by document path. Three anomalous records and one regional group were checked against official project pages; most links were not independently verified. Dependence across candidate groups remains unknown. DAC sector data assign {a['strict_exact_code_assigned']} strict five-digit labels and {a['strict_aggregate_prefix_assigned']} strict dominant three-digit prefixes. Summing repeated codes only as a sensitivity increases prefix coverage to {a['sensitivity_aggregate_prefix_assigned']}. Ties remain unassigned. No financing amounts are attributed to individual sector labels.",
"",
"## 4. Statistical approach",
"",
"Let T denote the elapsed days from first positive commitment to first positive reported disbursement. The principal descriptive estimand is the share with an observed event by each fixed horizon, using all eligible activities as the denominator. In the extended analysis the observed duration is the minimum of event time, administrative follow-up and the chosen horizon; the event indicator includes events exactly on the censoring date. At tied dates events are processed before censoring. The product-limit estimate of event-free survival is S(t) = product over event times of (1 − d/n), where d is the count of first events and n is the preceding risk set. The cumulative event estimate is 1 − S(t). Restricted mean event-free days (RMST) is the area under S through the chosen horizon. The median is the first time S reaches or falls below 0.5, if reached within support.",
"",
"The pooled 730-day curve requires an assumption that censoring is noninformative for the event process. Because the 2024 cohort has shorter calendar observation and cohort event rates differ, this assumption is especially consequential. A 2020–2023 sensitivity restricts to activities with 730 calendar days of observation; it changes the population and is not a causal correction. No confidence bands are reported for KM estimates, since instrument dependence and completeness of reporting are unresolved.",
"",
"For regression we restrict to a common 365-day window and fit the Cox model h(t | X) = h0(t) exp(Xβ), using Breslow handling of tied event times. Model M1 compares grants with loans; M1 is repeated on the common USD sample before M2 adds log2 initial USD amount. M3 adds country and commitment-year indicators; M4 adds prior-year log2 GDP per capita as a sensitivity. M5 adds the strict broad sector indicators, with other assigned sectors as reference and an explicit unassigned category. Categories are analytical groups: water 140, transport 210, finance 240, energy 231–236, other assigned including sparse ICT, and unassigned. Each included sector group must have at least five events and five non-events. The common sample is retained across M3 and both M5 policies. Complete-label models are compared with their own reduced-sample baseline.",
"",
"Common equity activities are retained in descriptive statistics but excluded from ordinary unpenalized Cox estimation because no event is observed within 365 days for that group. Non-USD activities are omitted from amount-adjusted models rather than converted. The coefficients describe conditional associations in a selected population. Hazard ratios are not ratios of probabilities or amounts disbursed. Sandwich standard errors are calculated using the candidate project-prefix grouping, and normal-approximation 95% intervals are exploratory because the grouping and cross-group independence have not been fully validated.",
"",
"Proportional hazards is evaluated narrowly: raw Breslow Schoenfeld residuals are recomputed from risk-set means and reconciled with software residuals and the fitted score. Rank correlations between scaled residuals and event time are descriptive. The previously explored day-90 split permits separate instrument and amount coefficients for days 0–90 and 91–365, with other coefficients held constant. Delayed entry at day 91 and split-model likelihood equivalence checks preserve risk sets. This is not a preregistered test, a comprehensive global PH test, or an independent confirmation. Rank, information-matrix, covariance, fitted-score and input-identity checks are implemented in the analysis code.",
"",
"## 5. Results",
"",
"### 5.1 Fixed-window event timing",
"",
"| Commitment cohort | Activities | Day 30 | Day 90 | Day 180 | Day 365 | Day 365 share |",
"|---|---:|---:|---:|---:|---:|---:|"]
    for y,v in l["by_cohort_year"].items():
        lines.append("| "+" | ".join([y,str(v["eligible_activities"]),*[str(v["reported_event_counts"][h]) for h in ("30","90","180","365")],f"{v['reported_event_pct']['365']:.2f}%"])+" |")
    lines += ["", "Table 3. Cumulative observed events. Calendar cohort differences may reflect composition, reporting and operations; no adjustment for these differences is made in this table.",
"",
f"Of {n} activities, {e} have an event within one year. Among the {p['no_positive_event_within_365']} remaining activities, {p['first_event_after_365_by_cutoff']} show a later event by the common cutoff and {p['no_positive_event_by_cutoff']} show none by that date. The {p['median_days_among_events_within_365']}-day median among observed first-year events excludes all remaining activities. It must not be confused with the cohort-level median.",
"",
"### 5.2 Survival analysis",
"",
"![Exact Kaplan–Meier cumulative event curve and risk counts](../assets/adb_survival.svg)",
"",
"Figure 1. Pooled cumulative reported-event curve to 730 days. The risk count is immediately before the displayed day. No confidence band; the extended curve depends on censoring assumptions. Source: archived ADB activity files, author-independent AI-assisted analysis.",
"",
"| Day | Cumulative KM event % | At risk before day | Observed events by day | Censored before day | RMST (days) |",
"|---:|---:|---:|---:|---:|---:|"]
    for h,v in long["checkpoints"].items():
        lines.append(f"| {h} | {v['reported_event_pct']:.2f} | {v['at_risk_before_day']} | {v['observed_events_by_day']} | {v['censored_before_day']} | {v['restricted_mean_event_free_days']:.2f} |")
    lines += ["","Table 4. Pooled product-limit analysis. Through day 365 no administrative censoring precedes the common horizon, so the estimate equals the fixed-window proportion.",
"",
f"The one-year median is not reached and restricted mean event-free time is {fixed['checkpoints']['365']['restricted_mean_event_free_days']:.2f} days. The extended estimate at day 730 is {long['checkpoints']['730']['reported_event_pct']:.2f}%, with a median of {long['median_days']} days. The earlier cohort contains {early['n']} activities and has a day-730 event estimate of {early['checkpoints']['730']['reported_event_pct']:.2f}%; its median is {early['median_days']} days. Similar direction across these analyses should not be mistaken for proof that pooled censoring is noninformative.",
"",
"### 5.3 Financing instrument, amount and sector",
"",
"| Specification | N | Events | Grant vs loan HR (95% interval) | Doubling initial USD HR (95% interval) |",
"|---|---:|---:|---|---|"]
    for label,v in [("M1 all loan/grant",x["models"]["M1_all_loan_grant"]),("M1 common USD",x["models"]["M1_USD_same_sample"]),("M2 amount",x["models"]["M2_amount"]),("M3 country/year",x["models"]["M3_country_year"]),("M4 GDP sensitivity",x["models"]["M4_gdp_sensitivity"]),("M5 strict sector",m),("M5 duplicate sensitivity",z["models"]["M5_duplicate_sensitivity"]),("Complete-label baseline",z["models"]["classified_only_baseline"]),("Complete-label sector",z["models"]["classified_only_sector"])]:
        lines.append(f"| {label} | {v['n']} | {v['events']} | {hr(v['effects']['grant_vs_loan'])} | {hr(v['effects'].get('doubling_initial_usd'))} |")
    lines += ["","Table 5. Overlapping exploratory models, not independent replications. All intervals use the candidate-project grouping; these are not confirmatory inferences.",
"",
f"The grant contrast moves toward one when amount is included. This is compatible with differences in size composition and the conditional nature of the hazard ratio, not evidence of causal mediation. The strict sector model yields an amount HR of {m['effects']['doubling_initial_usd']['hr']:.3f}; the duplicate-code alternative and complete-label analysis yield similar positive point estimates. The complete-label grant interval includes one. Excluding unassigned sectors changes the population and therefore cannot by itself establish why the grant estimate changes. The GDP sensitivity adds little change to amount and instrument estimates but has a wide GDP interval and a larger standardized design condition number; the macroeconomic association is poorly isolated from country/year indicators.",
"",
"### 5.4 Time-varying associations",
"",
"| Sector policy | Amount HR days 0–90 | Amount HR days 91–365 | Late/early ratio | Joint nominal p | Scaled residual rho |",
"|---|---|---|---|---:|---:|"]
    for k in ("M5_strict_sector","M5_duplicate_sensitivity"):
        v=z["models"][k]; q=v["time_interaction"]; u=q["effects"]["doubling_initial_usd"]
        lines.append(f"| {k} | {hr(u['days_0_90'])} | {hr(u['days_91_365'])} | {hr(u['late_vs_early_hr_ratio'])} | {q['nominal_exploratory_p']:.4f} | {v['schoenfeld']['scaled_residual_spearman_rho']['doubling_initial_usd']:.3f} |")
    lines += ["","Table 6. Previously explored split and descriptive residual correlation. Joint screen includes grant and amount interactions.",
"",
f"In the strict sector model the amount HR is {amt['days_0_90']['hr']:.3f} before day 91 and {amt['days_91_365']['hr']:.3f} thereafter. All {m['schoenfeld']['event_residual_count']} event residuals reconcile with direct risk-set calculations. A negative rank correlation and similar split estimates under both sector policies suggest that a constant coefficient may obscure timing differences. A nominal p-value from the reused exploratory split is not confirmatory evidence. Other coefficients may also vary with time; the current model holds them constant.",
"",
"## 6. Discussion and implications",
"",
"The analytical contribution is the separation of event timing from annual aggregate flows and the explicit treatment of unobserved first events. A monitoring system could use fixed cohort windows, transparent denominators and source-vintage checks to identify records for manual review. In particular, apparently delayed activities should be reconciled with financing agreements, effectiveness dates, withdrawal procedures, implementation status and reporting revisions before any operational judgement. An absence of a positive reported transaction may reflect administrative or reporting processes rather than inactivity.",
"",
"The positive size association is relatively stable across the selected specifications, whereas the grant contrast is more sensitive to sample definition. Neither result establishes that changing the financing amount or instrument would accelerate disbursement. Larger activities may have different eligibility conditions, modality or readiness, and nonproportional hazards mean a constant HR is at most a summary. The exploratory early/late pattern provides a question for future operational research, not a basis for selecting larger projects or penalizing smaller ones.",
"",
"For MDB portfolio monitoring, the next empirical steps are to reconcile activities with independently verified instrument/project identifiers and actual financial ledgers, obtain contemporaneous project readiness and contractual dates, model cancellation and other competing events, and predefine validation in another cohort or institution. Cross-MDB comparison would require harmonized transaction definitions, coverage, reference dates and native-currency treatment. Existing World Bank project API amount fields in the repository are not the same estimand as ADB IATI transactions and are not pooled here.",
"",
"## 7. Limitations",
"",
"The sample is purposive and conditioned on a reported positive commitment; incomplete earlier transaction history could alter the identified origin. Coverage and reporting lag vary, and a positive IATI event need not correspond to borrower cash receipt. Same-day reported values and revised transaction dates may hide underlying timing. The common calendar cutoff controls observation opportunities, not reporting completeness. Cancellation, restructuring and competing events are not modeled. Administrative censoring beyond one year may be informative in the pooled sample.",
"",
"Financing types and sector weights may have changed after commitment. Revised WDI indicators do not provide point-in-time information. Initial positive USD commitments are not net financing exposures, and the currency and equity restrictions alter external validity. Coarse sector groups and the additive duplicate-code sensitivity are analytic choices; unassigned categories can contain heterogeneous operations. Candidate project grouping is corroborated but not verified comprehensively, and related projects can remain dependent. Robust intervals do not eliminate omitted-variable bias or guarantee valid inference in this setting. No full global proportional-hazards test, predictive validation, multiplicity adjustment, competing-risk analysis or external financial reconciliation has been completed. The analysis is exploratory and all sensitivity models reuse overlapping observations.",
"",
"## 8. Conclusion",
"",
f"In the selected {n}-activity cohort, about half of activities show a reported positive disbursement within a year. Extending the follow-up yields a longer estimated event-time median than the conditional first-year median. Among USD loan and grant activities, initial commitment size is positively associated with the reported-event hazard across the sector specifications; the exploratory split suggests a stronger early association. The results motivate validation against operational and financial records rather than a causal claim about the efficiency of ADB financing. Public-data provenance, explicit estimands, and reproducibility are the main deliverables of this working paper.",
"",
"## References",
"",
"- Asian Development Bank (2022). [Loan Disbursement Handbook 2022](https://www.adb.org/documents/loan-disbursement-handbook).",
"- Asian Development Bank. [Public Sector Financing: Project Cycle](https://www.adb.org/what-we-do/public-sector-financing/project-cycle).",
"- Asian Development Bank. [ADB Data Library](https://data.adb.org/about); [IATI publisher organisation file](https://data.adb.org/dataset/asian-development-bank-organisation-file). Country files distributed by [IATI Bulk Data Service](https://bulk-data.iatistandard.org/), CC BY 3.0 IGO.",
"- Cox, D. R. (1972). Regression models and life-tables. *Journal of the Royal Statistical Society: Series B*, 34(2), 187–220. [doi:10.1111/j.2517-6161.1972.tb00899.x](https://doi.org/10.1111/j.2517-6161.1972.tb00899.x).",
"- Espinoza, R., & Presbitero, A. F. (2022). Delays in public investment projects. *International Economics*, 172, 297–310. [doi:10.1016/j.inteco.2021.10.002](https://doi.org/10.1016/j.inteco.2021.10.002).",
"- Grambsch, P. M., & Therneau, T. M. (1994). Proportional hazards tests and diagnostics based on weighted residuals. *Biometrika*, 81(3), 515–526. [doi:10.1093/biomet/81.3.515](https://doi.org/10.1093/biomet/81.3.515).",
"- IATI. [Transaction Type codelist, 2.03](https://reference.iatistandard.org/en/iati-standard/203/codelists/transactiontype/) and [sector element](https://reference.iatistandard.org/en/iati-standard/203/activity-standard/iati-activities/iati-activity/sector/).",
"- Kaplan, E. L., & Meier, P. (1958). Nonparametric estimation from incomplete observations. *Journal of the American Statistical Association*, 53(282), 457–481. [doi:10.1080/01621459.1958.10501452](https://doi.org/10.1080/01621459.1958.10501452).",
"- World Bank. [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/).",
"- statsmodels. [PHReg reference](https://www.statsmodels.org/stable/generated/statsmodels.duration.hazard_regression.PHReg.html), tested version 0.14.6.",
"",
"## Appendix A. Reproducibility and research lineage",
"",
"Original source files and detailed intermediate CSVs are retained in the linked workflow artifacts, subject to the repository's retention policy. Download and preserve them locally for exact replication. The normalized ADB fingerprint and pinned WDI vintage are:",
"",
"- ADB composite source SHA-256: `"+l["source_fingerprint"]+"`",
"- WDI panel SHA-256: `"+c["wdi_sha256"]+"`",
"",
"| Stage | Source / output |",
"|---|---|",
"| ADB original XML and ledger | [Archived panel](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085/artifacts/17552041550) |",
"| WDI original panel | [Archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579) |",
"| Event-time screening | [Method](adb_disbursement_lag.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51075572436/artifacts/17555010627) |",
"| Survival analysis | [Method](adb_survival.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51230166117/artifacts/17620192069) |",
"| Candidate covariates | [Method](adb_covariates.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456/artifacts/17623776979) |",
"| Project and sector audit | [Method](adb_project_sector_audit.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51247974468/artifacts/17625389843) |",
"| Exploratory Cox | [Method](adb_cox.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51244223114/artifacts/17625816045) |",
"| Sector-adjusted Cox | [Method](adb_sector_cox.md), [artifact](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51250680463/artifacts/17628766304) |",
"",
"To reproduce the published manuscript from versioned aggregate results, run from the repository root:",
"",
"```bash",
"python working_paper.py --check",
"```",
"",
"To regenerate, use `python working_paper.py`. This verifies lineage and key counts across six aggregate result files and renders their tables and numerical statements. It does not refit the models; upstream workflow logs document actual estimation. The model workflows use Python 3.11 and requirements-cox.txt. For full reconstruction use the original archives and commands in each linked methods brief; exact archive reproduction depends on retention. Aggregate inputs to this manuscript:",
"",
"| Input JSON | SHA-256 |","|---|---|"]
    for path,h in hashes.items():lines.append(f"| [{Path(path).name}](../{path}) | `{h}` |")
    lines+=["","**Disclosure:** The manuscript and supporting code were assembled with AI assistance from public-source data and verified workflow outputs. Human review of interpretation, source accuracy and individual contribution is required before external academic submission. No peer review, external publication, institutional affiliation, endorsement or new empirical estimation is asserted.",""]
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--check",action="store_true");a=p.parse_args()
    d,h=load(ROOT);paper=render(d,h)
    path=ROOT/"docs/working-paper.md"
    if a.check:
        require(path.read_text(encoding="utf-8")==paper,"Published manuscript differs from generated version")
        print("Working paper reproduced from six validated aggregate inputs.")
    else:
        path.write_text(paper,encoding="utf-8")
        print("Rendered",path)

if __name__=="__main__":main()
