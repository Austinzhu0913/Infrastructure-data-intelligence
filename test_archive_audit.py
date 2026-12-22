import csv
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from archive_audit import compute, reconcile, CODES, ACCESS


def fixture(mutator=None):
    rows=[]
    for c in ("AAA","BBB"):
        for y in (2010,2011):
            for code in CODES:
                val=100 if code=="SP.POP.TOTL" else 10 if code=="NY.GDP.PCAP.KD" else (50 if y==2010 else 75)
                rows.append({"country":c,"year":y,"indicator":code,"value":val,"status":"observed"})
    if mutator:
        mutator(rows)
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=["country","year","indicator","value","status"])
    w.writeheader()
    w.writerows(rows)
    return s.getvalue().encode()


def audit(raw):
    return compute(raw, countries=("AAA","BBB"),first=2010,last=2011,start=2010,end=2011)


class ArchiveAuditTests(unittest.TestCase):
    def test_complete_fixture(self):
        r=audit(fixture())
        self.assertEqual(r["expected_keys"],24)
        self.assertEqual(r["observed_keys"],24)
        self.assertEqual(r["trends"][0]["change_pp"],25)
        self.assertEqual(r["gaps"][0]["estimated_people_without_access_observed_countries"],50)

    def test_half_up_and_canonical_country_order(self):
        def modify(rows):
            for x in rows:
                if x["year"]==2011 and x["indicator"]==ACCESS[0]:
                    x["value"]="70.225"
        result=compute(fixture(modify), countries=("BBB","AAA"),first=2010,last=2011,start=2010,end=2011)
        self.assertEqual(result["trends"][0]["countries"],["AAA","BBB"])
        self.assertEqual(result["trends"][0]["change_pp"],20.23)

    def test_missing_not_zero(self):
        def modify(rows):
            for x in rows:
                if x["country"]=="AAA" and x["year"]==2011 and x["indicator"]==ACCESS[0]:
                    x.update(value="",status="missing")
        r=audit(fixture(modify))
        self.assertEqual(r["trends"][0]["countries"],["BBB"])
        self.assertEqual(r["gaps"][0]["estimated_people_without_access_observed_countries"],25)
        self.assertEqual(r["coverage"][ACCESS[0]]["missing_rows"],1)

    def test_missing_population(self):
        def modify(rows):
            for x in rows:
                if x["country"]=="AAA" and x["year"]==2011 and x["indicator"]=="SP.POP.TOTL":
                    x.update(value="",status="missing")
        r=audit(fixture(modify))
        self.assertEqual(r["gaps"][0]["countries_observed"],2)
        self.assertEqual(r["gaps"][0]["countries_with_population_estimate"],1)

    def test_duplicate_and_missing_key(self):
        for mutate in (lambda r:r.append(dict(r[0])),lambda r:r.pop()):
            with self.assertRaises(ValueError):
                audit(fixture(mutate))

    def test_bad_values_and_status(self):
        for change in ({"value":101},{"value":math.nan},{"value":-1},{"status":"unknown"},{"status":"missing"}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                audit(fixture(lambda r:r[0].update(change)))

    def test_reconcile_and_detect_tampering(self):
        result=audit(fixture())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with (p/"coverage.csv").open("w") as f:
                w=csv.DictWriter(f,fieldnames=["indicator",*next(iter(result["coverage"].values()))])
                w.writeheader()
                w.writerows({"indicator":k,**v} for k,v in result["coverage"].items())
            trends={"start_year":2010,"end_year":2011,"results":result["trends"]}
            (p/"matched_trends.json").write_text(json.dumps(trends))
            (p/"gis_summary.json").write_text(json.dumps({"comparison_year":"2011","indicators":result["gaps"]}))
            self.assertEqual(reconcile(result,p)["matched_trends"],"pass")
            trends["results"][0]["change_pp"]=99
            (p/"matched_trends.json").write_text(json.dumps(trends))
            with self.assertRaises(ValueError):
                reconcile(audit(fixture()),p)


if __name__=="__main__":
    unittest.main()
