"""Synthetic reference SPV. Independent identities, hand checks and publication tests."""
import copy
import csv
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

import project_finance as pf
import project_finance_report as report


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.c, self.s = pf.load(pf.BASE), pf.load(pf.CASES)
        self.a, self.m = pf.model(self.c)

    def test_operations(self):
        y = self.a[3]
        gross = 100*8760*.24
        sales = gross*.98*.98
        revenue = sales*62*.995/1e6
        self.assertEqual(gross, y["gross_mwh"])
        self.assertAlmostEqual(sales, y["net_mwh"])
        self.assertAlmostEqual(self.a[4]["net_mwh"], sales*.995)
        self.assertAlmostEqual(y["revenue"], revenue)
        self.assertAlmostEqual(y["ebitda"], revenue-1.55)
        self.assertAlmostEqual(y["depreciation"], 83.281304/20)
        self.assertAlmostEqual(y["tax"], (revenue-1.55-83.281304/20-.06*53.474304)*.25)
        self.assertAlmostEqual(y["delta_nwc"], revenue*.12-1.55*.06)
        self.assertAlmostEqual(sum(r["delta_nwc"] for r in self.a), 0)
        self.assertEqual(self.a[-1]["exit_net"], -1)
        self.assertAlmostEqual(sum(r["depreciation"] for r in self.a), self.m["project_cost"]+3)

    def test_losses(self):
        self.assertEqual(pf.tax_due(-1, 1, .25), (0, 2))
        self.assertEqual(pf.tax_due(3, 2, .25), (.25, 0))
        a, _ = pf.model(self.c, {"price": 0})
        self.assertTrue(a[3]["loss_cf"] > 0)
        self.assertLess(a[3]["dscr"], 0)
        self.assertEqual(a[3]["tax"], 0)

    def test_every_statement_in_all_cases(self):
        for name, shock in self.s["cases"].items():
            rows, m = pf.model(self.c, shock)
            plant = retained = debt = cash = equity = 0.
            for r in rows:
                with self.subTest(case=name, t=r["t"]):
                    plant += r["additions"]-r["depreciation"]
                    debt += r["draw"]+r["idc"]-r["principal_paid"]
                    cash += r["cfo"]+r["cfi"]+r["cff"]
                    retained += r["net_income"]-r["dividend"]-r["liquidation"]+r["capital_return"]
                    equity += r["injection"]-r["capital_return"]
                    self.assertAlmostEqual(plant, r["net_plant"])
                    self.assertAlmostEqual(debt, r["debt"])
                    self.assertAlmostEqual(cash, r["cash"])
                    self.assertAlmostEqual(r["opening_cash"]+r["cash_change"], cash)
                    self.assertAlmostEqual(retained, r["retained"])
                    self.assertAlmostEqual(equity+retained, r["book_equity"])
                    self.assertAlmostEqual(r["assets"], r["liabilities"]+r["book_equity"])
                    self.assertAlmostEqual(r["net_income"]+r["depreciation"]-r["exit_net"]-r["delta_nwc"]
                                           +r["interest"]-r["interest_paid"], r["cfo"])
                    self.assertAlmostEqual(max(0, r["required_cash"]-r["available_cash"]),
                                           r["unpaid_cost"]+r["service_shortfall"])
                    self.assertGreaterEqual(r["cash"], -pf.TOL)
                    if r["phase"] != "operation":
                        self.assertAlmostEqual(r["draw"]+r["injection"], r["capex"]+r["fee"]+r["cash_change"])
            self.assertAlmostEqual(m["peak_debt"]+m["equity"], m["funding_requirement"])

    def test_draws_grace_and_interest(self):
        self.assertEqual(self.a[0]["injection"], 3)
        self.assertAlmostEqual(self.a[1]["draw"], 78*.4*.65)
        self.assertAlmostEqual(self.a[1]["idc"], 20.28*.03)
        self.assertAlmostEqual(self.a[2]["idc"], (20.28+.6084+30.42/2)*.06)
        self.assertEqual(self.a[2]["interest"], 0)
        self.assertEqual(self.a[3]["idc"], 0)
        self.assertEqual(self.a[3]["principal_due"], 0)
        self.assertAlmostEqual(self.a[3]["interest_paid"], self.m["peak_debt"]*.06)

    def test_annuity(self):
        payment = self.m["peak_debt"]*.06/(1-1.06**-13)
        for r in self.a[4:17]:
            self.assertAlmostEqual(r["service"], payment)
        self.assertAlmostEqual(self.a[16]["debt"], 0)
        self.assertEqual(self.m["maturity"], "2042-12-31")

    def test_equal_principal_and_free_loan(self):
        for edit in (dict(method="equal_principal"), dict(interest=0)):
            rows, m = pf.model({**self.c, **edit})
            for r in rows[4:17]:
                self.assertAlmostEqual(r["principal_paid"], m["peak_debt"]/13)
            self.assertAlmostEqual(rows[-1]["debt"], 0)
        self.assertIsNone(rows[3]["dscr"])
        self.assertEqual(m["idc"]+m["interest_paid"], 0)

    def test_all_equity_and_fcff_neutrality(self):
        rows, m = pf.model(dict(self.c, debt_share=0, equity_limit=100))
        for key in ("llcr", "min_dscr", "average_dscr", "maturity"):
            self.assertIsNone(m[key])
        for r, base in zip(rows, self.a):
            self.assertIsNone(r["dscr"])
            self.assertAlmostEqual(r["fcff"], base["fcff"])
        self.assertNotEqual(self.a[3]["fcfe"], self.a[3]["sponsor_cf"])
        self.assertAlmostEqual(self.a[3]["fcfe"], self.a[3]["cfads"]-self.a[3]["service"])
        self.assertAlmostEqual(self.a[-1]["sponsor_cf"], 38.298729, places=5)

    def test_valuation(self):
        self.assertAlmostEqual(pf.npv(.10, [-100, 121]), 10)
        self.assertAlmostEqual(pf.irr([-100, 0, 121])[0], .1)
        self.assertAlmostEqual(pf.irr([-100, 80])[0], -.2)
        self.assertAlmostEqual(pf.payback([-10, 5, 10]), 1.5)
        self.assertIsNone(pf.payback([-10, 1]))
        self.assertAlmostEqual(self.m["wacc"], .35*.115+.65*.06*.75)
        self.assertAlmostEqual(self.m["operating_dcf"]-2-31.2/1.08-46.8/1.08**2, self.m["project_npv"])
        self.assertGreater(self.m["discounted_payback"], self.m["payback"])
        for key, flow in (("equity_irr", "sponsor_cf"), ("project_irr", "fcff")):
            self.assertAlmostEqual(0, pf.npv(self.m[key], [r[flow] for r in self.a]))

    def test_irr_refusals(self):
        for flows, reason in [([0, 0], "no_investment"), ([-1, -1], "no_sign_change"),
                              ([-100, 230, -132], "ambiguous_signs"), ([-1, 12], "outside_open_bracket")]:
            self.assertEqual(pf.irr(flows), (None, reason))
        self.assertEqual(pf.irr([-10, 11], iterations=0), (None, "nonconvergence"))
        with self.assertRaises(ValueError):
            pf.npv(-1, [1])

    def test_credit(self):
        ratios = []
        for r in self.a:
            expected = r["ebitda"]+r["exit_net"]-r["tax"]-r["delta_nwc"]-r["replacement"]
            self.assertAlmostEqual(r["cfads"], expected)
            if r["service"]:
                ratios.append(expected/r["service"])
                self.assertAlmostEqual(r["dscr"], ratios[-1])
            else:
                self.assertIsNone(r["dscr"])
        self.assertEqual(self.m["breaches"], ["2040-12-31"])
        self.assertEqual(self.a[14]["dividend"], 0)
        self.assertAlmostEqual(min(ratios), self.m["min_dscr"])
        self.assertAlmostEqual(sum(ratios)/14, self.m["average_dscr"])
        pv = sum(self.a[i+2]["cfads"]/1.06**i for i in range(1, 15))
        self.assertAlmostEqual(pv/53.474304, self.m["llcr"])

    def test_shocks_and_grid(self):
        before = copy.deepcopy((self.c, self.s))
        a, m, grid = pf.study(self.c, self.s)
        self.assertEqual(before, (self.c, self.s))
        self.assertEqual((a, m, grid), pf.study(self.c, self.s))
        self.assertEqual((len(m), len(grid)), (15, 25))
        base = next(r for r in grid if r["price"] == r["capex"] == 1)
        self.assertEqual(base["project_npv"], self.m["project_npv"])
        for key in ("price", "generation"):
            rows, _ = pf.model(self.c, {key: .9})
            self.assertAlmostEqual(rows[3]["revenue"], a[3]["revenue"]*.9)
        self.assertLess(m["CAPEX +20%"]["project_npv"], self.m["project_npv"])
        self.assertLess(m["Rate +200bp"]["min_dscr"], self.m["min_dscr"])
        self.assertLess(m["Rate +100bp"]["equity_npv"], self.m["equity_npv"])
        self.assertEqual(m["Rate +100bp"]["project_npv"], self.m["project_npv"])
        self.assertTrue(m["Downside"]["under_one"])
        self.assertEqual(m["Downside"]["shortfall"], 0)

    def test_delay(self):
        a, m = pf.model(self.c, dict(delay=1))
        self.assertEqual(m["cod"], "2030-01-01")
        self.assertEqual(m["maturity"], "2043-12-31")
        self.assertEqual(a[3]["revenue"], 0)
        self.assertEqual(a[4]["revenue"], self.a[3]["revenue"])
        self.assertAlmostEqual(a[3]["idc"], self.m["peak_debt"]*.06)
        self.assertLess(m["project_npv"], self.m["project_npv"])

    def test_no_implicit_rescue(self):
        a, m = pf.model(self.c, self.s["cases"]["Combined"])
        self.assertEqual(m["first_distress"], "2032-12-31")
        self.assertGreater(m["shortfall"], 20)
        self.assertIsNone(m["equity_npv"])
        self.assertEqual(m["equity_irr_status"], "distress")
        self.assertAlmostEqual(a[-1]["obligations"], m["shortfall"])
        self.assertGreater(a[-1]["debt"], 0)
        self.assertTrue(all(r["dividend"]+r["liquidation"] == 0 for r in a if r["distressed"]))
        a, m = pf.model(dict(self.c, equity_limit=1))
        self.assertEqual(m["equity"], 1)
        self.assertEqual(m["first_distress"], self.c["valuation_date"])
        self.assertAlmostEqual(m["construction_gap"], 29.807)
        self.assertGreater(a[2]["claims"], 0)

    def test_invalid_inputs(self):
        for k, value in dict(mw=-1, life=0, debt_share=1, interest=-.01, project_discount=-1,
                             spend_weights=[.5, .4], depreciation_years=26, depreciation="accelerated",
                             grace=14, unit="USD", currency="EUR", tariff=float("nan"),
                             epc=float("inf"), hours=True, cod="2020-05-31", tax=25).items():
            with self.subTest(k=k), self.assertRaises(ValueError):
                pf.model({**self.c, k: value})
        with self.assertRaises(ValueError):
            pf.model({})
        for shock in (dict(delay=-1), dict(price=-1), dict(rate_add=1), dict(typo=1)):
            with self.assertRaises(ValueError):
                pf.model(self.c, shock)
        with self.assertRaises(ValueError):
            pf.study(self.c, dict(self.s, price_axis=[]))

    def test_publication(self):
        with TemporaryDirectory() as tmp:
            one, two = (Path(tmp)/name for name in ("a", "b"))
            for dest in (one, two):
                report.run(pf.BASE, pf.CASES, dest)
            with self.assertRaises(ValueError):
                report.run(pf.BASE, pf.CASES, one)
            manifest = pf.load(one/"project_finance_manifest.json")
            self.assertEqual(manifest, pf.load(two/"project_finance_manifest.json"))
            for name, digest in manifest["sha256"].items():
                self.assertEqual(sha256((one/name).read_bytes()).hexdigest(), digest)
            self.assertEqual(pf.load(one/"project_finance_summary.json")["base"], self.m)
            with (one/"project_finance_annual.csv").open() as f:
                self.assertEqual([float(r["fcff"]) for r in csv.DictReader(f)], [r["fcff"] for r in self.a])
            memo = (one/"project_finance_investment_memo.md").read_text()
            for key in ("project_cost", "equity_npv", "min_dscr", "llcr", "operating_dcf"):
                self.assertIn(f'{self.m[key]:.3f}', memo)
            svg = ElementTree.parse(one/"project_finance_dashboard.svg")
            _, cases, grid = pf.study(self.c, self.s)
            for k in ("ebitda", "revenue", "debt", "service", "fcff", "sponsor_cf", "dscr",
                      "project_npv", "grid_project_npv", "grid_min_dscr"):
                rows = grid if k.startswith("grid_") else cases.values() if k == "project_npv" else self.a
                key = k.removeprefix("grid_")
                self.assertEqual([float(e.get("data-value")) for e in svg.findall(f".//*[@data-key='{k}']")],
                                 [r[key] for r in rows if r[key] is not None])
