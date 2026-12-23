import importlib.util
import unittest
from adb_sector_cox import sector_group,merge,schoenfeld
from adb_cox import fit

class SectorTests(unittest.TestCase):
    def test_grouping(self):
        for p,g in (("140","water"),("210","transport"),("232","energy"),("240","finance"),("220","other_assigned"),("","unassigned")):
            self.assertEqual(sector_group(p),g)
        with self.assertRaises(ValueError):sector_group("AB1")

    def test_join(self):
        a={"activity_id":"A","iso3":"IND","candidate_project_group":"1","sector_code_candidate":"21020"}
        s={"activity_id":"A","iso3":"IND","candidate_project_group":"1","strict_code":"21020","strict_prefix":"210","aggregate_prefix_sensitivity":"210"}
        self.assertEqual(merge([a],[s])[0]["strict_prefix"],"210")
        with self.assertRaises(ValueError):merge([a],[{**s,"iso3":"BGD"}])
        with self.assertRaises(ValueError):merge([a],[{**s,"strict_code":"14020"}])
        with self.assertRaises(ValueError):merge([a],[])

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","statsmodels")),"Optional Cox dependencies")
class NumericalTests(unittest.TestCase):
    def test_residuals_with_ties(self):
        import numpy as np
        rng=np.random.default_rng(723)
        x=rng.normal(size=(120,2));t=rng.integers(0,30,120);e=(rng.random(120)<.7).astype(int)
        m,r=fit(t,e,x,np.arange(120))
        d=schoenfeld(m,r,t,e,["a","b"])
        self.assertEqual(d["event_residual_count"],sum(e))
        self.assertLess(d["score_max_abs"],1e-6)
        self.assertTrue(all(abs(v)<=1 for v in d["scaled_residual_spearman_rho"].values()))

if __name__=="__main__":unittest.main()
