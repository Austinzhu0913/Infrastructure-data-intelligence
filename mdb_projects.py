"""World Bank project-level financing pilot; stdlib only.

API-reported commitment fields at retrieval, grouped by calendar approval year.
Not disbursements, original annual commitments, or infrastructure-only financing.
"""
import argparse
import csv
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

API = "https://search.worldbank.org/api/v2/projects"
RECENT_API = "https://search.worldbank.org/api/v3/projects"
RECENT_WINDOW = (2025, 2027)
RECENT_UNIT = "USD; v3 curr_*_commitment fields in whole USD"
SOURCE = "https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations"
COUNTRY_MAP = {"BD":"BGD", "KH":"KHM", "IN":"IND", "ID":"IDN", "LA":"LAO", "MN":"MNG",
               "NP":"NPL", "PK":"PAK", "PH":"PHL", "LK":"LKA", "TH":"THA", "VN":"VNM"}
PILOT_COUNTRIES = ("BD", "IN", "PK")
FIELDS = "id,project_name,countrycode,boardapprovaldate,status,projectstatusdisplay,curr_total_commitment,curr_ibrd_commitment,curr_ida_commitment,lendinginstr,sector"
AMOUNTS = ("curr_total_commitment","curr_ibrd_commitment","curr_ida_commitment")
AMOUNT_UNIT = "USD; curr_*_commitment fields scaled from USD millions"
AMOUNT_BASIS = "API-reported commitment fields at retrieval, grouped by approval year; effective date and net exposure unverified"
SCOPE = "all sectors; active/closed; uniquely attributable country projects only"
PAGE_SIZE = 100
MAX_PAGES = 20


def get_json(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent":"IndependentResearchPortfolio/1.0","Accept":"application/json"}), timeout=40) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            retry = exc.headers.get("Retry-After", "")
            time.sleep(min(120, int(retry)) if retry.isdigit() else 2**(attempt+1))
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2**(attempt+1))
    raise RuntimeError("Unreachable")


def pages(country, start, end, fetch=get_json, page_size=PAGE_SIZE, *, cutoff=None):
    """Fail closed on unstable totals, duplicate IDs or incomplete pages."""
    if country not in COUNTRY_MAP or not 1 <= page_size <= 100 or not 1947 <= start <= end <= 2100:
        raise ValueError("Invalid pilot query")
    rows = {}
    total = None
    for p in range(MAX_PAGES):
        q = {"format":"json","countrycode_exact":country,"strdate":f"{start}-01-01",
             "enddate":f"{end}-12-31","rows":page_size,"os":p*page_size,
             "fl":FIELDS,"srt":"id","order":"desc"}
        if cutoff is not None:
            q.update(enddate=cutoff.isoformat(), fl=FIELDS + ",last_stage_reached_name")
        endpoint = RECENT_API if cutoff is not None else API
        payload = fetch(endpoint+"?"+urlencode(q))
        if not isinstance(payload,dict) or "total" not in payload:
            raise ValueError("Unexpected Projects API response")
        if "os" in payload and int(payload["os"]) != q["os"]:
            raise ValueError("Unexpected API offset")
        now_total = int(payload["total"])
        if now_total < 0 or (total is not None and total != now_total):
            raise ValueError("Unstable API total")
        total = now_total
        records = payload.get("projects",{})
        if not isinstance(records,dict):
            if records == [] and total == 0:
                records = {}
            else:
                raise ValueError("Unexpected projects object")
        expected = min(page_size, max(0,total-p*page_size))
        if len(records) != expected:
            raise ValueError(f"Incomplete page {p}: expected {expected}, got {len(records)}")
        for key, record in records.items():
            if not isinstance(record,dict) or key != record.get("id") or not re.fullmatch(r"P\d+",key):
                raise ValueError(f"Invalid project ID: {key}")
            if key in rows:
                raise ValueError(f"Duplicate paginated project: {key}")
            rows[key] = record
        if len(rows) == total:
            return list(rows.values()), total
        if fetch is get_json:
            time.sleep(.4)
    raise ValueError("Page cap exceeded: reduce query scope; no partial publication")


