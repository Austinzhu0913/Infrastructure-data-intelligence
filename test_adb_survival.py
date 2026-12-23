import unittest
from fractions import Fraction
from adb_survival import km,at,rmst,summary,observations

class SurvivalTests(unittest.TestCase):
    def test_tied_event_before_censor(self):
        s=km([(1,1),(1,0),(2,1),(3,0)])
        self.assertEqual(s[0]["at_risk_before"],4)
        self.assertEqual(s[0]["survival"],Fraction(3,4))
        self.assertEqual(s[1]["survival"],Fraction(3,8))
        self.assertEqual(at(s,3),Fraction(3,8))
        self.assertEqual(rmst(s,3),Fraction(17,8))
    def test_day_zero(self):
        s=km([(0,1),(2,0)])
        self.assertEqual(at(s,0),Fraction(1,2))
        self.assertEqual(rmst(s,2),1)
        self.assertEqual(summary([(0,1),(2,0)],(2,))["median_days"],0)
    def test_no_events_and_support(self):
        s=km([(5,0),(8,0)])
        self.assertEqual(rmst(s,8),8)
        self.assertIsNone(summary([(5,0),(8,0)],(8,9))["checkpoints"]["9"])
        self.assertIsNone(summary([(5,0),(8,0)],(8,))["median_days"])
        with self.assertRaises(ValueError):at(s,9)
    def test_all_events(self):
        s=km([(2,1),(2,1)])
        self.assertEqual(at(s,2),0)
        self.assertEqual(rmst(s,2),2)
    def test_administrative_cutoff(self):
        base={"status":"eligible","activity_id":"A","first_positive_commitment":"2024-12-31","lag_days":365}
        self.assertEqual(observations([base],365),[(365,1)])
        self.assertEqual(observations([{**base,"lag_days":""}],730),[(365,0)])
        with self.assertRaises(ValueError):observations([{**base,"lag_days":366}],730)
        with self.assertRaises(ValueError):observations([base,base])
    def test_fixed_window_matches_proportion(self):
        s=summary([(10,1),(20,1),(365,0),(365,0),(365,0)],(365,))
        self.assertEqual(s["checkpoints"]["365"]["reported_event_pct"],40)
        self.assertEqual(s["checkpoints"]["365"]["at_risk_before_day"],3)
        self.assertEqual(s["checkpoints"]["365"]["restricted_mean_event_free_days"],225)
        self.assertIsNone(s["median_days"])

if __name__=="__main__":unittest.main()
