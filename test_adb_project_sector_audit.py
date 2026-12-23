import unittest
import xml.etree.ElementTree as E
from adb_project_sector_audit import links,project_evidence,sector_audit

class ProjectSectorTests(unittest.TestCase):
    def test_links_and_conflict(self):
        a=E.fromstring('<a><document-link url="https://www.adb.org/projects/12345-001/main#x;https://www.adb.org/projects/54321-002/main"/><document-link url="https://www.adb.org/sites/default/files/project-documents/12345/12345-001-lna-en.pdf"/><document-link url="https://www.adb.org.evil.test/projects/11111-001/main"/></a>')
        self.assertEqual(links(a),({"12345-001","54321-002"},{"12345-001"}))
        self.assertEqual(project_evidence(a,"XM-DAC-46004-12345-001-LN1","12345-001")["project_evidence_status"],"page_conflict")
        with self.assertRaises(ValueError):project_evidence(a,"XM-DAC-46004-12345-001-LN1","54321-002")
    def test_document_only(self):
        a=E.fromstring('<a><document-link url="https://www.adb.org/sites/default/files/project-documents/12345/12345-001-lna-en.pdf"/></a>')
        self.assertEqual(project_evidence(a,"XM-DAC-46004-12345-001-LN1","12345-001")["project_evidence_status"],"document_match")
    def test_prefix_aggregation(self):
        s=E.fromstring('<a><sector code="21020" percentage="40"/><sector code="21030" percentage="40"/><sector code="14020" percentage="20"/></a>')
        r=sector_audit(list(s))
        self.assertIsNone(r["strict_code"])
        self.assertEqual(r["strict_prefix"],"210")
    def test_duplicate_sensitivity(self):
        s=E.fromstring('<a><sector code="21020" percentage="30"/><sector code="21020" percentage="30"/><sector code="14020" percentage="40"/></a>')
        r=sector_audit(list(s))
        self.assertIsNone(r["strict_prefix"])
        self.assertTrue(r["duplicate_code"])
        self.assertEqual(r["aggregate_code_sensitivity"],"21020")
        self.assertEqual(r["aggregate_prefix_sensitivity"],"210")
    def test_ties_invalid_single(self):
        def r(s):return sector_audit(list(E.fromstring("<a>"+s+"</a>")))
        self.assertIsNone(r('<sector code="21020" percentage="50"/><sector code="14020" percentage="50"/>')["strict_prefix"])
        self.assertEqual(r('<sector code="21020" percentage="99"/>')["sector_audit_status"],"invalid")
        self.assertEqual(r('<sector code="21020" vocabulary="99"/>')["sector_audit_status"],"invalid")
        self.assertEqual(r('<sector code="21020"/>')["strict_prefix"],"210")
if __name__=="__main__":unittest.main()
