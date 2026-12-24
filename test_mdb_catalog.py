"""Offline catalog tests use only synthetic inputs and the upstream builders."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError

import adb_panel
import mdb_projects
from mdb_catalog import build, search
from test_adb_panel import fixture
from test_mdb_projects import fake, project

SYNTHETIC = Path(__file__).with_name("examples") / "aiib_synthetic.json"


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.catalog = self.root / "catalog"
        self.wb = self.root / "wb"
        self.adb = self.root / "adb"

        def country_file(code):
            if code == "TH":
                raise HTTPError("https://example.invalid", 404, "missing", {}, None)
            raw = fixture(code).replace(
                b"<reporting-org", b"<title><narrative>Test Water</narrative></title><reporting-org")
            extra = (b'<iati-activity><iati-identifier>XM-DAC-46004-FICTION-EMPTY</iati-identifier>'
                     b'<reporting-org ref="XM-DAC-46004"/><recipient-country code="BD"/></iati-activity>')
            return raw.replace(b"</iati-activities>", extra + b"</iati-activities>")

        with redirect_stdout(StringIO()):
            adb_panel.build(self.adb, ("BD", "TH"), country_file)
            self.wb_meta = mdb_projects.build(
                self.wb, countries=("IN", "TH"), allow_empty_country=True,
                fetch=fake([project(), project("P100002", amount=None)]))

    def test_coverage_and_review(self):
        report = build(self.catalog, wb=self.wb, adb=self.adb)
        self.assertEqual(json.loads((self.catalog / "coverage.json").read_text()), report)
        self.assertEqual(report["WB"]["country_queries"]["THA"]["included"], 0)
        self.assertEqual(report["ADB"]["country_files"]["THA"], "source_not_found")
        self.assertEqual(report["ADB"]["review_flags"], {"no_selected_transactions": 1})
        self.assertEqual(report["WB"]["review_flags"], {"component_difference": 1, "incomplete_triplet": 1})
        rows = search(self.catalog, institution="ADB", flagged=True)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["title"])
        self.assertEqual(rows[0]["matching_observations"], 0)
        self.assertEqual(search(self.catalog, flagged=True, institution="ADB", year=2020), [])

    def test_record_grain_and_filters(self):
        build(self.catalog, wb=self.wb, adb=self.adb)
        rows = search(self.catalog, iso3="BGD", text="wAtEr", year=2020)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["record_type"], "iati_activity")
        self.assertEqual(rows[0]["date_basis"], "transaction")
        self.assertEqual(rows[0]["matching_observations"], 3)
        self.assertEqual(rows[0]["source_url"], adb_panel.SOURCE.format("bd"))
        self.assertEqual(search(self.catalog, year=2025, basis="outgoing_commitment"), [])
        self.assertEqual(search(self.catalog, year=2025, basis="disbursement")[0]["matching_observations"], 1)
        self.assertEqual(search(self.catalog, year=2022, iso3="BGD"), [])
        self.assertEqual(len(search(self.catalog, year=2022)), 2)
        self.assertEqual(search(self.catalog, text="%"), [])
        self.assertEqual(search(self.catalog, source_id="' OR 1=1 --"), [])

    def test_counts_keep_record_types_separate(self):
        build(self.catalog, wb=self.wb, adb=self.adb)
        adb, wb = search(self.catalog, counts=True)
        self.assertEqual((adb["record_type"], adb["records"], adb["observations"]), ("iati_activity", 2, 4))
        self.assertEqual((wb["record_type"], wb["records"], wb["observations"]), ("project", 2, 6))
        row, = search(self.catalog, counts=True, year=2020, basis="outgoing_commitment")
        self.assertEqual((row["records"], row["observations"]), (1, 2))
        self.assertNotIn("amount", row)
        with self.assertRaises(ValueError):
            search(self.catalog, counts=True, details=True)

    def test_signed_native_values_and_ordinals(self):
        build(self.catalog, adb=self.adb)
        rows = search(self.catalog, details=True)
        self.assertEqual([(r["ordinal"], r["amount"], r["currency"]) for r in rows],
                         [(1, "100.25", "USD"), (2, "-10.25", "USD"), (3, "50", "EUR"), (5, "1", "USD")])
        self.assertEqual(rows[0]["event_date"], "2020-01-01")
        self.assertEqual(search(self.catalog, details=True, limit=2, offset=1), rows[1:3])
        for invalid in ({"limit": 0}, {"offset": -1}, {"year": 10000}):
            with self.assertRaises(ValueError):
                search(self.catalog, **invalid)

    def test_world_bank_fields_and_missingness(self):
        build(self.catalog, wb=self.wb)
        record, = search(self.catalog, source_id="P100001")
        self.assertEqual(record["matching_observations"], 3)
        self.assertEqual(record["date_basis"], "approval")
        self.assertEqual(record["status"], "active")
        self.assertEqual(record["source_sha256"], self.wb_meta["normalized_rows_sha256"])
        rows = search(self.catalog, source_id="P100002", details=True)
        self.assertEqual({r["basis"]: r["amount"] for r in rows},
                         {"api_reported_total": None, "api_reported_ida": "0", "api_reported_ibrd": "1000000"})

    def test_synthetic_isolation_and_missing_country(self):
        with self.assertRaisesRegex(ValueError, "separate catalog"):
            build(self.catalog, wb=self.wb, aiib=SYNTHETIC)
        self.assertFalse(self.catalog.exists())
        build(self.catalog, aiib=SYNTHETIC)
        row, = search(self.catalog, source_id="SYN-003", details=True)
        self.assertEqual(row["dataset_kind"], "synthetic")
        self.assertIsNone(row["iso3"])
        self.assertIsNone(row["amount"])
        self.assertIsNone(row["currency"])
        self.assertEqual(search(self.catalog, iso3="AAA", details=True)[0]["amount"], "12500000")

    def test_authorized_schema_with_fictional_input(self):
        envelope = json.loads(SYNTHETIC.read_text())
        row = envelope["projects"][1]
        row.update(project_id="000001", source_url="https://www.aiib.org/en/projects/details/2024/approved/fictional-test-only.html")
        envelope.update(dataset_kind="authorized_local", projects=[row],
                        rights_reference="Fictional test reference", rights_basis="Unit test only. No real rights assertion.")
        path = self.root / "test.json"
        path.write_text(json.dumps(envelope))
        report = build(self.catalog, aiib=path, wb=self.wb, adb=self.adb)
        self.assertNotIn(envelope["rights_reference"], json.dumps(report))
        self.assertNotIn(envelope["rights_basis"].encode(), (self.catalog / "catalog.sqlite").read_bytes())
        result, = search(self.catalog, institution="AIIB", year=2025, details=True)
        self.assertEqual(result["source_id"], "000001")
        self.assertEqual(result["review_flag"], "url_year_mismatch")
        self.assertEqual(result["currency"], "EUR")
        self.assertEqual(result["dataset_kind"], "authorized_local")

    def test_fail_closed_and_no_overwrite(self):
        with self.assertRaises(ValueError):
            build(self.catalog)
        raw = self.adb / "raw/BD.xml"
        raw.write_bytes(raw.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            build(self.catalog, wb=self.wb, adb=self.adb)
        self.assertFalse(self.catalog.exists())
        (self.wb / "projects.csv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "CSV differs"):
            build(self.catalog, wb=self.wb)
        self.assertFalse(self.catalog.exists())
        build(self.catalog, aiib=SYNTHETIC)
        with self.assertRaisesRegex(ValueError, "fresh output"):
            build(self.catalog, wb=self.wb)
        self.assertEqual(len(search(self.catalog)), 3)

    def test_mismatched_adb_provenance(self):
        path = self.adb / "manifest.json"
        meta = json.loads(path.read_text())
        meta["countries"]["BD"]["iso3"] = "THA"
        path.write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError, "provenance"):
            build(self.catalog, adb=self.adb)
        self.assertFalse(self.catalog.exists())


if __name__ == "__main__":
    unittest.main()
