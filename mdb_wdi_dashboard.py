"""Descriptive pre-cohort WDI and World Bank project dashboard (stdlib only)."""
import argparse
from collections import Counter
import csv
import hashlib
from html import escape
import json
from pathlib import Path
import sqlite3
from archive_audit import compute, reconcile as audit_wdi, records, COUNTRIES, ACCESS
from mdb_reconcile import reconcile, require, nullable_sum
from mdb_sector_coverage import classify

WDI_HASH="685423aa6a174b22704640b1a0e48168197257fed6edd5db7a2dcdbc0337c8e1"
MDB_HASH="90a0f21672943594baaa30ec424a27d7f0ec307f1e06a2f2018980791b313614"
NAMES=dict(zip(COUNTRIES,("Bangladesh","Cambodia","India","Indonesia","Lao PDR","Mongolia","Nepal","Pakistan","Philippines","Sri Lanka","Thailand","Viet Nam")))
FIELDS=("electricity","internet_use","basic_water","basic_sanitation")
GROUPS=("energy","digital","water_sanitation_waste","transport")


def country_rows(panel,projects,quality,countries=COUNTRIES):
    """2019 baseline and 2020–24 cohort counts; no causal or sector amount inference."""
    require(set(quality)==set(countries),"Query coverage differs from WDI sample")
    lookup={}
    for row in panel:
        if int(row["year"])!=2019:
            continue
        key=(row["country"],row["indicator"])
        require(key not in lookup,"Duplicate baseline observation")
        lookup[key]=float(row["value"]) if row["status"]=="observed" else None
    require(len({p["project_id"] for p in projects})==len(projects),"Duplicate project ID")
    require(all(p["iso3"] in countries and 2020<=p["approval_year"]<=2024 for p in projects),"Unexpected project scope")
    result=[]
    for c in sorted(countries):
        subset=[p for p in projects if p["iso3"]==c]
        require(len(subset)==quality[c]["included"],f"Country count mismatch {c}")
        counts=Counter()
        group_counts=Counter()
        for p in subset:
            status,_,groups=classify(json.loads(p["sector_raw_json"]))
            counts[status]+=1
            group_counts.update(groups)
        population=lookup[c,"SP.POP.TOTL"]
        matched=counts["selected_label_match"]
        row={"iso3":c,"country":NAMES.get(c,c),"baseline_year":2019,
             "approval_start":2020,"approval_end":2024,"population_2019":population}
        row.update({name:lookup[c,code] for name,code in zip(FIELDS,ACCESS)})
        row.update({"query_status":"eligible_records" if subset else "no_eligible_api_records",
                    "project_count":len(subset),"matched_projects":matched,
                    "unmatched_projects":counts["no_selected_label_match"],
                    "missing_or_unrecognized_sector":counts["missing"]+counts["unrecognized_format"],
                    "api_reported_total_usd":nullable_sum([p["current_total_usd"] for p in subset]),
                    "matched_projects_per_million_2019":round(matched*1e6/population,3) if subset and population and population>0 else None})
        row.update({g+"_count":group_counts[g] for g in GROUPS})
        result.append(row)
    return result


def fmt(x, digits=1):
    return "—" if x is None else f"{x:,.{digits}f}"


