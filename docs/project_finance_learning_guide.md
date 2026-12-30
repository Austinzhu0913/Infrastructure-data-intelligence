# How to review a solar financing from the cash flows up

This is a worked review of a fictional 100 MW plant. Every number below comes from the
[synthetic assumptions](../examples/project_finance_base_case.json) or the resulting
[annual ledger](../results/2026-12-30/project_finance_annual.csv) and
[scenario table](../results/2026-12-30/project_finance_scenarios.csv).
No external transaction is represented. Money is nominal USD million unless explicitly labeled.
Recompute with full precision and round only for communication.

**The question to resolve** — why would a plant with positive project NPV, sufficient base-case cash
and 1.66× loan-life coverage still need restructuring? Record your initial answer. Then test it from
the perspectives of the owner and the lender.

## 1. Start with the boundary of the company

In corporate finance, an analyst might rely on a diversified group's consolidated earnings,
assets and refinancing capacity. In project finance a special purpose vehicle (SPV) owns the plant,
sells electricity, borrows and distributes residual cash. Limited recourse means a lender must identify
exactly which sponsor obligations it can enforce. The sponsor's other cash is outside these statements.

Here lifetime paid-in equity cannot exceed 45. The forecast calls for 30.807. The difference of 14.193
is unused capacity under an assumption. It gives no entitlement to post-completion cash.
The lender should ask for signed completion support and evidence of liquidity. The sponsor should ask
how long capital remains trapped. To see the distinction, set `equity_limit` to 1 in a copy. The first
3.000 call already fails. Operating projections then describe a conditional plant.

## 2. Walk the construction ledger

Use t0, t1 and t2 in the annual file. t0 is January 1, 2027 and t1 is December 31, 2027.
COD means commercial operation date. It follows completion on January 1, 2029.
Treat dates as discrete annual periods. Applying daily discounting changes the convention.

| Period | Development and works | Cash draw | Fee | IDC | Equity call | Closing debt |
|---|---:|---:|---:|---:|---:|---:|
| t0 | 2.0000 | 0 | 0 | 0 | 3.0000 | 0 |
| t1 | 31.2000 | 20.2800 | 0.2028 | 0.6084 | 11.1228 | 20.8884 |
| t2 | 46.8000 | 30.4200 | 0.3042 | 2.165904 | 16.6842 | 53.474304 |

Rebuild t1. Works = (75 EPC + 3 contingency) × 40% = 31.2. Draw = 65% × 31.2 = 20.28.
Interest during construction (IDC) = 6% × (0 opening + 20.28 / 2) = 0.6084.
The half-draw approximates spends spread over the year. Fee = 1% × 20.28.
Equity = 31.2 + 0.2028 − 20.28. Capitalized interest adds to both debt and plant.
Expensing it again in year one would understate taxable profit.

**Capital structure.** Cash commitment = draws = 50.700 because the facility is fully used here.
Debt at COD = 50.700 + 2.774304 = 53.474304. Sources = 53.474304 + 30.807 = 84.281304.
Uses = 80 of development and works + 0.507 fees + 2.774304 IDC + 1 cash.
Project cost excludes the 1 reserve. Leverage D/E = 53.474304 / 30.807 = 1.736×.
D/(D+E) = 63.45%. The 65% applies only to works. Using it against total funding overstates available debt.
More leverage may reduce initial sponsor checks while increasing the lender's exposure to production shocks.

## 3. From the meter through all three statements

Start with the first operating year, 2029. Follow a single column before calculating a return.

**Operations.** MW is capacity. MWh is energy over time. Gross generation = 100 × 8,760 × 24% = 210,240 MWh.
Uptime and losses leave 210,240 × 98% × 98% = 201,914.496 MWh. Here resource utilization excludes outages.
If a yield report already supplies net production, applying these discounts again understates sales.
Revenue = 201,914.496 × USD 62 × 99.5% / 1,000,000 = 12.456105.
The haircut is permanent. Collection timing appears below. From 2030 volume declines 0.5% annually,
price rises 1% and expenses rise 2.5%. These are nominal forecasts. A real discount rate would require deflation.

**Income statement.** It measures earned profit over a period. Rebuild these lines in order.

