import unittest
import xml.etree.ElementTree as E
from adb_covariates import extract,sector_screen,attach_wdi,summarize,INDICATORS

BASE="""<iati-activity default-currency="USD"><iati-identifier>XM-DAC-46004-12345-001-LN1</iati-identifier>
<default-finance-type code="421"/><sector code="21020" vocabulary="1"/>
<transaction><transaction-type code="2"/><transaction-date iso-date="2021-01-01"/><value>100</value></transaction>
<transaction><transaction-type code="2"/><transaction-date iso-date="2022-01-01"/><value>900</value></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2021-01-01"/><value>10</value></transaction>
</iati-activity>"""
LAG={"activity_id":"XM-DAC-46004-12345-001-LN1","iso3":"IND","cohort_year":"2021","first_positive_commitment":"2021-01-01"}
class CovariatesTests(unittest.TestCase):
    def test_only_first_day_commitments(self):
        r=extract(E.fromstring(BASE),LAG)
        self.assertEqual(r["first_day_positive_amount"],"100")
        self.assertEqual(r["finance_type_label"],"standard_loan")
        self.assertEqual(r["candidate_project_group"],"12345-001")
        self.assertEqual(r["sector_status"],"single_label_no_share")
        self.assertIsNone(r["max_reported_sector_share"])
    def test_override_and_non_usd(self):
        r=extract(E.fromstring(BASE.replace("<value>100","<finance-type code=\"110\"/><value currency=\"EUR\">100")),LAG)
        self.assertEqual(r["finance_type_label"],"standard_grant")
        self.assertEqual(r["native_currency"],"EUR")
        self.assertIsNone(r["log_first_day_usd"])
    def test_sector_ties_and_invalid(self):
        def s(x):return E.fromstring("<root>"+x+"</root>").findall("sector")
        self.assertEqual(sector_screen(s('<sector code="21020" percentage="50"/><sector code="14020" percentage="50"/>')),(None,"tied_max_share","50"))
        self.assertEqual(sector_screen(s('<sector code="21020" percentage="60"/><sector code="14020" percentage="40"/>'))[0],"21020")
        self.assertEqual(sector_screen(s('<sector code="21020" percentage="50"/>'))[1],"invalid_shares")
        self.assertEqual(sector_screen(s('<sector code="21020" vocabulary="99"/>'))[1],"unrecognized")
    def test_lag_mismatch(self):
        with self.assertRaises(ValueError):extract(E.fromstring(BASE),{**LAG,"first_positive_commitment":"2020-01-01"})
    def test_prior_year_not_imputed(self):
        r=extract(E.fromstring(BASE),LAG)
        q={("IND",2020,c):"50" for c in INDICATORS}
        q[("IND",2021,"IT.NET.USER.ZS")]="99"
        del q[("IND",2020,"IT.NET.USER.ZS")]
        attach_wdi(r,q)
        self.assertEqual(r["wdi_reference_year"],2020)
        self.assertIsNone(r["internet_use_pct"])
        self.assertEqual(summarize([r])["all_wdi_observed"],0)

if __name__=="__main__":unittest.main()