def markdown(rows):
    total=sum(r["project_count"] for r in rows)
    matched=sum(r["matched_projects"] for r in rows)
    unknown=sum(r["missing_or_unrecognized_sector"] for r in rows)
    active=[r for r in rows if r["project_count"]]
    leaders=sorted(active,key=lambda r:-r["matched_projects"])
    density=sorted((r for r in active if r["matched_projects_per_million_2019"] is not None),key=lambda r:-r["matched_projects_per_million_2019"])
    lines=["# Development finance and infrastructure access: a descriptive screening brief",
           "**22 December 2026 | Independent, AI-assisted portfolio research**",
           "",
           f"The World Bank Projects & Operations snapshot contains {total} eligible projects in {len(active)} of {len(rows)} queried economies, approved in 2020–2024. {matched} match selected infrastructure sector labels; {unknown} have missing or unrecognized sector information. WDI service indicators from 2019 provide a pre-cohort baseline, not a counterfactual.",
           "",
           f"**Scale versus intensity.** {leaders[0]['country']} has the largest number of matched projects ({leaders[0]['matched_projects']}). {density[0]['country']} has the highest matched-project count per million 2019 residents ({fmt(density[0]['matched_projects_per_million_2019'],3)}). A project count is not investment size, impact or unmet need. Population normalization changes the descriptive question and can emphasize small economies.",
           "",
           "**Country comparison** (2019 WDI percentages; subsequent 2020–2024 approval cohort; USD billions are API fields at retrieval, not net exposure).",
           "",
           "| Economy | Electricity % | Internet use % | Basic water % | Basic sanitation % | All projects | Matched | Unknown sector | Matched / million | API total USD bn |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        vals=[r["country"],*[fmt(r[k]) for k in FIELDS],str(r["project_count"]),str(r["matched_projects"]),
              str(r["missing_or_unrecognized_sector"]),fmt(r["matched_projects_per_million_2019"],3),
              fmt(None if r["api_reported_total_usd"] is None else r["api_reported_total_usd"]/1e9,3)]
        lines.append("| "+" | ".join(vals)+" |")
    lines += ["","A dash denotes unavailable/not applicable, not zero financing. Zero projects denotes no eligible API records for that query; it is not proof of absent financing. Matched counts use the narrow exact-label screen; projects with missing or unmatched labels may still concern infrastructure. No sector-level financing allocations, regressions or causal impact claims are made.",
              "",
              "## Research implications",
              "Compare access deficits with project objectives, financing instruments, subnational coverage, procurement readiness and implementation progress before drawing investment conclusions. Internet use is not network availability. World Bank projects are only one financing channel; private, domestic and other MDB funding are omitted. Selection, missing sector labels, project-size heterogeneity and country scale preclude a funding-adequacy ranking.",
              "",
              "## Provenance",
              "- World Bank [WDI](https://datatopics.worldbank.org/world-development-indicators/), [archived workflow](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/50973016579), panel SHA-256: `"+WDI_HASH+"`.",
              "- World Bank [Projects & Operations](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations), [expanded workflow](https://github.com/Austinzhu0913/Infrastructure-data-intelligence/actions/runs/51018337962), normalized rows SHA-256: `"+MDB_HASH+"`.",
              "- Both snapshots retrieved 22 December 2026. See repository methods and upstream dataset terms. No institutional endorsement or investment recommendation.",""]
    return "\n".join(lines)


