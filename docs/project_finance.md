# Solar SPV model and audit manual

Independent infrastructure investment research and project finance analytics prototype.
The 100 MW plant, its company, contracts, prices, costs and financing are entirely synthetic.
There is no actual AIIB, World Bank or ADB transaction, credit approval or investment advice.
Illustrative analytical thresholds only. No public or restricted project records enter this model.
No market benchmarks, institutional terms or mobilized capital can be inferred.

[Investment memorandum](project_finance_investment_memo.md) · [Worked guide](project_finance_learning_guide.md) · [Dashboard](../assets/project_finance_dashboard.svg) · [Results](../results/2026-12-30/)

## Run and inspect

From the repository root with Python 3.11 or newer, choose a new output path each time.
The core and charts use only the standard library. No API, credentials or network are required.

```bash
python project_finance.py --help
python project_finance.py --config examples/project_finance_base_case.json \
  --scenarios examples/project_finance_scenarios.json --output outputs/project_finance/base
python -m unittest -v test_project_finance
```

For the optional workbook install the pinned dependency in a virtual environment.
Install LibreOffice separately and put `soffice` on PATH to use `--verify`.
This step can take several minutes and significant memory on headless Calc.
Omit the switch for a formula-only file with empty caches pending recalculation.

```bash
python -m pip install -r requirements-finance-excel.txt
python project_finance_excel.py --config examples/project_finance_base_case.json \
  --scenarios examples/project_finance_scenarios.json \
  --output outputs/project_finance/Infrastructure_Project_Finance_Model.xlsx --verify
python -m unittest -v test_project_finance_excel
```

For repository regression checks install `requirements-cox.txt`, run `python -m unittest -v`,
`python working_paper.py --check` and `git diff --check`. Optional tests report their missing prerequisites.

## Data contract

Copy the [base](../examples/project_finance_base_case.json) and [scenario](../examples/project_finance_scenarios.json)
files before experimenting. All monetary amounts are **nominal USD million** except USD/MWh.
Fractions are decimal inputs, 0.01 means one percentage point. Flows are annual, stocks are closing balances.
Each row is a separate date. Do not sum closing balances or aggregate the synthetic case into the MDB catalog.

| Inputs | Meaning and period |
|---|---|
| name, kind, currency, unit | Label and fixed synthetic, USD and million markers throughout |
| base_year, valuation_date, cod | Integer start year, January 1 at t0, January 1 after construction. Dates use ISO format |
| construction_years, spend_weights, life | 1–10 full years with nonnegative work shares summing to 1, then 2–80 operating years |
| mw, hours, capacity_factor | Installed MW, annual hours up to 8,784, gross resource utilization before availability and grid losses |
| availability, grid_loss, degradation | Annual uptime and loss fractions applied once, annual gross decline from operating year 2 |
| tariff, escalation, collection | First operating year USD/MWh, annual nominal price growth from year 2, permanently realizable sales fraction |
| om, insurance, other_cost, inflation | Annual O&M, insurance and other fixed expenses at COD prices, nominal growth from year 2 |
| receivable_share, payable_share | Closing claims as fractions of recognized revenue and expenses until liquidation |
| epc, contingency, development | Total engineering, procurement and construction cost plus fully spent contingency, separate upfront development at t0 |
| replacement, replacement_year | Single capital renewal at end of specified operating year before final year |
| salvage, decommission | Final gross disposal proceeds and retirement cash costs |
| debt_share, interest, fee | Fraction of works drawn, nominal annual coupon through maturity, fee on each cash draw |
| tenor, grace, method | Operating years including principal grace, interest still due. Use annuity or equal_principal |
| reserve, equity_limit | Initial cash target retained before dividends and lifetime cap on paid-in equity. Reserve may serve debt |
| dscr_floor, payout | Annual distribution test in multiples, fraction of legally and financially available pool distributed |
| depreciation, depreciation_years | Straight line over specified operating years up to life. No residual book basis |
| tax, loss_treatment | Current corporate tax rate and indefinite carryforward with no refund or deferred tax recognition |
| cost_equity, cost_debt | Fixed annual opportunity costs for illustrative target WACC only |
| project_discount, equity_discount | Fixed annual nominal hurdles on project and actual sponsor flows from inception |

