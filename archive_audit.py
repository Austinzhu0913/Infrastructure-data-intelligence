"""Independently reconcile a WDI snapshot against its published derived results.

No network access, database writes, or imports from the ingestion/reporting code.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import ZipFile

ACCESS = ("EG.ELC.ACCS.ZS", "IT.NET.USER.ZS", "SH.H2O.BASW.ZS", "SH.STA.BASS.ZS")
CODES = (*ACCESS, "SP.POP.TOTL", "NY.GDP.PCAP.KD")
COUNTRIES = ("BGD", "KHM", "IND", "IDN", "LAO", "MNG", "NPL", "PAK", "PHL", "LKA", "THA", "VNM")
STATUSES = ("observed", "missing", "not_returned", "invalid")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def read_snapshot(path):
    path = Path(path)
    if path.is_dir():
        return (path / "outputs/panel.csv").read_bytes()
    with ZipFile(path) as z:
        return z.read("outputs/panel.csv")


def compute(raw, countries=COUNTRIES, first=2010, last=2024, start=2010, end=2022):
    require(first <= start < end <= last, "Invalid audit years")
    require(bool(countries) and len(set(countries)) == len(countries), "Invalid country list")
    expected = {(c, y, i) for c in countries for y in range(first, last+1) for i in CODES}
    panel = {}
    counts = Counter()
    for row in records(raw):
        key = (row["country"], int(row["year"]), row["indicator"])
        require(key in expected, f"Unexpected key: {key}")
        require(key not in panel, f"Duplicate key: {key}")
        status = row["status"]
        require(status in STATUSES, f"Unknown status: {key}")
        counts[key[2], status] += 1
        if status == "observed":
            val = Decimal(row["value"])
            require(math.isfinite(val) and val >= 0 and (key[2] not in ACCESS or val <= 100),
                    f"Invalid observed value: {key}")
        else:
            require(row["value"] == "", f"Non-observed row contains value: {key}")
            val = None
        panel[key] = val
    require(set(panel) == expected, "Incomplete expected panel")
    coverage = {}
    for code in CODES:
        n = len(countries)*(last-first+1)
        coverage[code] = {"expected_rows": n, **{s+"_rows": counts[code,s] for s in STATUSES},
                          "coverage_pct": round(100*counts[code,"observed"]/n, 2)}
    trends, gaps = [], []
    for code in ACCESS:
        matched = sorted(c for c in countries if panel[c,start,code] is not None and panel[c,end,code] is not None)
        require(bool(matched), f"No paired observations: {code}")
        a = sum(panel[c,start,code] for c in matched)/len(matched)
        b = sum(panel[c,end,code] for c in matched)/len(matched)
        rounded = lambda x: float(x.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))
        trends.append({"indicator":code,"matched_economies":len(matched),"countries":matched,
                       "start_mean_pct":rounded(a),"end_mean_pct":rounded(b),"change_pp":rounded(b-a)})
        rates = {c:100-panel[c,end,code] for c in countries if panel[c,end,code] is not None}
        require(bool(rates), f"No observed access values: {code}")
        # SQL ROUND for nonnegative counts: round each country before aggregation.
        population_gaps = {c:int((rate*panel[c,end,"SP.POP.TOTL"]/100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
                           for c,rate in rates.items() if panel[c,end,"SP.POP.TOTL"] is not None}
        highest = max(sorted(rates), key=rates.get)
        largest = max(sorted(population_gaps), key=population_gaps.get) if population_gaps else None
        gaps.append({"indicator":code,"year":end,"countries_observed":len(rates),
                     "countries_with_population_estimate":len(population_gaps),
                     "estimated_people_without_access_observed_countries":sum(population_gaps.values()),
                     "highest_gap_country":highest,"highest_gap_pp":float(rates[highest]),
                     "largest_population_gap_country":largest,
                     "largest_population_gap_people":population_gaps.get(largest)})
    return {"panel_sha256":hashlib.sha256(raw).hexdigest(),"expected_keys":len(expected),
            "observed_keys":sum(counts[c,"observed"] for c in CODES),
            "coverage":coverage,"start_year":start,"end_year":end,"trends":trends,"gaps":gaps}


def reconcile(result, reference_dir):
    ref = Path(reference_dir)
    coverage = {r["indicator"]:r for r in records((ref/"coverage.csv").read_bytes())}
    require(set(coverage)==set(result["coverage"]), "Coverage indicator mismatch")
    for code, values in result["coverage"].items():
        for key, val in values.items():
            require(float(coverage[code][key])==val, f"Coverage mismatch: {code} {key}")
    published = json.loads((ref/"matched_trends.json").read_text())
    require(published["start_year"]==result["start_year"] and published["end_year"]==result["end_year"],
            "Trend year mismatch")
    require(len(published["results"]) == len(result["trends"]), "Matched trend count mismatch")
    for expected, actual in zip(published["results"], result["trends"]):
        require(expected == actual, f"Matched trend mismatch: expected {expected}, computed {actual}")
    gis = json.loads((ref/"gis_summary.json").read_text())
    require(str(gis["comparison_year"])==str(result["end_year"]), "Gap year mismatch")
    by_code = {r["indicator"]:r for r in gis["indicators"]}
    require(len(gis["indicators"])==len(ACCESS) and set(by_code)==set(ACCESS), "Gap indicator mismatch")
    for row in result["gaps"]:
        for key, val in by_code[row["indicator"]].items():
            if key=="highest_gap_pp":
                require(math.isclose(row[key],val,rel_tol=0,abs_tol=1e-9), f"Gap rate mismatch: {row['indicator']}")
            else:
                require(row[key]==val, f"Gap mismatch: {row['indicator']} {key}")
    return {"coverage":"pass","matched_trends":"pass","gis_summary":"pass"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact", required=True, help="Original artifact ZIP or extracted root")
    p.add_argument("--reference", default="results/2026-12-22")
    p.add_argument("--expected-sha256", required=True, help="SHA-256 of original panel.csv, not ZIP")
    p.add_argument("--output", default="outputs/archive_audit.json")
    a = p.parse_args()
    raw = read_snapshot(a.artifact)
    require(hashlib.sha256(raw).hexdigest()==a.expected_sha256, "Panel snapshot SHA-256 mismatch")
    result = compute(raw)
    result["checks"] = reconcile(result,a.reference)
    target=Path(a.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
