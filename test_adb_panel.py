import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from adb_panel import build,independent_audit
from test_adb_projects import FIXTURE

def fixture(code):
    return FIXTURE.replace(b'code="BD"',f'code="{code}"'.encode()).replace(b'FICTION-1',f'FICTION-{code}'.encode())

class ADBPanelTests(unittest.TestCase):
    def test_two_countries_and_audit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"panel";r=build(p,("BD","IN"),fixture)
            self.assertEqual((r["observed_countries"],r["activity_count"],r["selected_transactions"]),(2,2,8))
            self.assertEqual(independent_audit(p)["status"],"pass")
            self.assertEqual(r["window_transactions"],6)
            self.assertTrue((p/"raw/IN.xml").exists())

    def test_missing_and_failure(self):
        def getter(code):
            if code=="BD":return fixture(code)
            raise HTTPError("https://example.invalid",404,"missing",{},None)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"panel";r=build(p,("BD","TH"),getter)
            self.assertEqual(r["countries"]["TH"]["status"],"source_not_found")
            self.assertEqual(r["observed_countries"],1)
            self.assertNotIn("THA",(p/"country_year_transactions.csv").read_text())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"panel"
            with self.assertRaises(HTTPError):
                build(p,("BD",),lambda c: (_ for _ in ()).throw(HTTPError("https://example.invalid",403,"forbidden",{},None)))
            self.assertFalse(p.exists())

    def test_overlap_and_wrong_country(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"panel"
            with self.assertRaisesRegex(ValueError,"overlaps"):
                build(p,("BD","IN"),lambda c:FIXTURE.replace(b'code="BD"',f'code="{c}"'.encode()))
            with self.assertRaises(ValueError):build(p,("IN",),lambda c:FIXTURE)
            self.assertFalse(p.exists())

    def test_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"panel";build(p,("BD",),fixture)
            csv=p/"country_year_transactions.csv";original=csv.read_text()
            csv.write_text(original.replace("90.00","99.00"))
            with self.assertRaisesRegex(ValueError,"summary reconciliation"):independent_audit(p)
            csv.write_text(original)
            raw=p/"raw/BD.xml";raw.write_bytes(raw.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):independent_audit(p)

if __name__=="__main__":unittest.main()
