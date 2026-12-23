"""Corroborate candidate project groups and audit sector labels without changing upstream records."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from adb_panel import independent_audit, require
from adb_disbursement_lag import HASH
from adb_cox import read_pinned

ID_PATTERN=re.compile(r"XM-DAC-46004-(\d{5}-\d{3})-(.+)")
PAGE=re.compile(r"/projects/(\d{5}-\d{3})/main/?")
DOC=re.compile(r"/sites/default/files/project-documents/(\d{5})/(\d{5}-\d{3})-")
# Manually reviewed on 2026-12-23; links to source evidence, not replicated pages.
EXTERNAL={
 "XM-DAC-46004-53382-002-LN4108":"https://www.adb.org/projects/53382-002/main",
 "XM-DAC-46004-49107-009-LN4113":"https://www.adb.org/projects/49107-009/main",
 "XM-DAC-46004-53192-003-LN4024":"https://www.adb.org/projects/53192-003/main"}
REGIONAL={"48118-002":"https://www.adb.org/projects/48118-002/main"}


def links(act):
    pages=set(); docs=set()
    for element in act.findall("document-link"):
        for value in element.get("url","").split(";"):
            try:
                u=urlsplit(value.strip())
                if u.scheme!="https" or u.hostname!="www.adb.org" or u.username or u.password or u.port not in (None,443):
                    continue
            except ValueError:
                continue
            p=PAGE.fullmatch(u.path)
            if p:pages.add(p[1])
            d=DOC.match(u.path)
            if d and d[1]==d[2][:5]:docs.add(d[2])
    return pages,docs


def project_evidence(act,aid,group):
    m=ID_PATTERN.fullmatch(aid)
    require(m is not None and m[1]==group,"Unexpected activity identifier")
    pages,docs=links(act)
    status=("exact_page" if pages=={group} else "page_conflict" if pages else
            "document_match" if group in docs else "no_match")
    return {"project_evidence_status":status,"page_candidates":";".join(sorted(pages)),
            "document_path_candidates":";".join(sorted(docs)),
            "manual_external_reference":EXTERNAL.get(aid,""),
            "regional_group_reference":REGIONAL.get(group,"")}


def unique_max(weights):
    top=max(weights.values())
    winners=[k for k,v in weights.items() if v==top]
    return winners[0] if len(winners)==1 else None


def sector_audit(elements):
    """Retain exact labels; duplicate-code aggregation is an explicit sensitivity only."""
    codes=[s.get("code","") for s in elements]
    raw=json.dumps([dict(s.attrib) for s in elements],sort_keys=True,separators=(",",":"))
    r={"raw_sector_attributes":raw,"duplicate_code":len(codes)!=len(set(codes)),
       "sector_audit_status":"invalid","strict_code":None,"strict_prefix":None,
       "aggregate_code_sensitivity":None,"aggregate_prefix_sensitivity":None}
    if not codes:
        r["sector_audit_status"]="missing";return r
    if any(s.get("vocabulary","1")!="1" for s in elements) or any(not re.fullmatch(r"\d{5}",c) for c in codes):
        return r
    if len(codes)==1 and elements[0].get("percentage") is None:
        r.update(sector_audit_status="single_label",strict_code=codes[0],strict_prefix=codes[0][:3],
                 aggregate_code_sensitivity=codes[0],aggregate_prefix_sensitivity=codes[0][:3]);return r
    try:
        weights=[Decimal(s.get("percentage","")) for s in elements]
        if any(not w.is_finite() or not 0<=w<=100 for w in weights) or sum(weights)!=100:return r
    except (InvalidOperation,ValueError):return r
    by_code=defaultdict(Decimal);by_prefix=defaultdict(Decimal)
    for c,w in zip(codes,weights):
        by_code[c]+=w;by_prefix[c[:3]]+=w
    exact=unique_max(by_code);prefix=unique_max(by_prefix)
    r.update(sector_audit_status="duplicate_valid_total" if r["duplicate_code"] else "unique_codes_valid_total",
             aggregate_code_sensitivity=exact,aggregate_prefix_sensitivity=prefix)
    if not r["duplicate_code"]:
        r.update(strict_code=exact,strict_prefix=prefix)
    return r


def summarize(rows):
    evidence=Counter(r["project_evidence_status"] for r in rows)
    groups=defaultdict(set)
    for r in rows:groups[r["candidate_project_group"]].add(r["iso3"])
    require(set(EXTERNAL)=={r["activity_id"] for r in rows if r["project_evidence_status"] in ("page_conflict","no_match")},"Exception set changed; manual review required")
    return {"n":len(rows),"project_evidence_counts":dict(sorted(evidence.items())),
            "manual_exception_references":EXTERNAL,"regional_reference":REGIONAL,
            "candidate_group_count":len(groups),"cross_country_groups":sorted(k for k,v in groups.items() if len(v)>1),
            "sector_status_counts":dict(sorted(Counter(r["sector_audit_status"] for r in rows).items())),
            "strict_exact_code_assigned":sum(bool(r["strict_code"]) for r in rows),
            "strict_aggregate_prefix_assigned":sum(bool(r["strict_prefix"]) for r in rows),
            "sensitivity_exact_code_assigned":sum(bool(r["aggregate_code_sensitivity"]) for r in rows),
            "sensitivity_aggregate_prefix_assigned":sum(bool(r["aggregate_prefix_sensitivity"]) for r in rows),
            "strict_prefix_counts":dict(sorted(Counter(r["strict_prefix"] or "unassigned" for r in rows).items())),
            "sensitivity_prefix_counts":dict(sorted(Counter(r["aggregate_prefix_sensitivity"] or "unassigned" for r in rows).items())),
            "changed_strict_prefix_to_sensitivity":sum(r["strict_prefix"]!=r["aggregate_prefix_sensitivity"] for r in rows),
            "limitations":"Archive links corroborate identifiers but do not independently verify every project. Three anomalous loans and one regional project manually checked against ADB pages. Candidate groups are not validated independent clusters. Duplicate-code weight summation is sensitivity only, not a correction of publisher data. Three-digit prefixes are descriptive, not verified economic sectors or financial allocations. No regression fitted."}


def brief(r):
    lines=["# ADB activity-to-project evidence and sector label audit",
           "**Independent AI-assisted portfolio research | 23 December 2026**","",
           f"Reconciled archived IATI data and inspected {r['n']} eligible activities. Candidate grouping was not changed. Link evidence counts: {r['project_evidence_counts']}. The archived publisher links are internal corroboration only. Three anomalous records were manually checked against official ADB project pages:",
           ""]
    for aid,url in EXTERNAL.items():lines.append(f"- [{aid}]({url}): the official project number and loan number support the activity identifier.")
    lines+=["","The [Greater Mekong Subregion Health Security Project](https://www.adb.org/projects/48118-002/main) is regional; the cross-country candidate group remains intact. No other project pages were independently verified in this audit.","",
            "## Sector labeling","The original exact-code screen is preserved. For unique DAC codes with valid shares totaling 100%, sum shares by three-digit prefix and select a unique maximum; ties remain unassigned. Single unweighted labels are retained. Duplicate-code shares can be summed only in a separately labeled sensitivity, assuming entries represent additive shares. This assumption is not verified with the publisher. No financial amounts are allocated.","",
            "| Labeling rule | Assigned activities |","|---|---:|",
            f"| Strict exact five-digit code | {r['strict_exact_code_assigned']} |",
            f"| Strict aggregated three-digit prefix | {r['strict_aggregate_prefix_assigned']} |",
            f"| Duplicate aggregation sensitivity, exact code | {r['sensitivity_exact_code_assigned']} |",
            f"| Duplicate aggregation sensitivity, prefix | {r['sensitivity_aggregate_prefix_assigned']} |",
            "",f"Sector quality counts: {r['sector_status_counts']}. The three-digit screen is not a verified official infrastructure taxonomy. Source labels and candidate evidence are retained in the artifact. No fitted model or causal results are produced.","",
            "## Sources","- Asian Development Bank IATI country activity files, [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), [audited archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51070656085).",
            "- [IATI sector element specification](https://reference.iatistandard.org/en/iati-standard/203/activity-standard/iati-activities/iati-activity/sector/): repeated sector elements and within-vocabulary shares totaling 100%.",
            "- [Prior covariate archive](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51240413456). Composite source fingerprint: "+r["source_fingerprint"]+". No institutional endorsement.",""]
    return "\n".join(lines)


def build(archive,covariates,output):
    root=Path(archive);out=Path(output)
    require(not out.exists(),"Output exists")
    meta=json.loads((root/"manifest.json").read_text())
    fingerprint=hashlib.sha256(json.dumps({k:v["source_sha256"] for k,v in meta["countries"].items()},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    require(fingerprint==HASH,"Unexpected source vintage")
    audit=independent_audit(root)
    require(audit["status"]=="pass","Source audit failed")
    c={r["activity_id"]:r for r in csv.DictReader(io.StringIO(read_pinned(Path(covariates)/"candidate_covariates.csv")))}
    require(len(c)==577,"Unexpected cohort")
    rows=[]
    for code in sorted(meta["countries"]):
        raw=(root/"raw"/(code+".xml")).read_bytes()
        for a in ET.fromstring(raw.decode("utf-8-sig")).findall("iati-activity"):
            aid=a.findtext("iati-identifier")
            if aid not in c:continue
            prior=c[aid]
            require(prior["iso3"]==meta["countries"][code]["iso3"],"Country mismatch")
            group=prior["candidate_project_group"]
            r={"activity_id":aid,"iso3":prior["iso3"],"candidate_project_group":group,
               **project_evidence(a,aid,group),**sector_audit(a.findall("sector"))}
            require((r["strict_code"] or "")==prior["sector_code_candidate"],"Prior strict sector mismatch")
            rows.append(r)
    require(len(rows)==len(c) and {r["activity_id"] for r in rows}==set(c),"Activity coverage mismatch")
    rows.sort(key=lambda r:r["activity_id"])
    report=summarize(rows);report.update(source_fingerprint=fingerprint,source_audit=audit)
    out.mkdir(parents=True)
    with (out/"activity_evidence.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"adb_project_sector_audit.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"adb_project_sector_audit.md").write_text(brief(report),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True);p.add_argument("--covariates",required=True)
    p.add_argument("--output",default="outputs/adb_project_sector_audit")
    a=p.parse_args();build(a.archive,a.covariates,a.output)