The schema rejects unknown keys, mismatched dates, inconsistent lives, negative costs, invalid fractions and non-finite inputs.
The reference contract permits rates from zero to one, requires a positive works budget and caps the debt share below one.
JSON controls workbook dimensions. Regenerate for a different operating or construction life.

## Calculation conventions

1. **Timing.** t0 is valuation and development. t1 is December 31 of that same year. Cash flows thereafter are at year end.
   Construction cost = development + works + fees + interest during construction (IDC).
   Total funding adds the liquidity reserve. The illustrative cash commitment is fully drawn pro rata to works.
   IDC = coupon × (opening principal + 0.5 × current draw). It increases plant and debt without moving cash.
   Equity funds residual works, development, reserve and fees up to the cap. No interest is charged twice.
2. **Output.** Gross MWh = MW × hours × capacity factor × generation multiplier × (1 − degradation)^(operating year − 1).
   Net MWh = gross × availability × (1 − grid loss). Revenue = net MWh × escalated tariff × collection / 1,000,000.
   Collection is a permanent haircut. Payment lag enters separately through ΔNWC = change in receivables less payables.
   Expenses inflate independently. No production-linked variable costs are assumed.
3. **Plant and tax.** Fixed assets add development, works, fee, IDC and replacement. Depreciation starts at COD,
   replacement depreciation in the following year over remaining life. Retire fully depreciated plant at final close,
   release working capital and recognize salvage less decommissioning in EBIT. EBITDA = revenue − expenses.
   EBT = EBITDA − depreciation + net disposal − operating interest. Tax = rate × max(0, EBT − prior losses).
   Ending losses = max(0, prior losses − EBT). For unlevered tax remove interest and fee/IDC depreciation.
4. **Debt.** Operating interest = scheduled opening debt × coupon. After grace, for balance B, rate r and n payments left,
   scheduled principal = B/n for equal principal or zero rate, otherwise B × r / ((1+r)^n − 1).
   Last payment clears scheduled principal. Actual debt = opening actual debt + draw + IDC − principal paid.
   Scheduled service uses contractual interest and principal even if underpaid.
5. **Payment priority.** Available cash = opening cash + draw + injection + positive CFADS.
   Required cash = construction spending + fee + negative CFADS magnitude + scheduled service.
   Costs precede interest, then principal. Cash is never created to fund a deficit. Unpaid non-debt amounts and interest
   accumulate as claims. Unpaid principal stays in debt. Obligations = claims + actual debt − scheduled debt.
   Reserve erosion raises a warning. A missed call or unpaid cost or payment marks infeasibility permanently.
   Total shortfall = unfunded construction requirement including reserve + new missed service and non-debt costs in operation.
   Cumulative arrears are never added again. Differences below USD 0.01 are treated as roundoff.
6. **After failure.** All later schedules are conditional diagnostics under original production and contractual terms.
   They neither assume consent nor model penalty interest, recovery, acceleration, catch-up service or default accounting.
   Later cash may coexist with arrears. The service test covers current dues only. Project metrics describe the hypothetical
   underlying asset. Sponsor NPV and IRR are withheld. Never treat the conditional series as a funded plan.
7. **Credit.** CFADS = EBITDA + net disposal − cash tax − ΔNWC − replacement.
   DSCR = CFADS / scheduled service. Zero service is missing. The average is arithmetic across service years.
   Negative coverage is retained. Interest cover = EBIT / operating interest if positive interest is due.
   LLCR at the opening of COD = PV of end-year CFADS through contractual maturity at the coupon / COD debt.
   Include grace, exclude the merchant tail. No debt means no LLCR. COD leverage uses capitalized principal and actual equity.
8. **Distribution.** Outside failure, liquidation and lock years, dividend = payout × positive part of the lesser of
   cash after service above reserve and retained earnings including current net income. No interest on trapped cash.
   On solvent liquidation distribute residual cash and retire contributed capital. Earnings absorb any capital loss.
9. **Statements.** Operating cash = EBITDA − cash tax − ΔNWC − interest paid, plus unpaid operating-period costs
   under the simplified post-failure convention. Investing = net disposal − works and development − fee − replacement,
   adjusted for unpaid construction bills. Financing = draws + paid-in equity − actual principal − dividends − liquidation.
   Net cash movement reconciles opening to closing cash. Assets = cash + receivables + net plant.
   Liabilities = payables + actual debt + claims. Book equity = paid-in shares + retained earnings.
   No balancing account is used. Reconciliations run every period in every case.
