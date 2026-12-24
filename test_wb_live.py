"""Offline synthetic fixtures for the v3 collector and longitudinal report."""
from contextlib import redirect_stdout
from datetime import date, datetime
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import mdb_projects as wb
import wb_live
import wb_snapshots as snapshots
from test_mdb_projects import fake, project


def row(pid="P100001", country="IN", approved="2025-06-20", amount="2500000", status="Active",
        stage="Board Approved"):
    result = project(pid, country, amount, status, approved)
    result["status"] = result.pop("projectstatusdisplay")
    result["last_stage_reached_name"] = stage
    return result


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.urls = []

    def capture(self, day, records, countries=("IN",), recent=True):
        def fetch(url):
            self.urls.append(url)
            code = parse_qs(urlsplit(url).query)["countrycode_exact"][0]
            return fake([r for r in records if r["countrycode"] == [code]])(url)

        work = self.root / "extract"
        with patch.object(wb, "datetime") as clock, redirect_stdout(StringIO()):
            clock.now.return_value = datetime.fromisoformat(day + "T12:00:00+00:00")
            wb.build(work, *wb.RECENT_WINDOW, countries=countries, fetch=fetch,
                     allow_empty_country=True, recent=recent)
        return snapshots.seal(work, self.root / "history", synthetic=True)

    def test_api_units_and_cutoff(self):
        path = self.capture("2026-01-02", [
            row(), row("P100002", approved="2026-01-03"), row("P100003", status="Pipeline"),
            row("P100004", amount=None), row("P100005", amount="0")])
        snap = snapshots.verify(path)
        self.assertTrue(self.urls[0].startswith(wb.RECENT_API + "?"))
        query = parse_qs(urlsplit(self.urls[0]).query)
        self.assertEqual(query["enddate"], ["2026-01-02"])
        self.assertEqual(query["strdate"], ["2025-01-01"])
        self.assertEqual(snap.meta["quality"]["IND"]["excluded"],
                         {"after_observation_cutoff": 1, "status_excluded": 1})
        self.assertEqual([r["current_total_usd"] for r in snap.projects.values()], [2500000, None, 0])
        self.assertEqual(wb.normalize(row(amount="2.5"), "IN", 2025, 2027)[0][6], 2500000)
        for invalid in ("2.5", "-1", "NaN", "1,00"):
            with self.assertRaises(ValueError):
                wb.normalize(row(amount=invalid), "IN", 2025, 2027, cutoff=date(2026, 1, 2))

    def test_query_window_extends_into_2027(self):
        old = self.capture("2026-12-24", [row()])
        new = self.capture("2027-01-20", [row(), row("P100002", approved="2027-01-05")])
        self.assertEqual(snapshots.verify(new).meta["query_cutoff"], "2027-01-20")
        self.assertEqual(wb_live.analyze([old, new])["events"][0]["change_type"], "new_approval")
        last = self.capture("2028-02-01", [row()])
        self.assertEqual(snapshots.verify(last).meta["query_cutoff"], "2027-12-31")

    def test_future_and_pipeline_only_refuse_empty_publication(self):
        with self.assertRaisesRegex(ValueError, "No eligible"):
            self.capture("2026-12-24", [row(approved="2027-01-10"),
                                        dict(row("P100002", status="Pipeline"), projectstatusdisplay="Active")])
        self.assertFalse((self.root / "history").exists())

    def test_v3_offset_check(self):
        with self.assertRaisesRegex(ValueError, "offset"):
            wb.pages("BD", 2025, 2027, lambda url: {"os": 1, "total": 0},
                     cutoff=date(2026, 2, 20))

    def test_replay_and_mixed_versions(self):
        a = self.capture("2026-01-01", [row()])
        b = self.capture("2026-01-02", [row()])
        c = self.capture("2026-01-03", [row()])
        report = wb_live.analyze([c, b, a, b])
        self.assertEqual(len(report["versions"]), 3)
        self.assertEqual(report["events"], [])
        self.assertEqual(report["projects"]["P100001"]["first_seen_type"], "baseline")
        self.assertEqual(report["recent_approvals"], [])
        legacy = self.capture("2026-01-04", [row(amount="2.5")], recent=False)
        with self.assertRaisesRegex(ValueError, "API versions"):
            wb_live.analyze([a, legacy])

    def test_backfill_and_stage_review(self):
        a = self.capture("2026-01-01", [row()])
        b = self.capture("2026-01-10", [row(), row("P100002"), row("P100003", approved="2026-01-07"),
                                       row("P100004", approved="2026-01-08", stage="Begin Negotiation"),
                                       row("P100005", approved="2026-01-09", stage=None)])
        report = wb_live.analyze([a, b])
        self.assertEqual(report["recent_approvals"], ["P100003"])
        self.assertEqual(report["stage_review"], ["P100004", "P100005"])
        self.assertEqual([r["first_seen_type"] for r in report["projects"].values()],
                         ["baseline", "backfill_candidate", "new_approval", "first_observed", "first_observed"])

    def test_disappearance_reappearance_and_revisions(self):
        a = self.capture("2026-01-01", [row(), row("P100002")])
        b = self.capture("2026-01-02", [row()])
        c = self.capture("2026-01-03", [row(), row("P100002", amount="3000000", status="Closed")])
        report = wb_live.analyze([a, b, c])
        p = report["projects"]["P100002"]
        self.assertEqual((p["first_seen"][:10], p["last_seen"][:10]), ("2026-01-01", "2026-01-03"))
        self.assertEqual(p["latest_observed_status"], "closed")
        self.assertEqual(p["reported_approval_date"], "2025-06-20")
        self.assertEqual(len(p["history"]), 2)
        self.assertEqual([e["change_type"] for e in report["events"]],
                         ["record_disappeared", "reappearance", "status_changed", "amount_changed"])
        revision = report["events"][-1]
        self.assertTrue(revision["observation_gap"])
        self.assertEqual((revision["old_value"], revision["new_value"]), (2500000, 3000000))
        self.assertEqual((revision["old_version"], revision["new_version"]), (a.stem, c.stem))
        self.assertEqual(revision["basis"], "api_reported_total")
        self.assertTrue(any(x["type"] == "large_count_drop" for x in report["coverage_warnings"]))

    def test_scope_and_whole_country_gaps(self):
        countries = ("IN", "BD")
        a = self.capture("2026-01-01", [row(), row("P100002", "BD")], countries)
        for selected in [("IN",), countries]:
            with self.subTest(selected=selected):
                b = self.capture("2026-01-02", [row()], selected)
                c = self.capture("2026-01-03", [row(), row("P100002", "BD"),
                                               row("P100003", "BD", "2026-01-03")], countries)
                report = wb_live.analyze([a, b, c])
                self.assertEqual([e["change_type"] for e in report["events"]],
                                 ["coverage_changed", "coverage_changed", "coverage_resumed"])
                self.assertEqual(report["projects"]["P100003"]["first_seen_type"], "first_observed")
                self.assertEqual(wb_live.analyze([a, b])["projects"]["P100002"]["presence"], "coverage_unknown")

    def test_partial_loss_despite_same_country_count(self):
        a = self.capture("2026-01-01", [row(), row("P100002")])
        b = self.capture("2026-01-10", [row(), row("P100003", approved="2026-01-09")])
        report = wb_live.analyze([a, b])
        self.assertEqual(report["coverage_warnings"][0]["type"], "possible_partial_coverage")
        self.assertEqual(report["projects"]["P100003"]["first_seen_type"], "first_observed")
        self.assertNotIn("new_approval", [e["change_type"] for e in report["events"]])

    def test_financing_history_and_recovery_after_count_drop(self):
        a = self.capture("2026-01-01", [row(), row("P100002")])
        b = self.capture("2026-01-02", [row(amount="100")])
        c = self.capture("2026-01-10", [row(amount="200"), row("P100003", approved="2026-01-05")])
        report = wb_live.analyze([a, b, c])
        self.assertEqual([e["new_value"] for e in report["events"] if e["change_type"] == "amount_changed"],
                         [100, 200])
        self.assertEqual(report["projects"]["P100003"]["first_seen_type"], "first_observed")
        self.assertEqual(report["projects"]["P100002"]["last_seen"][:10], "2026-01-01")
        self.assertEqual(report["projects"]["P100002"]["presence"], "absent")

    def test_query_and_brief(self):
        a = self.capture("2026-01-01", [row()])
        b = self.capture("2026-01-10", [row(status="Closed", amount="0")])
        c = self.capture("2026-01-20", [row(status="Closed", amount=None)])
        out = self.root / "report"
        report = wb_live.publish([c, a, b], out)
        self.assertEqual(json.loads((out / "lifecycle.json").read_text()), report)
        text = (out / "brief.md").read_text()
        for label in ["SYNTHETIC", "Financing field revisions (1)", "Status transitions (1)",
                      "2500000 → 0", "active → closed", "2026-01-20", "project-detail/P100001"]:
            self.assertIn(label, text)
        with patch("sys.argv", ["wb_live.py", "query", str(out), "--iso3", "ind", "--event", "field_missing"]), redirect_stdout(StringIO()) as log:
            wb_live.main()
        result, = json.loads(log.getvalue())["results"]
        self.assertIsNone(result["new_value"])
        with self.assertRaisesRegex(ValueError, "new report"):
            wb_live.publish([a], out)

    def test_reject_tampering_and_empty_input(self):
        a = self.capture("2026-01-01", [row()])
        self.assertIn("Only a baseline", wb_live.brief(wb_live.analyze([a])))
        a.chmod(0o600)
        a.write_bytes(a.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            wb_live.publish([a], self.root / "report")
        self.assertFalse((self.root / "report").exists())
        with self.assertRaises(ValueError):
            wb_live.analyze([])


if __name__ == "__main__":
    unittest.main()
