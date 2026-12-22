"""Compare 2010 and 2022 access rates on an indicator-specific matched country sample."""
import argparse
import csv
import json
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from pipeline import ACCESS

def analyze(path, start=2010, end=2022):
    with Path(path).open(encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    lookup={}
    for r in rows:
        if r["status"]=="observed" and r["indicator"] in ACCESS:
            key=(r["country"],int(r["year"]),r["indicator"])
            if key in lookup:
                raise ValueError(f"Duplicate observation: {key}")
            lookup[key]=Decimal(r["value"])
    countries=sorted({r["country"] for r in rows})
    out=[]
    for code in ACCESS:
        matched=[c for c in countries if (c,start,code) in lookup and (c,end,code) in lookup]
        if not matched:
            raise ValueError(f"No paired observations: {code}")
        a=sum(lookup[c,start,code] for c in matched)/len(matched)
        b=sum(lookup[c,end,code] for c in matched)/len(matched)
        out.append({"indicator":code,"matched_economies":len(matched),
                    "countries":matched,"start_mean_pct":float(a.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)),
                    "end_mean_pct":float(b.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)),
                    "change_pp":float((b-a).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))})
    return {"start_year":start,"end_year":end,"weighting":"unweighted matched-country arithmetic mean",
            "results":out}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--panel",default="outputs/panel.csv")
    p.add_argument("--output",default="outputs/matched_trends.json")
    p.add_argument("--start",type=int,default=2010)
    p.add_argument("--end",type=int,default=2022)
    a=p.parse_args()
    obj=analyze(a.panel,a.start,a.end)
    path=Path(a.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2)+"\n")
    print(json.dumps(obj,indent=2))