10. **Returns.** FCFF = EBITDA + net disposal − unlevered tax − ΔNWC − renewal − development and works.
    FCFE before restrictions = CFADS − development and works − fee + draw − scheduled service.
    Actual shareholder flow = dividends + liquidation − injections. Value the latter for sponsor returns.
    NPV = sum of flow at t divided by (1 + hurdle)^t including t0. Operating DCF omits all pre-COD spending.
    Paybacks interpolate the first negative-to-nonnegative cumulative crossing, undiscounted and discounted.
    A later reversal is possible. WACC = (1 − target debt share) × Ke + target debt share × Kd × (1 − tax).
    The target is the works debt share. Actual leverage and use of tax shields vary. The fixed WACC is descriptive.
11. **IRR.** Ignore zero flows when counting sign changes. Require one change starting negative.
    Bisection searches (−99%, 1,000%) for at most 160 steps. Stop on bracket width below 1e−13 or NPV residual
    below 1e−12 times the largest absolute flow. Unavailable roots have a status and null result. Use NPV when
    signs are ambiguous, the bracket fails or convergence fails. Project financial IRR is distinct from social EIRR.

## Scenarios, checks and lineage

Each named shock overlays an unchanged base. `capex` scales works including contingency with proportionate debt capacity,
`price`, `generation` and `expenses` scale their respective levels. `rate_add` adds to the coupon only.
`delay` adds up to five idle carry years with IDC, no additional works, unchanged COD prices and full shifted loan and asset lives.
A delayed case therefore assumes maturity can move at structuring. It gives no permission to defer payment after distress.
The two ascending axes are multipliers. The reference point is 1 × 1. Each pair reruns the entire model.
CSV blanks and JSON nulls preserve unavailable metrics. Check first distress and warnings before ranking cases.

`project_finance.py` owns assumptions, schedules and metrics. `project_finance_report.py` writes a complete new directory
with byte copies of inputs, summary, annual Base ledger, all scenario metrics, long-form grid, both wide matrices,
English memo and SVG. Hashes use raw bytes. The separate UTC run record identifies the manifest, keeping the financial
files deterministic for the same model and interpreter. The published bundle splits inputs into examples, figures into
assets, the memo into docs and tables into dated results. To verify the published files from the root run

```bash
python - <<'PY'
from pathlib import Path
from hashlib import sha256
import json
d = Path("results/2026-12-30")
manifest = d / "project_finance_manifest.json"
assert sha256(manifest.read_bytes()).hexdigest() == json.loads((d/"project_finance_run.json").read_text())["manifest_sha256"]
for name, digest in json.loads(manifest.read_text())["sha256"].items():
    p = next(x/name for x in (d, Path("examples"), Path("assets"), Path("docs")) if (x/name).exists())
    assert sha256(p.read_bytes()).hexdigest() == digest, p
PY
```

The workbook uses one live case. Select a named or grid row in Summary C5. Scenarios lists tariff and cost multiples.
Use the Python matrices for simultaneous comparison. No external workbook links or macros. Blue cells are editable,
green formulas link sheets and black formulas are local. Do not use results if the status flags invalid inputs or checks.
The final spare columns cover delay and may show Ended. Ignore them. Editing Excel does not write back to JSON.
Use the same changes in the JSON to regenerate a traceable study. The generator checks ranges and cycles.
Verification compares recalculated statements, schedules and summary values to Python (absolute tolerance 1e−7,
relative 1e−9), then transfers calculated caches into the original formatted workbook. Native IRR uses Excel's own
solver after a sign guard and may diverge on extreme inputs. Python status is authoritative.
Spreadsheet bytes, formatting metadata and timestamps are excluded from deterministic study hashes.

No DSRA, sculpting, monthly liquidity, variable rates, currency conversion, construction draw-stop logic,
tax jurisdiction analysis or stochastic yield simulation is included. A site-specific investment review would require all
relevant contracts, independent engineering and legal, environmental and financial diligence.
