"""Fictional World Bank fixtures only. No network activity or real change claims."""
from contextlib import redirect_stdout
import csv
from datetime import datetime
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import mdb_projects as wb
from test_mdb_projects import fake, project
from wb_snapshots import PILOT_BASIS, compare, seal, verify, write_report

EARLY = "2024-01-01T09:00:00+00:00"
LATE = "2024-02-01T09:00:00+00:00"


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "versions"
        self.source = self.root / "extract"
        self.output = self.root / "report"

    def extract(self, records, when=EARLY, countries=("IN",), start=2020):
        def fetch(url):
            country = parse_qs(urlsplit(url).query)["countrycode_exact"][0]
            return fake([p for p in records if p["countrycode"] == [country]])(url)

        with patch.object(wb, "datetime") as clock, redirect_stdout(StringIO()):
            clock.now.return_value = datetime.fromisoformat(when)
            wb.build(self.source, start=start, countries=countries, fetch=fetch, allow_empty_country=True)

    def capture(self, *args, **kwargs):
        self.extract(*args, **kwargs)
        return seal(self.source, self.store, synthetic=True)

    def test_immutable_replay_and_independent_copy(self):
        first = self.capture([project()])
        stamp = first.stat().st_mtime_ns
        self.assertEqual(first, seal(self.source, self.store, synthetic=True))
        self.assertEqual(first.stat().st_mtime_ns, stamp)
        self.assertEqual(first.stat().st_mode & 0o222, 0)
        second = self.capture([project()], LATE)
        self.assertNotEqual(first, second)
        self.assertEqual(verify(first).meta["retrieved_utc"], EARLY)
        self.assertEqual(verify(first).meta["normalized_rows_sha256"],
                         verify(second).meta["normalized_rows_sha256"])
        self.assertEqual(compare(verify(first), verify(second))["changes"], [])
        report = write_report(first, first, self.output)
        self.assertEqual(report["changes"], [])
        self.assertEqual(len((self.output / "changes.csv").read_text().splitlines()), 1)
        with self.assertRaisesRegex(ValueError, "new report"):
            write_report(first, second, self.output)

    def test_changed_fields_have_amount_and_source_evidence(self):
        old = self.capture([project()])
        record = project(amount="0", status="Closed")
        record.update(curr_ibrd_commitment=None, curr_ida_commitment="0.000001")
        new = self.capture([record], LATE)
        result = write_report(old, new, self.output)
        self.assertEqual(json.loads((self.output / "changes.json").read_text()), result)
        rows = {e["field"]: e for e in result["changes"]}
        self.assertEqual(len(rows), 4)
        status = rows["status"]
        self.assertEqual((status["change_type"], status["old_value"], status["new_value"]),
                         ("status_changed", "active", "closed"))
        amount = rows["current_total_usd"]
        self.assertEqual((amount["change_type"], amount["old_value"], amount["new_value"]),
                         ("amount_changed", 2500000, 0))
        self.assertEqual((amount["currency"], amount["basis"], amount["source_field"]),
                         ("USD", "api_reported_total", "curr_total_commitment"))
        self.assertEqual(rows["current_ida_usd"]["new_value"], 1)
        self.assertEqual(rows["current_ibrd_usd"]["change_type"], "field_missing")
        self.assertIsNone(rows["current_ibrd_usd"]["new_value"])
        with (self.output / "changes.csv").open(newline="") as f:
            exported = {e["field"]: e for e in csv.DictReader(f)}
        self.assertEqual(exported["current_ibrd_usd"]["new_value"], "")
        self.assertEqual(exported["current_total_usd"]["new_value"], "0")
        for e in [*result["changes"], *exported.values()]:
            self.assertEqual(e["dataset_kind"], "synthetic")
            self.assertEqual(e["project_id"], "P100001")
            self.assertEqual((e["old_observed_utc"], e["new_observed_utc"]), (EARLY, LATE))
            self.assertEqual((e["old_version"], e["new_version"]), (old.stem, new.stem))
            self.assertTrue(e["old_source_url"].endswith("/P100001"))
            self.assertEqual(e["old_source_url"], e["new_source_url"])

    def test_restoration_and_text_missingness(self):
        old = self.capture([dict(project(amount=None), sector=[{"Name": "Water Supply"}])])
        new = self.capture([dict(project(amount="0"), lendinginstr="", project_name="=test")], LATE)
        result = write_report(old, new, self.output)
        rows = {e["field"]: e for e in result["changes"]}
        self.assertEqual(rows["current_total_usd"]["change_type"], "field_restored")
        self.assertEqual(rows["lending_instrument"]["change_type"], "field_missing")
        self.assertEqual(rows["sector_raw_json"]["change_type"], "field_missing")
        self.assertEqual(rows["title"]["new_value"], "=test")
        self.assertIn("'=test", (self.output / "changes.csv").read_text())

    def test_membership_and_approval_precision(self):
        old = self.capture([project(), project("P100002")])
        new = self.capture([project(), project("P100003"), project("P100004", approval="2024-01-20"),
                            project("P100005", approval="2024-01-01")], LATE)
        changes = write_report(old, new, self.output)["changes"]
        self.assertEqual({e["project_id"]: e["change_type"] for e in changes},
                         {"P100002": "record_disappeared", "P100003": "first_observed",
                          "P100004": "new_approval", "P100005": "first_observed"})
        self.assertEqual(changes[0]["old_value"]["status"], "active")
        self.assertIsNone(changes[0]["new_value"])
        self.assertEqual(changes[0]["new_source_url"], wb.API)
        with (self.output / "changes.csv").open(newline="") as f:
            self.assertEqual(json.loads(next(csv.DictReader(f))["old_value"]), changes[0]["old_value"])

    def test_no_mass_disappearances_for_missing_country(self):
        old = self.capture([project(), project("P100002", "BD"), project("P100003", "BD")],
                           countries=("IN", "BD"))
        for countries, extra, state in [(("IN",), [], "not_requested"),
                                        (("IN", "BD"), [], "empty_api_result"),
                                        (("IN", "BD"), [project("P100002", "BD", status="Proposed")],
                                         "no_eligible_records")]:
            with self.subTest(state=state):
                new = self.capture([project(amount="0"), *extra], LATE, countries)
                report = compare(verify(old), verify(new))
                self.assertEqual(report["comparable_countries"], ["IND"])
                coverage, amount = report["changes"]
                self.assertEqual((coverage["iso3"], coverage["change_type"], coverage["new_value"]),
                                 ("BGD", "coverage_changed", state))
                self.assertIsNone(coverage["project_id"])
                self.assertEqual(amount["change_type"], "amount_changed")

    def test_country_expansion_is_not_new_project_activity(self):
        old = self.capture([project()], countries=("IN", "BD"))
        new = self.capture([project(), project("P100002", "BD"), project("P100003", "PK")],
                           LATE, ("BD", "IN", "PK"))
        changes = compare(verify(old), verify(new))["changes"]
        self.assertEqual([e["old_value"] for e in changes], ["empty_api_result", "not_requested"])
        self.assertTrue(all(e["change_type"] == "coverage_changed" for e in changes))

    def test_global_identity_across_country_correction(self):
        common = [project(), project("P100002", "BD")]
        old = self.capture(common + [project("P100003")], countries=("IN", "BD"))
        new = self.capture(common + [project("P100003", "BD")], LATE, ("BD", "IN"))
        change, = compare(verify(old), verify(new))["changes"]
        self.assertEqual((change["field"], change["old_value"], change["new_value"]), ("iso3", "IND", "BGD"))

    def test_scope_order_and_kind_guards(self):
        a = self.capture([project()])
        b = self.capture([project()], LATE, start=2021)
        with self.assertRaisesRegex(ValueError, "windows"):
            write_report(a, b, self.output)
        later = self.capture([project()], LATE)
        with self.assertRaisesRegex(ValueError, "chronological"):
            write_report(later, a, self.output)
        with self.assertRaisesRegex(ValueError, "chronological"):
            write_report(a, self.capture([project(amount="0")]), self.output)
        with self.assertRaisesRegex(ValueError, "mix"):
            write_report(a, seal(self.source, self.store), self.output)
        self.assertFalse(self.output.exists())

    def test_tamper_detection_before_publication_and_on_restore(self):
        a = self.capture([project()])
        (self.source / "projects.csv").write_text("corrupt")
        with self.assertRaisesRegex(ValueError, "CSV differs"):
            seal(self.source, self.store, synthetic=True)
        self.assertEqual(list(self.store.iterdir()), [a])
        a.chmod(0o600)
        a.write_bytes(a.read_bytes() + b"x")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            write_report(a, a, self.output)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.capture([project()])
        self.assertFalse(self.output.exists())

    def test_legacy_label_preserved_but_not_pooled(self):
        with patch.object(wb, "AMOUNT_BASIS", PILOT_BASIS):
            pilot = self.capture([project()])
        current = self.capture([project()], LATE)
        self.assertEqual(verify(pilot).meta["amount_basis"], PILOT_BASIS)
        with self.assertRaisesRegex(ValueError, "basis labels"):
            write_report(pilot, current, self.output)

    def test_missing_query_evidence_is_not_a_zero_count(self):
        first = self.capture([project(), project("P100002", "BD")], countries=("IN", "BD"))
        self.extract([project()], LATE)
        path = self.source / "quality.json"
        meta = json.loads(path.read_text())
        meta["countries"].append("BD")
        path.write_text(json.dumps(meta))
        with sqlite3.connect(self.source / "projects.sqlite") as db:
            db.execute("UPDATE metadata SET value=? WHERE key='countries'", (json.dumps(meta["countries"]),))
        later = seal(self.source, self.store, synthetic=True)
        event, = compare(verify(first), verify(later))["changes"]
        self.assertEqual((event["change_type"], event["new_value"]),
                         ("coverage_changed", "missing_query_evidence"))

    def test_reject_unsupported_units_even_when_metadata_agrees(self):
        self.extract([project()])
        path = self.source / "quality.json"
        meta = json.loads(path.read_text())
        meta["amount_unit"] = "EUR"
        path.write_text(json.dumps(meta))
        with sqlite3.connect(self.source / "projects.sqlite") as db:
            db.execute("UPDATE metadata SET value=? WHERE key='amount_unit'", (json.dumps("EUR"),))
        with self.assertRaisesRegex(ValueError, "amount basis"):
            seal(self.source, self.store, synthetic=True)


if __name__ == "__main__":
    unittest.main()
