import unittest
from adb_disbursement_lag import activity_result,analyze,summarize


def tx(kind,day,value,cur="USD"):
    return (kind,day,cur,value)


class LagTests(unittest.TestCase):
    def test_zero_negative_not_events(self):
        r=activity_result("A","IND",[tx("2","2020-01-01","100"),tx("3","2020-01-01","0"),
             tx("3","2020-01-02","-3"),tx("3","2020-01-31","1")])
        self.assertEqual(r["lag_days"],30)
        self.assertEqual(r["zero_disbursement_records"],1)
        self.assertEqual(r["negative_disbursement_records"],1)

    def test_exact_horizon_and_censoring(self):
        a=[("A","IND"),("B","IND"),("C","IND"),("D","IND")]
        t=[(aid,*tx("2","2024-01-01","100")) for aid,_ in a]
        t += [("A",*tx("3","2024-12-31","1")),("B",*tx("3","2025-01-01","1")),
              ("C",*tx("3","2026-01-01","1"))]
        _,r=analyze(a,t)
        p=r["pooled"]
        self.assertEqual(p["reported_event_counts"]["365"],1)
        self.assertEqual(p["no_positive_event_within_365"],3)
        self.assertEqual(p["first_event_after_365_by_cutoff"],1)
        self.assertEqual(p["no_positive_event_by_cutoff"],2)
        self.assertEqual(p["median_days_among_events_within_365"],365)

    def test_exclusions(self):
        base=[tx("2","2020-01-01","100")]
        for extra,status in [([tx("3","2019-12-31","1")],"precommitment_positive_disbursement"),
                             ([tx("3","2020-02-01","1","EUR")],"mixed_positive_transaction_currencies")]:
            self.assertEqual(activity_result("A","IND",base+extra)["status"],status)
        self.assertEqual(activity_result("A","IND",[])["status"],"no_positive_commitment")
        self.assertEqual(activity_result("A","IND",base+[tx("2","2019-01-01","1")])["status"],"outside_cohort")

    def test_same_day_and_denominator(self):
        a=[("A","IND"),("B","IND")]
        t=[("A",*tx("2","2020-01-01","1")),("A",*tx("3","2020-01-01","1")),("B",*tx("2","2020-01-01","1"))]
        _,r=analyze(a,t)
        self.assertEqual(r["pooled"]["reported_event_pct"]["30"],50)
        self.assertEqual(r["pooled"]["median_days_among_events_within_365"],0)
        self.assertIsNone(summarize([])["reported_event_pct"]["365"])

    def test_duplicate_and_orphan(self):
        with self.assertRaises(ValueError):analyze([("A","IND"),("A","IND")],[])
        with self.assertRaises(ValueError):analyze([], [("A",*tx("2","2020-01-01","1"))])


if __name__=="__main__":unittest.main()
