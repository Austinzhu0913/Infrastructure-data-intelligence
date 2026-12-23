import importlib.util
import unittest
from adb_cox import join_rows,effect,unique,design,fit,split_arrays

C={"activity_id":"A","iso3":"IND","cohort_year":"2024","first_positive_commitment":"2024-01-01",
   "finance_type_label":"standard_loan","candidate_project_group":"P","wdi_reference_year":"2023",
   "first_day_positive_amount":"1","native_currency":"USD","log_first_day_usd":"0","gdp_per_capita_constant_usd":"100"}
L={"activity_id":"A","iso3":"IND","cohort_year":"2024","first_positive_commitment":"2024-01-01",
   "status":"eligible","lag_days":"365","first_positive_disbursement":"2024-12-31"}

class JoinTests(unittest.TestCase):
    def test_inclusive_horizon(self):
        r=join_rows([C],[L])[0]
        self.assertEqual((r["time"],r["event"]),(365,1))
        r=join_rows([C],[{**L,"lag_days":"366","first_positive_disbursement":"2025-01-01"}])[0]
        self.assertEqual((r["time"],r["event"]),(365,0))
    def test_non_usd_and_no_event(self):
        r=join_rows([{**C,"native_currency":"EUR","log_first_day_usd":""}],
                    [{**L,"lag_days":"","first_positive_disbursement":""}])[0]
        self.assertIsNone(r["log2_amount"])
        self.assertEqual(r["event"],0)
    def test_bad_join(self):
        with self.assertRaises(ValueError):join_rows([C],[{**L,"iso3":"BGD"}])
        with self.assertRaises(ValueError):unique([C,C])
        with self.assertRaises(ValueError):join_rows([C],[{**L,"first_positive_disbursement":"2024-12-30"}])
    def test_effect(self):
        self.assertEqual(effect(0,1)["hr"],1)
        with self.assertRaises(ValueError):effect(0,0)

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","statsmodels")),"Optional Cox research dependencies")
class NumericalTests(unittest.TestCase):
    def test_rank_guard(self):
        import numpy as np
        with self.assertRaises(ValueError):fit(np.arange(5),np.ones(5),np.ones((5,1)),np.arange(5))
    def test_split_risk_sets(self):
        import numpy as np
        rng=np.random.default_rng(821)
        x=rng.normal(size=(150,2));t=rng.integers(0,366,size=150);e=(rng.random(150)<.7).astype(int)
        g=np.arange(150)
        _,r=fit(t,e,x,g)
        tt,ee,xx,gg,ent=split_arrays(t,e,x,g)
        _,s=fit(tt,ee,xx[:,:-2],gg,entry=ent)
        np.testing.assert_allclose(r.params,s.params,atol=1e-6)
        self.assertAlmostEqual(r.llf,s.llf,places=6)
        self.assertEqual(sum(e),sum(ee))
        # Independent direct Breslow likelihood evaluation at the fitted coefficients.
        p=x@r.params
        ll=sum(p[(t==d)&(e==1)].sum()-sum((t==d)&(e==1))*np.log(np.exp(p[t>=d]).sum()) for d in sorted(set(t[e==1])))
        self.assertAlmostEqual(ll,r.llf,places=6)

if __name__=="__main__":unittest.main()