| Metric and arithmetic | 2029 | Interpretation and trap |
|---|---:|---|
| EBITDA = 12.456105 − 1.15 − 0.22 − 0.18 | 10.906105 | Operating margin before asset consumption, tax and financing. It ignores payment lags |
| Depreciation = 83.281304 / 20 | 4.164065 | Accounting allocation. The cash left during construction |
| EBIT = EBITDA − depreciation | 6.742040 | Operating earnings. Include net disposal in the final year |
| Interest = 53.474304 × 6% | 3.208458 | Principal repayment reduces a liability and is excluded from expenses |
| Tax = (6.742040 − 3.208458) × 25% | 0.883395 | Prior losses would reduce the base. A loss produces no refund |
| Net income = EBIT − interest − tax | 2.650186 | Adds to retained earnings before distributions. Cash available may differ |

**Balance sheet.** This is a stock at one date. Receivables = revenue × 12% = 1.494733.
Payables = 1.55 × 6% = 0.093. Net working capital (NWC) is 1.401733.
It started at zero, so the entire increase uses cash. In later periods deduct only the change.
Plant net of depreciation is 79.117239. Add 3.762333 cash and 1.494733 receivables.
Total assets of 84.374304 equal 53.474304 debt + 0.093 payables + 30.807 equity, up to rounding.
Retained earnings = opening balance + profit − distributions = 0 because the full profit is distributed.
Summing annual assets would count the same plant many times.

**Cash flow statement.** Operating cash (CFO) = earnings + depreciation − ΔNWC
= 2.650186 + 4.164065 − 1.401733 = 5.412519. Investing cash is zero this year.
Financing cash is −2.650186 for dividends. Opening 1 + 5.412519 − 2.650186 = 3.762333 closing cash.
That same balance must start 2030. Recheck 2040 separately because replacement uses investing cash.
A lender tests cash before debt. An equity owner receives only distributions permitted after that test.

**When the statements disagree**, isolate the first period of divergence. A difference equal to IDC suggests a
missing asset or debt entry. A gap equal to principal suggests it was expensed or deducted twice. A gap equal to
receivables suggests revenue was treated as collected immediately. Never force an offset into cash.

## 4. Rebuild debt and test credit

Principal grace lasts one operating year. The 2029 payment is still 3.208458 of interest.
For 13 subsequent payments, annuity service = B × r / [1 − (1+r)^−13] = 6.040463
with B = 53.474304 and r = 6%. Principal in 2030 = 6.040463 − 3.208458 = 2.832005.
Equal principal would instead pay 53.474304 / 13 = 4.113408 plus interest that year.
It retires exposure faster at the cost of greater early liquidity pressure. With zero coupon divide balance by remaining periods.

| Test | Worked calculation | How to use it |
|---|---|---|
| Interest coverage | EBIT / interest = 6.742040 / 3.208458 = 2.101× | Earnings headroom ignores principal and replacement. The sponsor can be profitable and still illiquid |
| CFADS | EBITDA − cash taxes − ΔNWC − renewal + net disposal = 10.906105 − 0.883395 − 1.401733 = 8.620977 | Cash available for debt service before financing. Confirm a lender's actual definition before using it |
| Annual DSCR | CFADS / scheduled service = 8.620977 / 3.208458 = 2.687× | Grace makes first-year coverage unusually high. Use contracted dues even if payment falls short |
| Minimum and average DSCR | Minimum of 14 service-year ratios = 1.095×. Arithmetic mean = 1.665× | No service means unavailable. The average hides the overhaul year |
| LLCR | Sum CFADS for operating years 1–14 discounted by 1.06^year, divided by 53.474304 = 1.662× | Loan life coverage at COD excludes the post-maturity tail. A good ratio cannot move later cash into an earlier payment date |

The 2040 replacement of 3 lowers CFADS to 6.616645. Divide by 6.040463 to get 1.095×.
The illustrative 1.25× threshold locks dividends even though service is paid. Raising the floor protects cash but may reduce
sponsor NPV. The cost of the lock depends on when the cash can be released.

Credit risk combines the chance of nonpayment and the consequences for the lender. The model estimates neither probabilities
nor recoveries. It tests paths. In Combined, 2032 requires 8.922599 against 7.717812 available.
Interest gets priority. The remaining 1.204787 becomes unpaid principal. The cumulative gap eventually reaches 20.581.
Later conditional production cannot erase earlier failure. In Downside the minimum is 0.758× and prior cash covers the deficiency.
These two outcomes illustrate why one needs both the coverage series and the opening cash schedule.

