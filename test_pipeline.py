import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from pipeline import INDICATORS, build, fetch_indicator, normalize, report

CODE = "EG.ELC.ACCS.ZS"

def row(code, country, year, value):
    return {"indicator": {"id": code}, "countryiso3code": country,
            "date": str(year), "value": value}

class PipelineTests(unittest.TestCase):
    def test_pagination(self):
        calls = []
        def reader(url):
            calls.append(url)
            n = len(calls)
            return [{"page": n, "pages": 2, "total": 2, "lastupdated": "2026-01-01"},
                    [row(CODE, "IND", 2020 + n, 90)]]
        rows, updated = fetch_indicator(CODE, 2021, 2022, ("IND",), reader)
        self.assertEqual(len(rows), 2)
        self.assertIn("page=2", calls[-1])
        self.assertEqual(updated, "2026-01-01")

    def test_status_and_missingness(self):
        rows = [row(CODE, "IND", 2020, 0), row(CODE, "IND", 2021, None),
                row(CODE, "IND", 2022, 101)]
        panel = normalize(rows, CODE, 2020, 2023, ("IND",), None, "now")
        self.assertEqual([r[4] for r in panel],
                         ["observed", "missing", "invalid", "not_returned"])
        self.assertEqual(panel[0][3], 0)
        self.assertIsNone(panel[2][3])

    def test_duplicate_rejected(self):
        r = row(CODE, "IND", 2020, 95)
        with self.assertRaises(ValueError):
            normalize([r, r], CODE, 2020, 2020, ("IND",), None, "now")

    def test_database_refresh_and_report(self):
        def fixture(code, start, end, countries):
            v = 1000 if code == "SP.POP.TOTL" else 80
            return [row(code, "IND", 2022, v)], "2026-01-01"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "test.db"
            for _ in range(2):
                self.assertEqual(build(db, 2022, 2022, ("IND",), fixture), len(INDICATORS))
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0],
                                 len(INDICATORS))
            report(db, root, 2022)
            with (root / "access_gaps.csv").open() as f:
                data = list(csv.DictReader(f))
            self.assertEqual(len(data), 4)
            self.assertTrue(all(float(r["estimated_people_without_access"]) == 200 for r in data))

    def test_failed_fetch_preserves_database(self):
        def fixture(code, start, end, countries):
            return [row(code, "IND", 2022, 80)], None
        def failed(*args):
            raise OSError("simulated upstream outage")
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            build(db, 2022, 2022, ("IND",), fixture)
            with self.assertRaises(OSError):
                build(db, 2022, 2022, ("IND",), failed)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0],
                                 len(INDICATORS))

if __name__ == "__main__":
    unittest.main()
