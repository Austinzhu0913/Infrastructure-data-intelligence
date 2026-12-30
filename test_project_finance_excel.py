"""Optional workbook tests. No network or pre-existing output required."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import project_finance as pf

try:
    import openpyxl
except ImportError:
    openpyxl = None
else:
    import project_finance_excel as ex


@unittest.skipUnless(openpyxl, "Install requirements-finance-excel.txt")
class WorkbookTests(unittest.TestCase):
    def setUp(self):
        self.c, self.s = pf.load(pf.BASE), pf.load(pf.CASES)
        self.book = ex.workbook(self.c, self.s)

    def test_structure(self):
        book = self.book
        for name in ("Summary", "Assumptions", "Scenarios", "Operations", "Construction",
                     "Debt", "Assets", "Checks", "Income", "Balance", "Cash Flow", "Credit", "Returns"):
            self.assertIn(name, book.sheetnames)
            self.assertTrue(book[name].freeze_panes)
        for sheet, ref in (("Summary", "C17"), ("Checks", "F6"), ("Debt", "F10"),
                           ("Credit", "F7"), ("Income", "F15"), ("Cash Flow", "F17")):
            self.assertEqual(book[sheet][ref].data_type, "f")
        self.assertGreater(ex.inspect(book), 3000)
        book["Income"]["F15"] = "=#REF!"
        with self.assertRaises(ValueError):
            ex.inspect(book)
        book["Income"]["F15"] = "=F15"
        with self.assertRaises(ValueError):
            ex.inspect(book)

    @unittest.skipUnless(shutil.which("soffice"), "LibreOffice not installed")
    def test_recalculated_scenarios_and_edits(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            book = self.book
            runs = []
            for name in ("Base", "Upside", "Downside", "Combined", "Grid 01"):
                book["Summary"]["C5"] = name
                source = path/(name+".xlsx")
                book.save(source)
                runs.append((source, self.c, self.s["cases"].get(name, dict(price=.8, capex=.9))))
            book["Summary"]["C5"] = "Base"
            edits = dict(method="equal_principal", interest=0, tariff=70)
            for i, row in enumerate(book["Assumptions"].values, 1):
                for k, v in edits.items():
                    if row[1] == k.capitalize():
                        book["Assumptions"].cell(i, 3, v)
            book.save(path/"edited.xlsx")
            runs.append((path/"edited.xlsx", {**self.c, **edits}, {}))
            book["Scenarios"]["D6"].value = None
            invalid = path/"invalid.xlsx"
            book.save(invalid)
            dest = path/"recalc"
            ex.recalculate([item[0] for item in runs]+[invalid], dest)
            for source, c, shock in runs:
                with self.subTest(source=source.name):
                    ex.reconcile(openpyxl.load_workbook(dest/source.name, data_only=True), c, shock)
            self.assertEqual(openpyxl.load_workbook(dest/invalid.name, data_only=True)["Summary"]["C6"].value,
                             "INVALID INPUT")