## 5. Value the asset and the shares separately

Start with the same 2029 EBITDA, then change the claimant.

* **FCFF** is unlevered free cash flow. Remove financing effects from taxes. Depreciation is 80 / 20 = 4,
  so tax is (10.906105 − 4) × 25% = 1.726526. FCFF = 10.906105 − 1.726526 − 1.401733 = 7.777846.
  Deduct development, works and renewal when incurred. Include final net disposal of −1 and working capital release.
  Adding loan proceeds would make a more levered plant look more productive.
* **FCFE before restrictions** = CFADS − development and works − fees + draws − scheduled service.
  In 2029 it equals 5.412519. This is residual capacity before retention. An investor receives **2.650186**,
  because distributions are also capped by profits. Sponsor cash flow = dividend + liquidation − capital calls.
  It starts at −3 and ends with 38.298729 liquidation in 2053. Trapped cash earns zero here.
  Counting both FCFE and liquidation as distributions double counts retained cash.
* **Discounted cash flow (DCF)** values future cash as of a common date. The operating stream has PV 82.367889
  at 8% as of January 1, 2027. For **NPV**, include the investment. Compute
  82.367889 − 2 − 31.2 / 1.08 − 46.8 / 1.08² = 11.355543.
  Sponsor NPV = sum of actual sponsor flows discounted by 1.115^t = −0.271091.
  Different timing, claims and hurdles explain the different signs. The lender still cares about payment dates.
* **IRR** solves sum of flow[t] / (1 + IRR)^t = 0. Test 9.717172% on FCFF and 11.400167% on sponsor flows.
  Equity IRR is higher yet misses 11.5%. Negative-positive-negative flows can yield multiple roots.
  For example, −100, 230, −132 has both 10% and 20% roots. Use NPV at the chosen hurdle instead.
  Financial returns omit emissions externalities, shadow prices and social opportunity costs needed for EIRR.
* **WACC** = E/(D+E) × Ke + D/(D+E) × Kd × (1 − tax) = 35% × 11.5% + 65% × 6% × 75% = 6.95%.
  This target mix and immediate tax shield are simplifying assumptions. Debt runs down to zero.
  Use the separately stated project hurdle for this exercise. Avoid adding another interest tax shield to FCFF.
* **Payback** counts years to first cumulative recovery. If cumulative flow before a crossing is −A and next flow B,
  interpolate A/B of the next year. The simple and discounted results are 10.812 and 19.296 years.
  Both omit the value of subsequent cash and can miss a later reversal. Neither demonstrates timely debt repayment.

## 6. Make and monitor a conditional recommendation

Read the [dashboard](../assets/project_finance_dashboard.svg) with the scenario CSV open.
Sensitivity changes one driver while holding the rest fixed. A scenario changes several together.
Price −10% and output −10% each reduce project NPV to 2.551 because they enter the same revenue product.
Together they reduce sales by 19%, before tax effects. A 200 bp coupon increase leaves project NPV unchanged,
but sponsor NPV falls to −4.252 and minimum DSCR to 0.979×. A one-year delay shifts revenues, adds 3.208458 IDC
and cuts project NPV to 5.254. Ten of 25 grid cells have negative project NPV. This is a count of designed cases,
with no probability interpretation.

**Screening decision.** The plant clears the asset hurdle. The proposed structure misses the sponsor hurdle,
locks one dividend year and fails under combined stress. Request restructuring. Compare lower debt, a longer tenor
and a funded overhaul reserve on equal assumptions before deciding. Each needs a funding source, a cost and a fresh downside test.

**Diligence.** Ask an engineer for an independently validated yield and degradation case. Reconcile it with the meter boundary.
Ask counsel who bears curtailment and termination losses under the power purchase agreement. Compare the buyer's
audited cash generation with its payment obligations. Obtain EPC scope, guarantees, contractor capacity, land and
permit evidence, tax review and sponsor liquidity evidence. Review community impacts and module sourcing.
These remain open questions. No executed agreement or external diligence supports the example.

