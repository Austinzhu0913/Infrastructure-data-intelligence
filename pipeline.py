"""Reproducible World Development Indicators infrastructure panel."""
import argparse
import csv
import json
import math
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

COUNTRIES = ("BGD", "KHM", "IND", "IDN", "LAO", "MNG", "NPL", "PAK",
             "PHL", "LKA", "THA", "VNM")
INDICATORS = {
    "EG.ELC.ACCS.ZS": ("electricity access", "% of population", 0, 100),
    "IT.NET.USER.ZS": ("internet use", "% of population", 0, 100),
    "SH.H2O.BASW.ZS": ("at least basic drinking water", "% of population", 0, 100),
    "SH.STA.BASS.ZS": ("at least basic sanitation", "% of population", 0, 100),
    "SP.POP.TOTL": ("population", "people", 0, None),
    "NY.GDP.PCAP.KD": ("GDP per capita", "constant US dollars", 0, None),
}
ACCESS = tuple(k for k, v in INDICATORS.items() if v[1] == "% of population")
BASE = "https://api.worldbank.org/v2"
SCHEMA = """
CREATE TABLE IF NOT EXISTS indicators (
 code TEXT PRIMARY KEY, label TEXT NOT NULL, unit TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations (
 country TEXT NOT NULL, year INTEGER NOT NULL, indicator TEXT NOT NULL,
 value REAL, status TEXT NOT NULL CHECK(status IN ('observed','missing','not_returned','invalid')),
 source_updated TEXT, retrieved_at TEXT NOT NULL,
 PRIMARY KEY(country,year,indicator),
 FOREIGN KEY(indicator) REFERENCES indicators(code),
 CHECK((status='observed' AND value IS NOT NULL) OR
       (status!='observed' AND value IS NULL)));
CREATE TABLE IF NOT EXISTS ingestion_runs (
 retrieved_at TEXT PRIMARY KEY, start_year INTEGER, end_year INTEGER,
 countries TEXT, expected_rows INTEGER);
"""


def get_json(url, attempts=3):
    for attempt in range(attempts):
        try:
            with urlopen(url, timeout=45) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)


def fetch_indicator(code, start, end, countries=COUNTRIES, reader=get_json):
    endpoint = BASE + "/country/" + ";".join(countries) + "/indicator/" + code
    page, result, updated = 1, [], None
    while True:
        query = urlencode({"format": "json", "source": 2, "date": f"{start}:{end}",
                           "per_page": 1000, "page": page})
        payload = reader(endpoint + "?" + query)
        if not isinstance(payload, list) or len(payload) != 2 or not isinstance(payload[0], dict):
            raise ValueError(f"Unexpected WDI response: {code}")
        meta, rows = payload
        if not isinstance(rows, list) or int(meta.get("page", 0)) != page:
            raise ValueError(f"Invalid page: {code} {page}")
        if page == 1:
            updated = meta.get("lastupdated")
        elif updated != meta.get("lastupdated"):
            raise ValueError(f"Source changed during pagination: {code}")
        result.extend(rows)
        if page >= int(meta["pages"]):
            if len(result) != int(meta["total"]):
                raise ValueError(f"Incomplete response: {code}")
            return result, updated
        page += 1


def normalize(rows, code, start, end, countries, updated, retrieved):
    expected = {(c, y) for c in countries for y in range(start, end + 1)}
    seen = {}
    _, _, low, high = INDICATORS[code]
    for row in rows:
        key = (row["countryiso3code"], int(row["date"]))
        if key not in expected or row["indicator"]["id"] != code:
            raise ValueError(f"Unexpected observation: {code} {key}")
        if key in seen:
            raise ValueError(f"Duplicate observation: {code} {key}")
        raw = row["value"]
        if raw is None:
            value, status = None, "missing"
        elif (isinstance(raw, (int, float)) and not isinstance(raw, bool)
              and math.isfinite(raw) and raw >= low and (high is None or raw <= high)):
            value, status = float(raw), "observed"
        else:
            value, status = None, "invalid"
        seen[key] = (value, status)
    return [(c, y, code, *seen.get((c, y), (None, "not_returned")), updated, retrieved)
            for c, y in sorted(expected)]


def build(db_path, start, end, countries=COUNTRIES, fetcher=fetch_indicator):
    if start > end or not countries or len(set(countries)) != len(countries):
        raise ValueError("Invalid year range or country selection")
    retrieved = datetime.now(timezone.utc).isoformat()
    panel = []
    # Fetch and validate all series before touching the existing database.
    for code in INDICATORS:
        rows, updated = fetcher(code, start, end, countries)
        if not rows:
            raise ValueError(f"No records returned for {code}")
        panel.extend(normalize(rows, code, start, end, countries, updated, retrieved))
    if not any(row[4] == "observed" for row in panel):
        raise ValueError("No valid observations retrieved")
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(SCHEMA)
        with conn:
            conn.executemany("INSERT OR REPLACE INTO indicators VALUES(?,?,?)",
                             [(c, v[0], v[1]) for c, v in INDICATORS.items()])
            # A refresh replaces only the requested country/year/indicator keys.
            conn.executemany("INSERT OR REPLACE INTO observations VALUES(?,?,?,?,?,?,?)", panel)
            conn.execute("INSERT INTO ingestion_runs VALUES(?,?,?,?,?)",
                         (retrieved, start, end, ",".join(countries), len(panel)))
    return len(panel)


def export_csv(conn, sql, params, target):
    cursor = conn.execute(sql, params)
    with target.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([col[0] for col in cursor.description])
        writer.writerows(cursor)


def report(db_path, out_dir, year):
    if not Path(db_path).is_file():
        raise FileNotFoundError(db_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        export_csv(conn, """
            SELECT indicator, COUNT(*) expected_rows,
                   SUM(status='observed') observed_rows,
                   SUM(status='missing') missing_rows,
                   SUM(status='not_returned') not_returned_rows,
                   SUM(status='invalid') invalid_rows,
                   ROUND(100.0*SUM(status='observed')/COUNT(*),2) coverage_pct
            FROM observations GROUP BY indicator ORDER BY indicator
            """, (), out / "coverage.csv")
        export_csv(conn, """
            SELECT a.country,a.year,a.indicator,i.label,
                   a.value access_pct, 100-a.value gap_percentage_points,
                   CASE WHEN p.status='observed' AND a.status='observed'
                        THEN ROUND(p.value*(100-a.value)/100) END estimated_people_without_access,
                   a.status, p.status population_status,
                   a.source_updated,a.retrieved_at
            FROM observations a JOIN indicators i ON a.indicator=i.code
            LEFT JOIN observations p ON a.country=p.country AND a.year=p.year
                 AND p.indicator='SP.POP.TOTL'
            WHERE a.year=? AND i.unit='% of population'
            ORDER BY a.indicator, a.value IS NULL, a.value, a.country
            """, (year,), out / "access_gaps.csv")
        export_csv(conn, "SELECT * FROM observations ORDER BY country,year,indicator",
                   (), out / "panel.csv")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="data/infrastructure.sqlite")
    p.add_argument("--output", default="outputs")
    p.add_argument("--start", type=int, default=2010)
    p.add_argument("--end", type=int, default=2024)
    p.add_argument("--year", type=int, default=2022)
    p.add_argument("--report-only", action="store_true")
    args = p.parse_args()
    if not args.report_only:
        print("Panel rows written:", build(args.db, args.start, args.end))
    report(args.db, args.output, args.year)
    print("CSV reports saved to", args.output)


if __name__ == "__main__":
    main()
