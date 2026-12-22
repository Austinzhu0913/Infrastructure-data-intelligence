import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs,urlsplit
from mdb_projects import COUNTRY_MAP, PILOT_COUNTRIES, build
from mdb_sector_coverage import classify, build as sectors
from test_mdb_projects import project, fake


class SectorCoverageTests(unittest.TestCase):
    def test_country_codes(self):
        self.assertEqual(set(COUNTRY_MAP.values()),{"BGD","KHM","IND","IDN","LAO","MNG","NPL","PAK","PHL","LKA","THA","VNM"})
        self.assertEqual(PILOT_COUNTRIES,("BD","IN","PK"))

    def test_missing_and_malformed(self):
        for x in (None,[]):
            self.assertEqual(classify(x)[0],"missing")
        for x in ("Water Supply",{},[{"name":"Water Supply"}],[{"Name":""}]):
            self.assertEqual(classify(x)[0],"unrecognized_format")

    def test_exact_conservative_multilabel(self):
        status,labels,groups=classify([{"Name":"Water Supply"},{"Name":"ICT Infrastructure"},{"Name":"Water Supply"},{"Name":"ICT Services"}])
        self.assertEqual(status,"selected_label_match")
        self.assertEqual(groups,("digital","water_sanitation_waste"))
        self.assertEqual(len(labels),3)
        self.assertEqual(classify([{"Name":"Public Administration - Energy and Extractives"}])[0],"no_selected_label_match")
        self.assertEqual(classify([{"Name":"Other Transportation"}])[0],"no_selected_label_match")

    def test_country_routing(self):
        def fetch(url):
            q=parse_qs(urlsplit(url).query)
            c=q["countrycode_exact"][0]
            pid=f"P{list(COUNTRY_MAP).index(c)+100001}"
            return fake([project(pid,country=c)])(url)
        with tempfile.TemporaryDirectory() as d:
            r=build(d,countries=tuple(COUNTRY_MAP),fetch=fetch)
            self.assertEqual(r["included_projects"],12)
            self.assertEqual(set(r["quality"]),set(COUNTRY_MAP.values()))

    def test_empty_country_explicit_opt_in(self):
        def fetch(url):
            q=parse_qs(urlsplit(url).query)
            country=q["countrycode_exact"][0]
            return fake([project(country="IN")] if country=="IN" else [])(url)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"src"
            with self.assertRaisesRegex(ValueError,"No eligible projects"):
                build(src,countries=("IN","TH"),fetch=fetch)
            self.assertFalse((src/"projects.sqlite").exists())
            meta=build(src,countries=("IN","TH"),fetch=fetch,allow_empty_country=True)
            self.assertEqual(meta["countries_without_eligible_records"],["THA"])
            self.assertEqual(meta["quality"]["THA"]["api_total"],0)
            result=sectors(src,Path(d)/"sector")
            self.assertEqual(result["countries"],["IND"])
            self.assertEqual(result["project_count"],1)

    def test_integration_no_amount_allocation(self):
        with tempfile.TemporaryDirectory() as d:
            src,out=Path(d)/"src",Path(d)/"sector"
            records=[dict(project("P100001"),sector=[{"Name":"Water Supply"},{"Name":"ICT Infrastructure"}]),project("P100002")]
            build(src,countries=("IN",),fetch=fake(records))
            r=sectors(src,out)
            self.assertEqual(r["classification_counts"],{"missing":1,"selected_label_match":1})
            self.assertEqual(r["group_counts"],{"digital":1,"water_sanitation_waste":1})
            self.assertEqual(r["multi_group_projects"],1)
            self.assertNotIn("amount",(out/"project_groups.csv").read_text().splitlines()[0])
            with self.assertRaises(FileExistsError):
                sectors(src,out)


if __name__=="__main__":
    unittest.main()
