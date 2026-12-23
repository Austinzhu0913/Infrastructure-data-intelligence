"""Audited candidate covariates for ADB event-time research, not a fitted model."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from adb_disbursement_lag import build as build_lags
from adb_panel import require
from mdb_projects import COUNTRY_MAP

WDI_HASH="685423aa6a174b22704640b1a0e48168197257fed6edd5db7a2dcdbc0337c8e1"
INDICATORS={"NY.GDP.PCAP.KD":"gdp_per_capita_constant_usd",
            "SP.POP.TOTL":"population",
            "EG.ELC.ACCS.ZS":"electricity_access_pct",
            "IT.NET.USER.ZS":"internet_use_pct",
            "SH.H2O.BASW.ZS":"basic_water_pct",
            "SH.STA.BASS.ZS":"basic_sanitation_pct"}
FINANCE={"110":"standard_grant","421":"standard_loan","510":"common_equity"}
PROJECT=re.compile(r"XM-DAC-46004-(\d{5}-\d{3})-.+")


def sector_screen(elements):
    """One label or valid explicit shares; never allocate money using these tags."""
    if not elements:return None,"missing",None
    codes=[s.get("code") for s in elements]
    if any(s.get("vocabulary","1")!="1" for s in elements) or any(not c or not re.fullmatch(r"\d{5}",c) for c in codes) or len(set(codes))!=len(codes):
        return None,"unrecognized",None
    if len(codes)==1 and elements[0].get("percentage") is None:
        return codes[0],"single_label_no_share",None
    try:
        shares=[Decimal(s.get("percentage","")) for s in elements]
        if any(not v.is_finite() or not 0<=v<=100 for v in shares) or sum(shares)!=100:
            return None,"invalid_shares",None
    except Exception:
        return None,"invalid_shares",None
    top=max(shares)
    winners=[c for c,v in zip(codes,shares) if v==top]
    return (winners[0] if len(winners)==1 else None,
            "unique_max_share" if len(winners)==1 else "tied_max_share",str(top))


def extract(act,lag):
    aid=act.findtext("iati-identifier")
    require(aid==lag["activity_id"],"Activity mismatch")
    day=lag["first_positive_commitment"]
    positives=[]
    for tx in act.findall("transaction"):
        kind=tx.find("transaction-type")
        dt=tx.find("transaction-date")
        val=tx.find("value")
        if kind is None or kind.get("code")!="2" or dt is None or dt.get("iso-date")!=day:continue
        require(val is not None,"Missing first-day amount")
        amt=Decimal(val.text.strip())
        if amt>0:positives.append((tx,amt,val.get("currency") or act.get("default-currency")))
    require(bool(positives),"First commitment not found in XML")
    currencies={c for _,_,c in positives}
    require(len(currencies)==1,"Mixed first-day positive commitment currencies")
    cur=next(iter(currencies))
    require(cur is not None and re.fullmatch(r"[A-Z]{3}",cur),"Invalid currency")
    with localcontext() as ctx:
        ctx.prec=50
        total=sum((a for _,a,_ in positives),Decimal(0))
    default=act.find("default-finance-type")
    require(len(act.findall("default-finance-type"))<=1,"Duplicate default finance type")
    default_code=default.get("code") if default is not None else None
    finance_codes=set()
    for tx,_,_ in positives:
        require(len(tx.findall("finance-type"))<=1,"Duplicate transaction finance type")
        override=tx.find("finance-type")
        finance_codes.add(override.get("code") if override is not None else default_code)
    code=next(iter(finance_codes)) if len(finance_codes)==1 else None
    # Sector metadata is retrospective, and transaction-level sector tags may differ.
    if any(tx.findall("sector") for tx,_,_ in positives):
        primary,status,share=None,"transaction_sector_not_harmonized",None
    else:
        primary,status,share=sector_screen(act.findall("sector"))
    candidate=PROJECT.fullmatch(aid)
    return {"activity_id":aid,"iso3":lag["iso3"],"cohort_year":int(lag["cohort_year"]),
            "first_positive_commitment":day,"first_day_positive_amount":format(total,"f"),
            "native_currency":cur,"first_day_positive_transactions":len(positives),
            "log_first_day_usd":math.log(float(total)) if cur=="USD" else None,
            "finance_type_code":code,"finance_type_label":FINANCE.get(code,"other_or_unknown"),
            "finance_type_source":"transaction_override" if any(tx.find("finance-type") is not None for tx,_,_ in positives) else "activity_default",
            "sector_code_candidate":primary,"sector_status":status,"max_reported_sector_share":share,
            "sector_prefix_candidate":primary[:3] if primary else None,
            "candidate_project_group":candidate.group(1) if candidate else None,
            "metadata_vintage":"retrospective_snapshot_not_verified_at_commitment"}


def wdi_lookup(raw):
    require(hashlib.sha256(raw).hexdigest()==WDI_HASH,"Wrong WDI panel vintage")
    lookup={}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if r["indicator"] not in INDICATORS:continue
        key=(r["country"],int(r["year"]),r["indicator"])
        require(key not in lookup,"Duplicate WDI key")
        lookup[key]=r["value"] if r["status"]=="observed" else None
    return lookup


def attach_wdi(row,lookup):
    year=row["cohort_year"]-1
    row["wdi_reference_year"]=year
    for code,name in INDICATORS.items():
        v=lookup.get((row["iso3"],year,code))
        if v is not None:
            number=Decimal(v)
            require(number.is_finite(),"Nonfinite WDI value")
            require(number>0 if code in ("NY.GDP.PCAP.KD","SP.POP.TOTL") else 0<=number<=100,"Invalid WDI value")
        row[name]=v
    row["wdi_vintage"]="2026_snapshot_revised_not_point_in_time"
    return row


def summarize(rows):
    groups=Counter(r["candidate_project_group"] for r in rows if r["candidate_project_group"])
    country_groups=defaultdict(set)
    for r in rows:
        if r["candidate_project_group"]:country_groups[r["candidate_project_group"]].add(r["iso3"])
    return {"n":len(rows),"finance_type_counts":dict(sorted(Counter(r["finance_type_label"] for r in rows).items())),
            "currency_counts":dict(sorted(Counter(r["native_currency"] for r in rows).items())),
            "sector_status_counts":dict(sorted(Counter(r["sector_status"] for r in rows).items())),
            "sector_prefix_counts":dict(sorted(Counter(r["sector_prefix_candidate"] or "unassigned" for r in rows).items())),
            "usd_amount_eligible":sum(r["log_first_day_usd"] is not None for r in rows),
            "candidate_group_coverage":sum(groups.values()),"candidate_group_count":len(groups),
            "candidate_groups_with_multiple_activities":sum(v>1 for v in groups.values()),
            "largest_candidate_group":max(groups.values(),default=0),
            "candidate_groups_crossing_countries":sum(len(v)>1 for v in country_groups.values()),
            "wdi_missing_by_indicator":{name:sum(r[name] is None for r in rows) for name in INDICATORS.values()},
            "all_wdi_observed":sum(all(r[name] is not None for name in INDICATORS.values()) for r in rows),
            "usd_and_all_wdi_observed":sum(r["log_first_day_usd"] is not None and all(r[name] is not None for name in INDICATORS.values()) for r in rows),
            "first_day_multiple_transactions":sum(r["first_day_positive_transactions"]>1 for r in rows)}


def brief(r):
    return "\n".join(["# Baseline candidate covariates for ADB disbursement research",
          "**Independent AI-assisted portfolio research | 23 December 2026**","",
          f"Reconstructed {r['n']} eligible activities from the audited IATI archive. First-day positive commitments are dated transactions; sum only within the same native currency, with a log amount available only for USD. No FX conversion or later commitments used. Financing type uses the first-day transaction override where present, otherwise the activity default. Sector candidates use DAC vocabulary 1, a single unweighted label or a unique maximum among valid reported shares; ties remain unassigned.",
          "",f"Finance types: {r['finance_type_counts']}. Native currencies: {r['currency_counts']}. USD amount coverage: {r['usd_amount_eligible']}/{r['n']}. Sector quality: {r['sector_status_counts']}.",
          "",f"ID-pattern candidate grouping: {r['candidate_group_count']} groups, {r['candidate_groups_with_multiple_activities']} with multiple activities, maximum {r['largest_candidate_group']}. This is an unverified grouping proxy, not an official project count or validated clustering unit.",
          "",f"WDI joins use country and the year before the first commitment, without imputation. All six indicators observed for {r['all_wdi_observed']} activities; USD and all six observed for {r['usd_and_all_wdi_observed']}. Missing counts: {r['wdi_missing_by_indicator']}.",
          "","## Limitations and next steps",
          "The ADB classifications are from a later source snapshot and may have changed after commitment; WDI values are revised historical observations, not real-time releases. Earlier reference years reduce temporal overlap, but do not establish information availability at time zero. These are candidate features for retrospective association only, not a validated forecasting dataset. Do not use activity status, completion dates, results, actual disbursement or later commitments as baseline predictors. No model has been fitted; assess sparse groups, collinearity, selection and clustering before estimating associations.",
          "","## Sources",
          "- Asian Development Bank, IATI country activity files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/); [finance type](https://reference.iatistandard.org/en/iati-standard/203/codelists/financetype/), [sector vocabulary](https://reference.iatistandard.org/en/iati-standard/203/codelists/sectorvocabulary/).",
          "- World Bank WDI, archived panel; six indicators joined by prior reference year. [WDI archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579).",
          "- [ADB archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085). ADB composite fingerprint: "+r["source_fingerprint"]+". WDI panel SHA-256: "+r["wdi_sha256"]+". No institutional endorsement.",""])


def build(archive,wdi,output):
    archive=Path(archive);out=Path(output)
    require(not out.exists(),"Output exists")
    with TemporaryDirectory() as d:
        lag=Path(d)/"lag"
        prior=build_lags(archive,lag)
        with (lag/"activity_lags.csv").open(newline="",encoding="utf-8") as f:
            eligible={r["activity_id"]:r for r in csv.DictReader(f) if r["status"]=="eligible"}
    require(len(eligible)==prior["pooled"]["eligible_activities"],"Cohort mismatch")
    lookup=wdi_lookup((Path(wdi)/"outputs/panel.csv").read_bytes())
    rows=[];seen=set()
    for code in COUNTRY_MAP:
        raw=(archive/"raw"/(code+".xml")).read_bytes()
        for act in ET.fromstring(raw.decode("utf-8-sig")).findall("iati-activity"):
            aid=act.findtext("iati-identifier")
            if aid not in eligible:continue
            require(aid not in seen and eligible[aid]["iso3"]==COUNTRY_MAP[code],"Duplicate or country mismatch")
            seen.add(aid)
            rows.append(attach_wdi(extract(act,eligible[aid]),lookup))
    require(seen==set(eligible),"Missing eligible activities")
    rows.sort(key=lambda r:r["activity_id"])
    r=summarize(rows)
    r.update(source_fingerprint=prior["source_fingerprint"],wdi_sha256=WDI_HASH,source_audit=prior["source_audit"],
             metadata_timing="retrospective only; no point-in-time guarantee",model_fitted=False)
    out.mkdir(parents=True)
    with (out/"candidate_covariates.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"adb_covariates.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_covariates.md").write_text(brief(r),encoding="utf-8")
    print(json.dumps(r,indent=2,allow_nan=False))
    return r

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True);p.add_argument("--wdi",required=True)
    p.add_argument("--output",default="outputs/adb_covariates")
    a=p.parse_args();build(a.archive,a.wdi,a.output)