def millions_to_usd(value):
    """v2 curr_*_commitment fields report USD millions. Missing is not zero."""
    return _whole_usd(value, 1_000_000)


def _whole_usd(value, multiplier):
    if value is None or (isinstance(value,str) and value.strip() in ("","N/A","NA","--")):
        return None
    if isinstance(value,bool) or not isinstance(value,(int,float,str,Decimal)):
        raise ValueError("Invalid commitment type")
    try:
        text = str(value).strip()
        if "," in text and not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?",text):
            raise ValueError("Malformed numeric grouping")
        amount = Decimal(text.replace(",","")) * multiplier
    except InvalidOperation as exc:
        raise ValueError("Invalid commitment value") from exc
    if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value() or amount > 10**15:
        raise ValueError("Commitment must be a nonnegative whole USD amount after scaling")
    return int(amount)


def country_codes(raw):
    if isinstance(raw,str):
        raw = re.split(r"[,;^|\s]+",raw.strip())
    if not isinstance(raw,list) or any(not isinstance(x,str) for x in raw):
        return ()
    return tuple(sorted(set(x.strip().upper() for x in raw if x.strip())))


def normalize(record, query_country, start, end, *, cutoff=None):
    """Keep only uniquely attributable active/closed projects approved in window."""
    pid = record["id"]
    # The live series follows v3 status, even if another display field disagrees.
    raw_status = record.get("status") if cutoff is not None else (
        record.get("projectstatusdisplay") or record.get("status"))
    status = str(raw_status or "").strip().lower()
    if status not in ("active","closed"):
        return None,"status_excluded"
    if country_codes(record.get("countrycode")) != (query_country,):
        return None,"non_single_country_or_mismatch"
    raw_date = record.get("boardapprovaldate")
    if not isinstance(raw_date,str):
        return None,"approval_date_missing_or_invalid"
    try:
        approved = date.fromisoformat(raw_date[:10])
    except ValueError:
        return None,"approval_date_missing_or_invalid"
    if not start <= approved.year <= end:
        return None,"outside_approval_window"
    if cutoff is not None and approved > cutoff:
        return None,"after_observation_cutoff"
    title = record.get("project_name")
    if not isinstance(title,str) or not title.strip():
        raise ValueError(f"Missing project title: {pid}")
    # The catalog's v3 endpoint already returns dollars. Never infer the unit from magnitude.
    scale = 1 if cutoff is not None else 1_000_000
    amounts = [_whole_usd(record.get(x), scale) for x in AMOUNTS]
    return (pid,COUNTRY_MAP[query_country],title.strip(),approved.isoformat(),approved.year,status,
            *amounts,str(record.get("lendinginstr") or ""),
            json.dumps(record.get("sector"),ensure_ascii=False,sort_keys=True),
            f"https://projects.worldbank.org/en/projects-operations/project-detail/{pid}"),None


SCHEMA = """
CREATE TABLE projects(
 project_id TEXT PRIMARY KEY, iso3 TEXT NOT NULL, title TEXT NOT NULL,
 approval_date TEXT NOT NULL, approval_year INTEGER NOT NULL, status TEXT NOT NULL,
 current_total_usd INTEGER, current_ibrd_usd INTEGER, current_ida_usd INTEGER,
 lending_instrument TEXT, sector_raw_json TEXT, source_url TEXT NOT NULL
);
CREATE INDEX projects_country_year ON projects(iso3,approval_year);
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
"""
SUMMARY = """
SELECT iso3,approval_year,COUNT(*) project_count,
 COUNT(current_total_usd) projects_with_total,
 COUNT(*)-COUNT(current_total_usd) projects_missing_total,
 SUM(current_total_usd) reported_current_total_usd,
 SUM(current_ibrd_usd) reported_current_ibrd_usd,
 SUM(current_ida_usd) reported_current_ida_usd
FROM projects GROUP BY iso3,approval_year ORDER BY iso3,approval_year
"""


