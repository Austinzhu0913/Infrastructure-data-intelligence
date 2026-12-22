import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from mdb_projects import pages,normalize,millions_to_usd,build


def project(pid="P100001",country="IN",amount="2.5",status="Active",approval="2022-06-01T00:00:00Z"):
    return {"id":pid,"project_name":"Synthetic project","countrycode":[country],"boardapprovaldate":approval,
            "projectstatusdisplay":status,"curr_total_commitment":amount,
            "curr_ibrd_commitment":"1","curr_ida_commitment":"0","lendinginstr":"IPF"}


def fake(records):
    def fetch(url):
        q=parse_qs(urlsplit(url).query)
        os=int(q["os"][0]); size=int(q["rows"][0])
        return {"total":str(len(records)),"projects":{r["id"]:r for r in records[os:os+size]}}
    return fetch


class MDBTests(unittest.TestCase):
    def test_units_and_null(self):
        self.assertEqual(millions_to_usd("2.5"),2500000)
        self.assertEqual(millions_to_usd("1,234.56"),1234560000)
        self.assertEqual(millions_to_usd("0"),0)
        self.assertIsNone(millions_to_usd(None))
        for x in ("NaN","-1","Infinity","1,2","0.0000001",True):
            with self.subTest(x=x),self.assertRaises(ValueError):
                millions_to_usd(x)

    def test_pagination(self):
        rows,n=pages("IN",2020,2024,fake([project("P100001"),project("P100002"),project("P100003")]),page_size=2)
        self.assertEqual((len(rows),n),(3,3))

    def test_duplicate_and_incomplete(self):
        with self.assertRaises(ValueError):
            pages("IN",2020,2024,fake([project(),project()]),page_size=1)
        with self.assertRaises(ValueError):
            pages("IN",2020,2024,lambda u:{"total":2,"projects":{}},page_size=1)

    def test_unstable_total(self):
        def f(url):
            if "os=0" in url:
                return {"total":2,"projects":{"P100001":project()}}
            return {"total":3,"projects":{"P100002":project("P100002")}}
        with self.assertRaises(ValueError):
            pages("IN",2020,2024,f,page_size=1)

    def test_filter_and_normalize(self):
        row,reason=normalize(project(), "IN",2020,2024)
        self.assertIsNone(reason);self.assertEqual(row[1],"IND");self.assertEqual(row[6],2500000)
        for r,why in [(project(status="Pipeline"),"status_excluded"),
                      (project(country="PK"),"non_single_country_or_mismatch"),
                      (project(approval="2025-01-01"),"outside_approval_window"),
                      (project(approval="bad"),"approval_date_missing_or_invalid")]:
            self.assertEqual(normalize(r,"IN",2020,2024),(None,why))
        r=project();r["countrycode"]=["IN","PK"]
        self.assertIsNone(normalize(r,"IN",2020,2024)[0])

    def test_database_and_reconciliation(self):
        records=[project("P100001"),project("P100002",amount=None),project("P100003",amount="0"),
                 project("P100004",status="Dropped")]
        with tempfile.TemporaryDirectory() as d:
            meta=build(d,countries=("IN",),fetch=fake(records))
            self.assertEqual(meta["included_projects"],3);self.assertEqual(meta["missing_total"],1)
            self.assertEqual(meta["reported_current_total_usd"],2500000)
            self.assertEqual(meta["quality"]["IND"]["excluded"],{"status_excluded":1})
            with sqlite3.connect(Path(d)/"projects.sqlite") as con:
                self.assertEqual(con.execute("SELECT count(*) FROM projects").fetchone()[0],3)
            with (Path(d)/"country_year.csv").open() as f:
                row=next(csv.DictReader(f))
            self.assertEqual(row["reported_current_total_usd"],"2500000")
            self.assertEqual(row["projects_with_total"],"2")

    def test_missing_all_is_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            meta=build(d,countries=("IN",),fetch=fake([project(amount=None)]))
            self.assertIsNone(meta["reported_current_total_usd"])
            with (Path(d)/"country_year.csv").open() as f:
                self.assertEqual(next(csv.DictReader(f))["reported_current_total_usd"],"")

    def test_empty_fails_before_db(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                build(d,countries=("IN",),fetch=fake([]))
            self.assertFalse((Path(d)/"projects.sqlite").exists())


if __name__=="__main__":
    unittest.main()
