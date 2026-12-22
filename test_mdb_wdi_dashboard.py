import json
import unittest
from xml.etree import ElementTree
from archive_audit import ACCESS
from mdb_wdi_dashboard import country_rows,markdown,svg


class DashboardTests(unittest.TestCase):
    def fixture(self):
        panel=[{"country":c,"year":"2019","indicator":i,"status":"observed","value":"50" if i in ACCESS else "1000000"}
               for c in ("IND","THA") for i in (*ACCESS,"SP.POP.TOTL")]
        projects=[{"project_id":"P1","iso3":"IND","approval_year":2020,"sector_raw_json":json.dumps([{"Name":"Water Supply"},{"Name":"ICT Infrastructure"}]),"current_total_usd":1000000},
                  {"project_id":"P2","iso3":"IND","approval_year":2024,"sector_raw_json":"null","current_total_usd":None}]
        return panel,projects,{"IND":{"included":2},"THA":{"included":0}}

    def test_join_and_overlap(self):
        p,r,q=self.fixture()
        rows=country_rows(p,r,q,("IND","THA"))
        self.assertEqual(rows[0]["matched_projects"],1)
        self.assertEqual(rows[0]["water_sanitation_waste_count"],1)
        self.assertEqual(rows[0]["digital_count"],1)
        self.assertEqual(rows[0]["matched_projects_per_million_2019"],1)
        self.assertEqual(rows[0]["api_reported_total_usd"],1000000)
        self.assertEqual(rows[1]["query_status"],"no_eligible_api_records")
        self.assertIsNone(rows[1]["api_reported_total_usd"])
        self.assertIsNone(rows[1]["matched_projects_per_million_2019"])

    def test_missing_baseline_not_zero(self):
        p,r,q=self.fixture()
        p[0].update(status="missing",value="")
        self.assertIsNone(country_rows(p,r,q,("IND","THA"))[0]["electricity"])

    def test_duplicates_and_wrong_cohort(self):
        p,r,q=self.fixture()
        with self.assertRaises(ValueError):
            country_rows(p+p[:1],r,q,("IND","THA"))
        with self.assertRaises(ValueError):
            country_rows(p,r+r[:1],q,("IND","THA"))
        r[0]["approval_year"]=2019
        with self.assertRaises(ValueError):
            country_rows(p,r,q,("IND","THA"))

    def test_render(self):
        p,r,q=self.fixture()
        rows=country_rows(p,r,q,("IND","THA"))
        ElementTree.fromstring(svg(rows))
        report=markdown(rows)
        self.assertIn("not net exposure",report)
        self.assertIn("India",report)
        self.assertIn("Thailand",report)
        self.assertIn("—",report)


if __name__=="__main__":
    unittest.main()