def write_csv(path, cursor):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f)
        w.writerow([d[0] for d in cursor.description])
        # Prevent spreadsheet formula execution for source text fields.
        for row in cursor:
            w.writerow([("'" + x) if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@","\t","\r")) else x for x in row])


def build(output, start=2020, end=2024, countries=PILOT_COUNTRIES, fetch=get_json, allow_empty_country=False, *, recent=False):
    if not countries or len(set(countries))!=len(countries) or any(c not in COUNTRY_MAP for c in countries):
        raise ValueError("Invalid country selection")
    cutoff = None
    stages = {}
    if recent:
        if (start, end) != RECENT_WINDOW:
            raise ValueError("Use the fixed recent approval window")
        cutoff = min(datetime.now(timezone.utc).date(), date(end, 12, 31))
        if cutoff.year < start:
            raise ValueError("Recent window has not started")
    rows, seen, quality = [],set(),{}
    for country in countries:
        raw,total=pages(country,start,end,fetch,cutoff=cutoff)
        q={"api_total":total,"included":0,"excluded":{}}
        for record in raw:
            row, reason=normalize(record,country,start,end,cutoff=cutoff)
            if row is None:
                q["excluded"][reason]=q["excluded"].get(reason,0)+1
                continue
            if row[0] in seen:
                raise ValueError(f"Duplicate included ID across queries: {row[0]}")
            if recent:
                stages[row[0]] = record.get("last_stage_reached_name")
            rows.append(row); seen.add(row[0]); q["included"]+=1
        if q["included"]+sum(q["excluded"].values())!=total:
            raise ValueError("Project count mismatch")
        quality[COUNTRY_MAP[country]]=q
        if fetch is get_json:
            print(f"Country query {COUNTRY_MAP[country]}: {json.dumps(q,sort_keys=True)}")
    if not rows:
        raise ValueError("No eligible projects; refusing to publish empty pilot")
    empty_countries=sorted(c for c,q in quality.items() if q["included"]==0)
    if empty_countries and not allow_empty_country:
        raise ValueError(f"No eligible projects in requested countries: {empty_countries}; inspect filters")
    rows.sort()
    meta={"source":"World Bank Projects & Operations","source_url":SOURCE,"api":API,
          "dataset_license":"CC BY 4.0 (catalog); code license separate",
          "retrieved_utc":datetime.now(timezone.utc).isoformat(),
          "approval_year_start":start,"approval_year_end":end,"countries":list(countries),
          "amount_unit":AMOUNT_UNIT,
          "amount_basis":AMOUNT_BASIS,
          "scope":SCOPE,
          "quality":quality,"included_projects":len(rows),
          "countries_without_eligible_records":empty_countries,
          "empty_country_policy":"explicit opt-in; absent records do not establish zero actual financing" if allow_empty_country else "strict",
          "missing_total":sum(r[6] is None for r in rows),
          "reported_current_total_usd":sum(r[6] for r in rows if r[6] is not None) if any(r[6] is not None for r in rows) else None,
          "normalized_rows_sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()}
    if recent:
        meta.update(api=RECENT_API, amount_unit=RECENT_UNIT, query_cutoff=cutoff.isoformat(),
                    approval_stages=stages)
    out=Path(output)
    out.mkdir(parents=True,exist_ok=True)
    tmp=out/"projects.sqlite.tmp"
    if tmp.exists():
        raise FileExistsError(tmp)
    try:
        with sqlite3.connect(tmp) as con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",rows)
            con.executemany("INSERT INTO metadata VALUES(?,?)",[(k,json.dumps(v)) for k,v in meta.items()])
            if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Database integrity failure")
            write_csv(out/"country_year.csv",con.execute(SUMMARY))
            write_csv(out/"projects.csv",con.execute("SELECT * FROM projects ORDER BY project_id"))
        tmp.replace(out/"projects.sqlite")
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    (out/"quality.json").write_text(json.dumps(meta,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(meta,indent=2,allow_nan=False))
    return meta


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start",type=int,default=2020)
    p.add_argument("--end",type=int,default=2024)
    p.add_argument("--countries",nargs="+",choices=tuple(COUNTRY_MAP),default=list(PILOT_COUNTRIES))
    p.add_argument("--output",default="outputs/mdb")
    p.add_argument("--allow-empty-country",action="store_true",help="Retain explicit zero eligible API results; never impute zero financing")
    a=p.parse_args()
    build(a.output,a.start,a.end,tuple(a.countries),allow_empty_country=a.allow_empty_country)
