import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from aiib_projects import prepare,build,normalize_amount


class AIIBImportTests(unittest.TestCase):
    def setUp(self):
        self.payload=json.loads(Path(__file__).with_name("examples").joinpath("aiib_synthetic.json").read_text())

    def test_units_and_missing(self):
        self.assertEqual(normalize_amount("12.5","USD","million"),"12500000")
        self.assertEqual(normalize_amount("0.123456","EUR","billion"),"123456000")
        self.assertEqual(normalize_amount("0","USD","unit"),"0")
        self.assertIsNone(normalize_amount(None,None,None))
        for args in [(None,"USD",None),("NaN","USD","unit"),("-1","USD","unit"),
                     ("1,000","USD","unit"),("1","usd","unit"),("1","USD","thousand")]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                normalize_amount(*args)

    def test_synthetic_snapshot(self):
        rows,r=prepare(self.payload)
        self.assertEqual(r["project_count"],3)
        self.assertEqual(r["reported_currency_counts"],{"EUR":1,"USD":1})
        self.assertEqual(r["missing_amounts"],1)
        self.assertEqual(r["unallocated_member_records"],1)
        self.assertNotIn("total_usd",r)
        self.assertEqual(rows[1][6],2025)

    def test_duplicate_and_proposed(self):
        for mutator in (lambda p:p["projects"].append(copy.deepcopy(p["projects"][0])),
                        lambda p:p["projects"][0].update(status="Proposed")):
            p=copy.deepcopy(self.payload);mutator(p)
            with self.assertRaises(ValueError):
                prepare(p)

    def test_source_guard(self):
        p=copy.deepcopy(self.payload)
        p["projects"][0]["source_url"]="https://www.aiib.org/en/projects/details/2024/approved/example.html"
        with self.assertRaises(ValueError):
            prepare(p)
        p["dataset_kind"]="unspecified"
        with self.assertRaises(ValueError):
            prepare(p)

    def test_url_year_is_not_approval_year(self):
        # Synthetic metadata exercises the authorized schema, not actual AIIB content.
        p=copy.deepcopy(self.payload)
        p.update(dataset_kind="authorized_local",rights_basis="Fictional unit test permission, no actual rights claim",rights_reference="Fictional reference only")
        row=p["projects"][1]
        row.update(project_id="999999",source_url="https://www.aiib.org/en/projects/details/2024/approved/fictional-test-only.html")
        p["projects"]=[row]
        rows,r=prepare(p)
        self.assertEqual(rows[0][6],2025)
        self.assertEqual(rows[0][13],2024)
        self.assertEqual(r["url_year_mismatches"],1)
        self.assertEqual(r["rights_verification"],"user-declared; not independently verified")
        p["rights_reference"]=""
        with self.assertRaises(ValueError):
            prepare(p)

    def test_invalid_dates(self):
        for value in ("2024-02-30","2027-01-01","2024"):
            p=copy.deepcopy(self.payload);p["projects"][0]["approval_date"]=value
            with self.assertRaises(ValueError):
                prepare(p)

    def test_sqlite_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"out"
            r=build(self.payload,out)
            with sqlite3.connect(out/"aiib_projects.sqlite") as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM projects").fetchone()[0],3)
                self.assertEqual(c.execute("SELECT amount_currency_units FROM projects WHERE project_id='SYN-001'").fetchone()[0],"12500000")
                self.assertIsNone(c.execute("SELECT amount_currency_units FROM projects WHERE project_id='SYN-003'").fetchone()[0])
            self.assertEqual(json.loads((out/"quality.json").read_text()),r)
            with self.assertRaises(FileExistsError):
                build(self.payload,out)


if __name__=="__main__":
    unittest.main()
