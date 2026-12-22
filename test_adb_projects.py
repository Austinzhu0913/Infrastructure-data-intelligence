import tempfile
import unittest
from pathlib import Path
import sqlite3
from adb_projects import parse,summaries,build,amount

FIXTURE=b"""<iati-activities version="2.03" generated-datetime="2026-01-01T00:00:00Z">
<iati-activity default-currency="USD"><iati-identifier>XM-DAC-46004-FICTION-1</iati-identifier>
<reporting-org ref="XM-DAC-46004"/><recipient-country code="BD"/><activity-status code="2"/>
<transaction><transaction-type code="2"/><transaction-date iso-date="2020-01-01"/><value value-date="2019-12-31">100.25</value></transaction>
<transaction><transaction-type code="2"/><transaction-date iso-date="2020-06-01"/><value value-date="2020-06-01">-10.25</value></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2020-06-01"/><value currency="EUR" value-date="2020-06-01">50</value></transaction>
<transaction><transaction-type code="6"/></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2025-06-01"/><value value-date="2025-06-01">1</value></transaction>
</iati-activity></iati-activities>"""

class ADBTests(unittest.TestCase):
    def test_signed_currency_and_date(self):
        a,t,r=parse(FIXTURE)
        self.assertEqual((len(a),len(t)),(1,4))
        self.assertEqual(t[0][5:9],("2020-01-01","2019-12-31","USD","100.25"))
        self.assertEqual(t[2][7],"EUR")
        self.assertEqual(r["excluded_type_counts"],{"6":1})
    def test_groups_not_mixed(self):
        _,t,_=parse(FIXTURE);s=summaries(t)
        self.assertEqual(len(s),2)
        self.assertEqual(s[0]["signed_reported_amount"],"90.00")
        self.assertEqual(s[0]["negative_count"],1)
        self.assertEqual(s[1]["currency"],"EUR")
        self.assertEqual(s[1]["signed_reported_amount"],"50")
    def test_invalid_amount(self):
        for x in ("NaN","Infinity","1,000","1e5",""):
            with self.subTest(x=x),self.assertRaises(ValueError):amount(x)
    def test_reject_wrong_source(self):
        for raw in (FIXTURE.replace(b'ref="XM-DAC-46004"',b'ref="OTHER"'),FIXTURE.replace(b'code="BD"',b'code="IN"'),
                    FIXTURE.replace(b'version="2.03"',b'version="1.0"'),b'<!DOCTYPE iati-activities>'+FIXTURE):
            with self.assertRaises(ValueError):parse(raw)
    def test_duplicate_and_missing(self):
        act=FIXTURE[FIXTURE.index(b'<iati-activity '):FIXTURE.index(b'</iati-activity>')+len(b'</iati-activity>')]
        with self.assertRaises(ValueError):parse(FIXTURE.replace(b'</iati-activities>',act+b'</iati-activities>'))
        with self.assertRaises(ValueError):parse(FIXTURE.replace(b'iso-date="2020-01-01"',b'iso-date="2020-02-30"'))
        with self.assertRaises(ValueError):parse(FIXTURE.replace(b'default-currency="USD"',b''))
    def test_database(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"adb";r=build(FIXTURE,out)
            self.assertEqual(r["summary_transaction_count"],3)
            with sqlite3.connect(out/"adb_iati.sqlite") as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0],4)
                self.assertEqual(c.execute("SELECT signed_amount FROM transactions WHERE ordinal=2").fetchone()[0],"-10.25")
            with self.assertRaises(FileExistsError):build(FIXTURE,out)

if __name__=="__main__":unittest.main()