**Monitoring.** Store approved budget, dated actual and latest projection separately. At t1 compare certified works
with 31.2 and calculate (actual / plan − 1). Reforecast IDC if completion slips. At COD reconcile meters to the planned
201,914.496 net MWh for the first full year. Split revenue variance into volume, realized price and collection.
Each quarter compare available cash with upcoming service. Before 2040 refresh replacement quotations and forward
coverage. Route a projected lock to treasury and credit review before declaring dividends. No actuals exist here.

## 7. Spreadsheet and code walkthrough

1. Follow the [run instructions](project_finance.md). In Excel open Guide and select Base in Summary C5.
   Trace the blue tariff assumption to Operations F8 and F9. Column C is t0, D and E are construction, F is 2029.
2. Follow Income F15 through Balance F17 and Cash Flow F17. Check Credit F6 and F7, then Returns F6 through F8.
   Look at column Q for 2040. Inspect all six Checks rows. A balanced forecast can still fail a covenant.
3. Select Combined. The extra carry year moves first operation to G. Inspect Liquidity and Debt in I for 2032.
   Verify Summary suppresses equity returns. Reset Base. Try a higher tariff in a copy and compare the same edit in JSON.
4. In Python read `validate`, then `model` in time order. `principal` and `tax_due` are small enough to check by hand.
   `summarize` aggregates only service periods for DSCR. `study` runs fresh cases. The report consumes those results.
   In the workbook generator `SCHEDULES` maps the same financial concepts to formulas. Underscores indicate prior columns.
5. Independently reproduce three checks from the CSV using only standard Python. Keep the blank DSCR years out of averages.

```python
import csv
with open("results/2026-12-30/project_finance_annual.csv") as f:
    rows = list(csv.DictReader(f))
for field, rate in [("fcff", .08), ("sponsor_cf", .115)]:
    print(sum(float(r[field]) / (1 + rate)**int(r["t"]) for r in rows))
print(min(float(r["cfads"])/float(r["service"]) for r in rows if float(r["service"]) > 0))
print(sum(float(r["cfads"])/1.06**n for n, r in enumerate(rows[3:17], 1)) / float(rows[2]["debt"]))
```

## 8. Self-assessment

Cover the right column. Give the number and a one-sentence implication.

| Question | Reference answer |
|---|---|
| 1. Why is 100 × 8,760 × 24% greater than sales? | 210,240 gross MWh becomes 201,914.496 after uptime and grid losses. Collection affects money only |
| 2. How much debt accumulates by the first year end? | 20.28 cash + 0.6084 IDC = 20.8884 |
| 3. Can you fund construction with 50.7 debt and 30.807 equity? | Yes for cash uses of 81.507 including fees and reserve. 2.774304 of noncash IDC increases both sides |
| 4. Why is 2029 CFO below EBITDA? | Deduct tax 0.883395, working capital 1.401733 and interest paid 3.208458 to reach 5.412519 |
| 5. Rebuild the 2029 balance sheet from claims | 53.474304 debt + 0.093 payables + 30.807 equity = 84.374304 assets |
| 6. What is 2030 principal under each method? | 2.832005 annuity versus 4.113408 equal principal. The latter needs more cash early |
| 7. How much more 2040 CFADS would meet 1.25× at unchanged service? | 1.25 × 6.040463 − 6.616645 ≈ 0.934. Identify its source before counting it |
| 8. What happens to LLCR with no debt? | It is undefined. Set debt_share to 0 and increase equity_limit explicitly to fund an all-equity case |
| 9. Does a 100 bp coupon rise lower project NPV? | No. It stays 11.356. Sponsor NPV falls to −2.231 through financing cash flows |
| 10. Which grid position reproduces Base? | Price 100%, works 100%. The central works column is 110% |
| 11. What is the first Combined payment gap? | 8.922599 − 7.717812 = 1.204787 in 2032. Suspend sponsor valuation |
| 12. Why can the sponsor reject positive project NPV? | Actual distributions earn 11.400% against 11.5% required. Sponsor NPV is −0.271 |
| 13. Does a 1.662× LLCR justify removing the annual test? | No. The loan-life aggregate conceals the 1.095× replacement-year minimum |
| 14. Can the grid support a 40% probability of negative NPV? | No. Ten negative cells reflect the chosen grid. There are no probability weights |
