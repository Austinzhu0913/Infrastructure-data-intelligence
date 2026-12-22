"""Conservative multi-label infrastructure screening, with no financial allocation."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
from mdb_projects import write_csv
from mdb_reconcile import reconcile

# Narrow, explicitly selected sector labels. Not a physical asset test or
# the full World Bank taxonomy. Unmapped labels are retained, not guessed.
LABELS = {
    "energy": ("Energy Transmission and Distribution", "Non-Renewable Energy Generation",
               "Renewable Energy Hydro", "Renewable Energy Solar", "Renewable Energy Wind",
               "Renewable Energy Biomass", "Renewable Energy Geothermal"),
    "transport": ("Rural and Inter-Urban Roads", "Urban Transport", "Railways",
                  "Ports/Waterways", "Aviation"),
    "water_sanitation_waste": ("Water Supply", "Sanitation", "Waste Management", "Irrigation and Drainage"),
    "digital": ("ICT Infrastructure",),
}
LOOKUP = {name.casefold(): group for group, labels in LABELS.items() for name in labels}
TAXONOMY = "https://projects.worldbank.org/en/projects-operations/project-sector"


def classify(raw):
    if raw is None or raw == []:
        return "missing", (), ()
    if not isinstance(raw,list) or any(not isinstance(x,dict) or
            not isinstance(x.get("Name"),str) or not x["Name"].strip() for x in raw):
        return "unrecognized_format", (), ()
    names = tuple(sorted({x["Name"].strip() for x in raw}))
    groups = tuple(sorted({LOOKUP[name.casefold()] for name in names if name.casefold() in LOOKUP}))
    return "selected_label_match" if groups else "no_selected_label_match", names, groups


def build(root, output):
    root, out = Path(root), Path(output)
    audit = reconcile(root, [])
    source = (root/"projects.sqlite").resolve()
    with sqlite3.connect(source.as_uri()+"?mode=ro",uri=True) as c:
        projects = c.execute("SELECT project_id,iso3,approval_year,sector_raw_json FROM projects ORDER BY project_id").fetchall()
    rows, tags, groups = [], [], []
    for pid,iso,year,raw in projects:
        status,names,matched = classify(json.loads(raw))
        rows.append((pid,iso,year,status))
        tags.extend((pid,name,LOOKUP.get(name.casefold())) for name in names)
        groups.extend((pid,g) for g in matched)
    out.mkdir(parents=True,exist_ok=True)
    path=out/"sector_coverage.sqlite"
    if path.exists():
        raise FileExistsError(path)
    with sqlite3.connect(path) as c:
        c.execute("PRAGMA foreign_keys=ON")
        c.executescript("""
          CREATE TABLE projects(project_id TEXT PRIMARY KEY,iso3 TEXT,approval_year INTEGER,classification TEXT);
          CREATE TABLE source_labels(project_id TEXT REFERENCES projects(project_id),label TEXT,screen_group TEXT,PRIMARY KEY(project_id,label));
          CREATE TABLE project_groups(project_id TEXT REFERENCES projects(project_id),screen_group TEXT,PRIMARY KEY(project_id,screen_group));
        """)
        c.executemany("INSERT INTO projects VALUES(?,?,?,?)",rows)
        c.executemany("INSERT INTO source_labels VALUES(?,?,?)",tags)
        c.executemany("INSERT INTO project_groups VALUES(?,?)",groups)
        if c.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or c.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Sector database integrity failure")
        write_csv(out/"project_classification.csv",c.execute("SELECT * FROM projects ORDER BY project_id"))
        write_csv(out/"source_labels.csv",c.execute("SELECT * FROM source_labels ORDER BY project_id,label"))
        write_csv(out/"project_groups.csv",c.execute("SELECT * FROM project_groups ORDER BY project_id,screen_group"))
        write_csv(out/"country_classification.csv",c.execute("SELECT iso3,classification,COUNT(*) project_count FROM projects GROUP BY iso3,classification ORDER BY iso3,classification"))
        write_csv(out/"country_group_counts.csv",c.execute("SELECT p.iso3,g.screen_group,COUNT(*) project_count FROM project_groups g JOIN projects p USING(project_id) GROUP BY p.iso3,g.screen_group ORDER BY p.iso3,g.screen_group"))
    result={
        "source_snapshot_sha256":audit["normalized_rows_sha256"],
        "project_count":len(rows),
        "countries":sorted({r[1] for r in rows}),
        "classification_counts":dict(sorted(Counter(r[3] for r in rows).items())),
        "group_counts":dict(sorted(Counter(g for _,g in groups).items())),
        "multi_group_projects":sum(n>1 for n in Counter(p for p,_ in groups).values()),
        "distinct_source_labels":len({t[1] for t in tags}),
        "unmapped_labels":dict(sorted(Counter(t[1] for t in tags if t[2] is None).items())),
        "taxonomy_reference":TAXONOMY,
        "method":"Selected exact sector-label matches; no project-title inference or amount allocation. Groups overlap.",
        "limitations":"No selected label match does not imply non-infrastructure. Missing and unrecognized are separate. No financing amounts or percentage shares."
    }
    (out/"sector_coverage.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="unmapped_labels"},indent=2))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True)
    p.add_argument("--output",default="outputs/mdb_sector")
    a=p.parse_args()
    build(a.source,a.output)
