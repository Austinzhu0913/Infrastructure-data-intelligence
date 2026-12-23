import copy
import unittest
from working_paper import load,validate,render,ROOT

class WorkingPaperTests(unittest.TestCase):
    def test_lineage_and_render(self):
        d,h=load(ROOT)
        validate(d)
        paper=render(d,h)
        self.assertIn("not peer reviewed",paper)
        self.assertIn("1.303 (1.196–1.419)",paper)
        self.assertIn("49.91%",paper)
        self.assertIn("369 days",paper)
        self.assertEqual(len(h),6)
    def test_reject_mismatched_inputs(self):
        d,h=load(ROOT)
        d["adjusted"]["models"]["M5_strict_sector"]["n"]+=1
        with self.assertRaises(ValueError):validate(d)
    def test_reject_vintage(self):
        d,h=load(ROOT)
        d["survival"]["source_fingerprint"]="changed"
        with self.assertRaises(ValueError):validate(d)

if __name__=="__main__":unittest.main()
