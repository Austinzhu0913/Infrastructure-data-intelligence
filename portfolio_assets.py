"""Render a static portfolio from one verified live-data artifact (stdlib only)."""
import argparse
import csv
import hashlib
import json
import shutil
from html import escape
from pathlib import Path

LABELS = {
    "EG.ELC.ACCS.ZS": "Electricity access",
    "IT.NET.USER.ZS": "Internet use",
    "SH.H2O.BASW.ZS": "Basic drinking water",
    "SH.STA.BASS.ZS": "Basic sanitation",
}
NAMES = {"NPL":"Nepal","BGD":"Bangladesh","KHM":"Cambodia","IND":"India",
         "PAK":"Pakistan","IDN":"Indonesia","PHL":"Philippines","LAO":"Lao PDR",
         "LKA":"Sri Lanka","MNG":"Mongolia","THA":"Thailand","VNM":"Viet Nam"}


def text(x,y,s,size=14,fill="#253b50",weight="normal",anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>'


def box(x,y,w,h,color="#fff",r=8):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>'


def dashboard(summary, rows, coverage, output):
    items = summary["indicators"]
    total = sum(int(r["expected_rows"]) for r in coverage)
    valid = sum(int(r["observed_rows"]) for r in coverage)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="670" viewBox="0 0 1120 670" role="img">',
             '<title>Infrastructure data intelligence — 2022 service gaps</title>',
             box(0,0,1120,670,"#f1f5f8",0),box(0,0,1120,116,"#16324a",0),
             text(36,30,"INFRASTRUCTURE DATA INTELLIGENCE  /  RESEARCH SNAPSHOT",14,"#b8e4db","bold"),
             text(36,70,"Service access across selected Asian economies",29,"white","bold"),
             text(36,96,"2022 comparison | World Bank WDI | retrieved 22 Dec 2026",14,"#d7e4ef")]
    cards=[("Economies", "12", "Selected Asian sample"),
           ("Panel coverage", f"{valid/total:.2%}", f"{valid:,} of {total:,} observations"),
           ("Years", "2010–24", "Six WDI indicators"),
           ("Spatial features", str(4*12), "Four country-level maps")]
    for i,(label,value,sub) in enumerate(cards):
        x=36+i*265
        parts += [box(x,134,253,95),text(x+15,157,label,13,"#4e6478"),
                  text(x+15,190,value,29,"#126c65","bold"),text(x+15,212,sub,12)]
    parts += [box(36,246,625,359),box(679,246,405,359),
              text(54,276,"Estimated population gap",21,weight="bold"),
              text(54,296,"Millions of people in economies with valid data",12),
              text(697,276,"Where rate and scale differ",20,weight="bold"),
              text(697,296,"Highest percentage gap vs largest population gap",12)]
    scale=max(item["estimated_people_without_access_observed_countries"] for item in items)
    for i,item in enumerate(sorted(items,key=lambda r:-r["estimated_people_without_access_observed_countries"])):
        y=322+i*65
        value=item["estimated_people_without_access_observed_countries"]
        parts += [text(54,y,LABELS[item["indicator"]],14,weight="bold"),
                  box(54,y+9,500*value/scale,22,"#247b78",3),
                  text(637,y+26,f"{value/1e6:,.2f}",14,weight="bold",anchor="end"),
                  text(54,y+45,f"{item['countries_observed']}/12 economies",11,"#586e81")]
    for i,item in enumerate(items):
        y=321+i*65
        code=item["indicator"]
        observed=[r for r in rows if r["indicator"]==code and r["estimated_people_without_access"]]
        largest=max(observed,key=lambda r:float(r["estimated_people_without_access"]))
        parts += [text(697,y,LABELS[code],14,weight="bold"),
                  text(697,y+19,f"Rate: {NAMES[item['highest_gap_country']]} ({item['highest_gap_pp']:.1f}%)",13),
                  text(697,y+37,f"Scale: {NAMES[largest['country']]} ({float(largest['estimated_people_without_access'])/1e6:.1f}m)",13,"#126c65")]
    parts += [text(36,628,"Internet use excludes one economy with missing data. Service gaps overlap and cannot be summed.",12,"#4e6478"),
              text(36,647,"Access and usage proxies do not measure investment-financing needs. National estimates are approximate.",12,"#4e6478"),
              "</svg>"]
    output.write_text("\n".join(parts),encoding="utf-8")


def publish(artifact, output):
    source=Path(artifact)
    out=Path(output)
    out.mkdir(parents=True,exist_ok=True)
    summary=json.loads((source/"outputs/maps/summary.json").read_text())
    with (source/"outputs/access_gaps.csv").open() as f:
        rows=list(csv.DictReader(f))
    with (source/"outputs/coverage.csv").open() as f:
        coverage=list(csv.DictReader(f))
    assert len(rows)==48 and {r["year"] for r in rows}=={"2022"}
    assert sum(int(r["observed_rows"]) for r in coverage)==1077
    for i in summary["indicators"]:
        valid=[r for r in rows if r["indicator"]==i["indicator"] and r["estimated_people_without_access"]]
        assert sum(float(r["estimated_people_without_access"]) for r in valid)==i["estimated_people_without_access_observed_countries"]
    dashboard(summary,rows,coverage,out/"dashboard.svg")
    for code in LABELS:
        name=code.replace(".","_")+".svg"
        shutil.copyfile(source/"outputs/maps"/name,out/name)
    manifest={"source_workflow_run":50973016579,"source_artifact_id":17511996205,
              "comparison_year":2022,"retrieved_on":"2026-12-22",
              "assets_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob("*.svg"))}}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("Verified portfolio assets:",sorted(manifest["assets_sha256"]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact",default=".")
    p.add_argument("--output",default="assets")
    a=p.parse_args()
    publish(a.artifact,a.output)
