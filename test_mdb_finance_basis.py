import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from mdb_projects import build
from mdb_finance_basis import normalize, precision, summarize, run
from test_mdb_projects import project, fake


class FinancingBasisTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.src=self.root/"source"
        self.out=self.root/"ledger"
        build(self.src,countries=("IN",),fetch=fake([project(),project("P100002",amount=None)]))
        self.ref={"project_id":"P100001","basis":"original_approval","amount_usd":2500000,
                  "as_of":"2022-06-01","source":"https://www.worldbank.org/example","note":"Synthetic test only"}
        self.later={**self.ref,"basis":"later_net_ida_commitment","as_of":"2025-09","amount_usd":100}

    def test_ledger_preserves_all_bases(self):
        r=run(self.src,[self.ref,self.later],self.out)
        self.assertEqual((r["observations"],r["api_observations"],r["documentary_observations"]),(8,6,2))
        self.assertEqual(r["documented_projects"],1)
        self.assertEqual(r["verified_financial_effective_dates"],0)
        with sqlite3.connect(self.out/"finance_basis.sqlite") as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM observations WHERE financial_effective_date IS NOT NULL").fetchone()[0],0)
            self.assertEqual(c.execute("SELECT amount_usd FROM observations WHERE basis='later_net_ida_commitment'").fetchone()[0],100)
            self.assertEqual(c.execute("SELECT amount_usd FROM observations WHERE basis='api_reported_ida' AND project_id='P100001'").fetchone()[0],0)
            self.assertEqual(c.execute("SELECT date_precision FROM observations WHERE basis='later_net_ida_commitment'").fetchone()[0],"month")

    def test_guarded_sums_and_missing(self):
        run(self.src,[self.ref],self.out)
        with sqlite3.connect(self.out/"finance_basis.sqlite") as c:
            t=summarize(c,"api_reported_total")
            self.assertEqual((t["project_count"],t["reported_count"],t["missing_count"],t["api_field_sum_usd"]),(2,1,1,2500000))
            self.assertIsNone(summarize(c,"api_reported_total","XXX")["api_field_sum_usd"])
            for basis in ("original_approval","all",["api_reported_total","api_reported_ida"]):
                with self.assertRaises(ValueError):
                    summarize(c,basis)
            c.execute("UPDATE observations SET retrieved_utc='2025-01-01T00:00:00+00:00' WHERE project_id='P100001' AND source_kind='api'")
            with self.assertRaisesRegex(ValueError,"Mixed retrieval"):
                summarize(c,"api_reported_total")

    def test_date_precision(self):
        self.assertEqual(precision("2025-09"),"month")
        self.assertEqual(precision("2024-02-29"),"day")
        for value in ("2025","2025-13","2025-02-29","2025-1-1"):
            with self.assertRaises(ValueError):
                precision(value)

    def test_invalid_and_duplicate_references(self):
        for refs in ([self.ref,self.ref],[{**self.ref,"source":"https://evil.example"}],
                     [{**self.ref,"as_of":"2025-13"}]):
            with self.assertRaises(ValueError):
                run(self.src,refs,self.out)
            self.assertFalse((self.out/"finance_basis.sqlite").exists())

    def test_no_overwrite(self):
        run(self.src,[self.ref],self.out)
        with self.assertRaisesRegex(ValueError,"new output directory"):
            run(self.src,[self.ref],self.out)


if __name__=="__main__":
    unittest.main()
