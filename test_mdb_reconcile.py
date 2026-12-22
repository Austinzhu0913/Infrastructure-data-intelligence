import csv
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from mdb_projects import build
from mdb_reconcile import reconcile,run
from test_mdb_projects import project,fake


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        build(self.root,countries=("IN",),fetch=fake([project(),project("P100002",amount=None)]))
        self.ref={"project_id":"P100001","basis":"original_approval","amount_usd":2500000,
                  "as_of":"2022","source":"synthetic","note":"Fixture only"}

    def test_reconcile(self):
        a=reconcile(self.root,[self.ref])
        self.assertEqual(a["internal_reconciliation"],"pass")
        self.assertEqual(a["component_checks"]["nonzero_differences"],1)
        self.assertEqual(a["component_checks"]["incomplete_triplets"],1)
        self.assertEqual(a["component_checks"]["signed_difference_usd"],1500000)
        self.assertEqual(a["external_reference_checks"][0]["assessment"],"same_number_different_basis")
        self.assertIn("not_established",a["external_validity"])

    def test_later_net_discrepancy(self):
        ref={**self.ref,"basis":"later_net_ida_commitment","amount_usd":100}
        a=reconcile(self.root,[ref])["external_reference_checks"][0]
        self.assertEqual(a["api_field"],"current_ida_usd")
        self.assertEqual(a["difference_usd"],-100)
        self.assertEqual(a["assessment"],"different_number_different_basis_review_required")

    def test_tampered_csv(self):
        p=self.root/"country_year.csv"
        p.write_text(p.read_text().replace("2500000","999"))
        with self.assertRaisesRegex(ValueError,"Country-year CSV mismatch"):
            reconcile(self.root,[])

    def test_tampered_metadata(self):
        p=self.root/"quality.json"
        m=json.loads(p.read_text());m["included_projects"]=99;p.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,"metadata differs"):
            reconcile(self.root,[])

    def test_zip(self):
        path=self.root/"snapshot.zip"
        with ZipFile(path,"w") as z:
            for n in ("projects.sqlite","projects.csv","country_year.csv","quality.json"):
                z.write(self.root/n,n)
        self.assertEqual(run(path,[self.ref])["project_count"],2)


if __name__=="__main__":
    unittest.main()