def svg(rows):
    # Compact 12-row report; bars represent project counts only, not dollars.
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 660" width="1180" height="660" role="img"><title>Development finance and pre-cohort infrastructure access</title>',
         '<rect width="1180" height="660" fill="#f1f5f8"/>','<rect width="1180" height="106" fill="#16324a"/>']
    def text(x,y,s,size=14,color="#253b50",weight="normal",anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    text(24,34,"DEVELOPMENT FINANCE INTELLIGENCE",14,"#b8e4db","bold")
    text(24,70,"2019 service access | 2020–24 World Bank project cohort",27,"white","bold")
    text(24,91,"Selected Asian economies • archived 22 Dec 2026",13,"#d7e4ef")
    total=sum(r["project_count"] for r in rows);matched=sum(r["matched_projects"] for r in rows);unknown=sum(r["missing_or_unrecognized_sector"] for r in rows)
    text(24,137,f"{total} eligible projects   /   {matched} selected-label matches   /   {unknown} unknown sector",21,weight="bold")
    text(24,164,"Economy",13,weight="bold")
    for x,label in zip((220,330,440,550),("Electricity","Internet use","Basic water","Sanitation")):
        text(x,164,label,12,weight="bold",anchor="middle")
    text(688,164,"All / matched projects",13,weight="bold")
    text(1030,164,"API USD bn",13,weight="bold",anchor="middle")
    text(1148,164,"Unknown",12,weight="bold",anchor="end")
    scale=max(1,max(r["project_count"] for r in rows))
    for i,r in enumerate(rows):
        y=189+i*33
        out.append(f'<rect x="16" y="{y-17}" width="1148" height="31" rx="3" fill="{["#ffffff","#e8eef2"][i%2]}"/>')
        text(26,y+3,r["country"],14,weight="bold")
        for x,k in zip((220,330,440,550),FIELDS):
            v=r[k]
            if v is not None:
                out.append(f'<rect x="{x-42}" y="{y-12}" width="{84*v/100:.2f}" height="20" rx="3" fill="#a5cfc6"/>')
            text(x,y+3,fmt(v),13,anchor="middle")
        out.append(f'<rect x="625" y="{y-10}" width="{240*r["project_count"]/scale:.2f}" height="16" rx="2" fill="#b8c8d4"/>')
        out.append(f'<rect x="625" y="{y-10}" width="{240*r["matched_projects"]/scale:.2f}" height="16" rx="2" fill="#247b78"/>')
        text(925,y+3,f'{r["project_count"]} / {r["matched_projects"]}',13,anchor="end")
        text(1030,y+3,fmt(None if r["api_reported_total_usd"] is None else r["api_reported_total_usd"]/1e9,2),13,anchor="middle")
        text(1148,y+3,r["missing_or_unrecognized_sector"],13,anchor="end")
    text(24,598,"WDI percentages are pre-cohort service access/use; green bars show selected sector-label matches.",13)
    text(24,620,"API amount fields are all-sector, not verified net commitments. No amount allocation or causal inference.",13)
    text(24,642,"Zero query results ≠ zero financing. Unknown sectors and narrow label selection limit interpretation.",13)
    out.append("</svg>")
    return "\n".join(out)+"\n"


def build(wdi,mdb,output,reference):
    wdi,mdb,out=Path(wdi),Path(mdb),Path(output)
    raw=(wdi/"outputs/panel.csv").read_bytes()
    require(hashlib.sha256(raw).hexdigest()==WDI_HASH,"Wrong WDI snapshot")
    audit_wdi(compute(raw),reference)
    src=mdb/"mdb_expanded"
    audit=reconcile(src,[])
    require(audit["normalized_rows_sha256"]==MDB_HASH,"Wrong MDB snapshot")
    meta=json.loads((src/"quality.json").read_text())
    require((meta["approval_year_start"],meta["approval_year_end"])==(2020,2024),"Wrong cohort")
    with sqlite3.connect((src/"projects.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as c:
        c.row_factory=sqlite3.Row
        projects=[dict(r) for r in c.execute("SELECT * FROM projects ORDER BY project_id")]
    rows=country_rows(records(raw),projects,meta["quality"])
    sector=json.loads((mdb/"mdb_sector/sector_coverage.json").read_text())
    require(sector["source_snapshot_sha256"]==MDB_HASH,"Sector snapshot mismatch")
    for label,key in (("selected_label_match","matched_projects"),("no_selected_label_match","unmatched_projects")):
        require(sum(r[key] for r in rows)==sector["classification_counts"].get(label,0),"Sector count mismatch")
    require(sum(r["missing_or_unrecognized_sector"] for r in rows)==sum(sector["classification_counts"].get(k,0) for k in ("missing","unrecognized_format")),"Unknown sector count mismatch")
    for g in GROUPS:
        require(sum(r[g+"_count"] for r in rows)==sector["group_counts"].get(g,0),"Group count mismatch")
    require(nullable_sum([r["api_reported_total_usd"] for r in rows])==audit["api_total_usd"],"Amount field sum mismatch")
    out.mkdir(parents=True,exist_ok=True)
    with (out/"country_comparison.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (out/"mdb_wdi_dashboard.svg").write_text(svg(rows),encoding="utf-8")
    (out/"mdb_wdi_research_brief.md").write_text(markdown(rows),encoding="utf-8")
    report={"wdi_sha256":WDI_HASH,"mdb_sha256":MDB_HASH,"wdi_baseline_year":2019,
            "approval_cohort":[2020,2024],"mdb_retrieved_utc":meta["retrieved_utc"],
            "countries":rows,"checks":"both source audits, sector counts and amount sums passed"}
    (out/"mdb_wdi_summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wdi",required=True)
    p.add_argument("--mdb",required=True)
    p.add_argument("--output",default="outputs/mdb_wdi")
    p.add_argument("--reference",default="results/2026-12-22")
    a=p.parse_args()
    build(a.wdi,a.mdb,a.output,a.reference)
