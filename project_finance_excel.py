"""Optional formula workbook. Recalculate a copy with LibreOffice and verify against Python."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import openpyxl as xl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule
from openpyxl.workbook.properties import CalcProperties

import project_finance as pf

NUM = '#,##0.000;(#,##0.000);"-"'
PCT = '0.00%;(0.00%);0.00%'
RATIO = '0.000"x";(0.000"x");0.000"x"'
INT = '#,##0;(#,##0);0'
BLUE, GREEN, INK, BAND, PALE = "164BC4", "006644", "152D42", "E5EBEF", "EDF5FF"
# Expressions share labels with the annual CSV. An underscore references the prior period.
SCHEDULES = {
    "Timeline": [
        ("t", "Years from valuation", "=COLUMN()-COLUMN($C$5)"),
        ("op", "Operating year index", "={t}-{construction_years}-{delay}"),
        ("active", "In service", "=--AND({op}>0,{op}<={life})"),
        ("final", "Liquidation", "=--({op}={life})"),
        ("phase", "Project phase", '=IF({t}=0,"Initial",IF({op}<=0,"Build",IF({active},"Operate","Ended")))'),
        ("weight", "Construction share", "=IF(AND({t}>0,{t}<={construction_years}),INDEX({weights},{t}),0)")],
    "Construction": [
        ("scope", "Works budget", "=({epc}+{contingency})*{capex_factor}"),
        ("capex", "Development and works", "=IF({t}=0,{development},{scope}*{weight})"),
        ("draw", "Senior cash draw", "={scope}*{weight}*{debt_share}"),
        ("fee_paid", "Origination fee", "={draw}*{fee}"),
        ("idc", "Capitalized interest", "=IF({op}<=0,({prior_schedule}+{draw}/2)*{coupon},0)"),
        ("equity_required", "Equity call", "={capex}+{fee_paid}-{draw}+IF({t}=0,{reserve},0)"),
        ("injection", "Equity funded", "=MIN({equity_required},MAX(0,{equity_limit}-{_paid_in}))"),
        ("paid_in", "Cumulative equity", "={_paid_in}+{injection}"),
        ("cost_to_date", "Total construction cost", "={_cost_to_date}+{capex}+{fee_paid}+{idc}")],
    "Operations": [
        ("gross_mwh", "Gross output (MWh)", "=IF({active},{mw}*{hours}*{capacity_factor}*{generation}*(1-{degradation})^({op}-1),0)"),
        ("net_mwh", "Net sales (MWh)", "={gross_mwh}*{availability}*(1-{grid_loss})"),
        ("price_mwh", "Tariff (USD/MWh)", "=IF({active},{tariff}*{price}*(1+{escalation})^({op}-1),0)"),
        ("revenue", "Net revenue", "={net_mwh}*{price_mwh}*{collection}/1000000"),
        ("inflator", "Operating cost factor", "=IF({active},{expenses}*(1+{inflation})^({op}-1),0)"),
        ("om_cost", "Operations and maintenance", "={om}*{inflator}"),
        ("insurance_cost", "Insurance", "={insurance}*{inflator}"),
        ("other", "Other costs", "={other_cost}*{inflator}"),
        ("opex", "Total operating expenses", "=SUM({om_cost}:{other})"),
        ("ebitda", "EBITDA", "={revenue}-{opex}")],
    "Assets": [
        ("renewal", "Replacement expenditure", "=IF({op}={replacement_year},{replacement},0)"),
        ("additions", "Asset additions", "={capex}+{fee_paid}+{idc}+{renewal}"),
        ("disposal", "Gross assets retired", "=IF({final},{_gross_plant}+{additions},0)"),
        ("gross_plant", "Closing gross plant", "={_gross_plant}+{additions}-{disposal}"),
        ("dep_factor", "Initial depreciation factor", "=IF(AND({active},{op}<={depreciation_years}),1/{depreciation_years},0)"),
        ("renewal_dep", "Replacement depreciation", "=IF(AND({active},{op}>{replacement_year}),{replacement}/({life}-{replacement_year}),0)"),
        ("depreciation", "Total depreciation", "={cost_to_date}*{dep_factor}+{renewal_dep}"),
        ("unlev_dep", "Unlevered depreciation", "=({scope}+{development})*{dep_factor}+{renewal_dep}"),
        ("accumulated_depreciation", "Accumulated depreciation", "=IF({final},0,{_accumulated_depreciation}+{depreciation})"),
        ("net_plant", "Net plant", "={gross_plant}-{accumulated_depreciation}"),
        ("exit_net", "Net disposal proceeds", "=IF({final},{salvage}-{decommission},0)")],
    "Working Capital": [
        ("receivables", "Trade receivables", "=IF({final},0,{revenue}*{receivable_share})"),
        ("payables", "Trade payables", "=IF({final},0,{opex}*{payable_share})"),
        ("nwc", "Net operating capital", "={receivables}-{payables}"),
        ("delta_nwc", "Increase in operating capital", "={nwc}-{_nwc}")],
    "Debt": [
        ("coupon", "Loan rate", "={interest_rate}+{rate_add}"),
        ("prior_schedule", "Opening scheduled principal", "={_scheduled_balance}"),
        ("term", "Payments remaining", "=MAX(0,{tenor}-{op}+1)"),
        ("interest", "Interest accrued in operations", "={active}*{prior_schedule}*{coupon}"),
        ("principal_due", "Scheduled principal", '=IF(OR({op}<={grace},{term}=0),0,IF({term}=1,{prior_schedule},IF(OR({method}="equal_principal",{coupon}=0),{prior_schedule}/{term},-PMT({coupon},{term},{prior_schedule})-{interest})))'),
        ("service", "Scheduled service", "={principal_due}+{interest}"),
        ("scheduled_balance", "Scheduled closing principal", "={prior_schedule}+{draw}+{idc}-{principal_due}"),
        ("opening_debt", "Opening outstanding debt", "={_debt}"),
        ("interest_paid", "Interest paid", "=MIN({interest},MAX(0,{available}))"),
        ("principal_paid", "Principal paid", "=MIN({principal_due},MAX(0,{available}-{interest_paid}))"),
        ("actual_service", "Feasible payment", "={interest_paid}+{principal_paid}"),
        ("service_shortfall", "Service shortfall", "=IF({service}-{actual_service}>={tol},{service}-{actual_service},0)"),
        ("debt", "Closing outstanding debt", "={opening_debt}+{draw}+{idc}-{principal_paid}")],
    "Tax": [
        ("loss_cf", "Tax losses carried forward", "=MAX(0,{_loss_cf}-{ebt})"),
        ("tax", "Cash income tax", "=MAX(0,{ebt}-{_loss_cf})*{tax_rate}"),
        ("unlev_income", "Unlevered taxable earnings", "={ebitda}-{unlev_dep}+{exit_net}"),
        ("unlevered_loss", "Unlevered losses", "=MAX(0,{_unlevered_loss}-{unlev_income})"),
        ("unlevered_tax", "Unlevered tax", "=MAX(0,{unlev_income}-{_unlevered_loss})*{tax_rate}")],
    "Income": [
        ("sales", "Revenue", "={revenue}"), ("costs", "Operating expenses", "=-{opex}"),
        ("operating_profit", "EBITDA", "=SUM({sales}:{costs})"),
        ("da", "Depreciation", "=-{depreciation}"), ("exit", "Net disposal", "={exit_net}"),
        ("ebit", "EBIT", "=SUM({operating_profit}:{exit})"),
        ("finance", "Interest expense", "=-{interest}"), ("ebt", "Profit before tax", "=SUM({ebit}:{finance})"),
        ("income_tax", "Income tax", "=-{tax}"), ("net_income", "Net income", "=SUM({ebt}:{income_tax})")],
    "Cash Flow": [
        ("opening_cash", "Opening cash", "={_cash}"),
        ("available", "Before service and arrears", "={opening_cash}+{cfads}+{draw}+{injection}-{capex}-{fee_paid}"),
        ("unpaid_cost", "Unpaid non-debt obligations", "=IF(-{available}>={tol},-{available},0)"),
        ("before", "Cash after feasible service", "={available}+{unpaid_cost}-{actual_service}"),
        ("distressed", "Infeasible from first failure", "=--OR({_distressed}=1,{unpaid_cost}+{service_shortfall}>={tol},{equity_required}-{injection}>={tol})"),
        ("dividend", "Profit distribution", "=IF(OR({breach},{distressed},{final},NOT({active})),0,MAX(0,MIN({before}-{reserve},{_retained}+{net_income}))*{payout})"),
        ("liquidation", "Residual to investors", "=IF(AND({final},NOT({distressed})),{before},0)"),
        ("cfo", "Operating cash flow", "={ebitda}-{tax}-{delta_nwc}-{interest_paid}+{unpaid_cost}*{active}"),
        ("cfi", "Investing cash flow", "=-{capex}-{fee_paid}-{renewal}+{exit_net}+IF({active},0,{unpaid_cost})"),
        ("cff", "Financing cash flow", "={draw}+{injection}-{principal_paid}-{dividend}-{liquidation}"),
        ("cash_change", "Net change in cash", "=SUM({cfo}:{cff})"),
        ("cash", "Closing cash", "={opening_cash}+{cash_change}"),
        ("gap", "Funding shortfall", "=IF({op}<=0,{equity_required}-{injection},{unpaid_cost}+{service_shortfall})")],
    "Balance": [
        ("cash_asset", "Cash and equivalents", "={cash}"), ("wc_asset", "Receivables", "={receivables}"),
        ("ppe", "Gross property and equipment", "={gross_plant}"), ("contra", "Accumulated depreciation", "=-{accumulated_depreciation}"),
        ("assets", "Total assets", "=SUM({cash_asset}:{contra})"),
        ("wc_liability", "Payables", "={payables}"), ("loan", "Outstanding principal", "={debt}"),
        ("claims", "Unpaid interest and invoices", "={_claims}+{unpaid_cost}+{interest}-{interest_paid}"),
        ("liabilities", "Total liabilities", "=SUM({wc_liability}:{claims})"),
        ("capital_return", "Capital retired", "=IF(AND({final},NOT({distressed})),{_share_capital},0)"),
        ("share_capital", "Share capital", "={_share_capital}+{injection}-{capital_return}"),
        ("retained", "Retained earnings", "={_retained}+{net_income}-{dividend}-{liquidation}+{capital_return}"),
        ("book_equity", "Total equity", "=SUM({share_capital}:{retained})")],
    "Credit": [
        ("cfads", "Cash available for service", "={ebitda}+{exit_net}-{tax}-{delta_nwc}-{renewal}"),
        ("dscr", "DSCR", '=IF({service}>0,{cfads}/{service},"n.a.")'),
        ("interest_cover", "EBIT / interest", '=IF({interest}>0,{ebit}/{interest},"n.a.")'),
        ("breach", "Below DSCR floor", "=--AND({service}>0,{dscr}<{dscr_floor})"),
        ("loan_pv", "Loan-life CFADS at COD", "=IF(AND({active},{op}<={tenor}),{cfads}/(1+{coupon})^{op},0)"),
        ("reserve_gap", "Cash below target", "=IF(OR({final},{op}>{life}),0,MAX(0,{reserve}-{before}))")],
    "Returns": [
        ("fcff", "Project FCFF", "={ebitda}+{exit_net}-{unlevered_tax}-{delta_nwc}-{renewal}-{capex}"),
        ("fcfe", "Before distribution limits", "={cfads}-{capex}-{fee_paid}+{draw}-{service}"),
        ("sponsor_cf", "Sponsor cash flow", "={dividend}+{liquidation}-{injection}"),
        ("project_pv", "PV of project flow", "={fcff}/(1+{project_discount})^{t}"),
        ("sponsor_pv", "PV of sponsor flow", "={sponsor_cf}/(1+{equity_discount})^{t}"),
        ("operation_pv", "PV of operating FCFF", "={active}*{project_pv}"),
        ("p_sign", "Last nonzero FCFF sign", "=IF({fcff}=0,{_p_sign},SIGN({fcff}))"),
        ("e_sign", "Last nonzero investor sign", "=IF({sponsor_cf}=0,{_e_sign},SIGN({sponsor_cf}))"),
        ("p_turn", "FCFF sign change", "=--({_p_sign}*{p_sign}<0)"),
        ("e_turn", "Investor sign change", "=--({_e_sign}*{e_sign}<0)")],
    "Liquidity": [
        ("required_cash", "Required cash", "={capex}+{fee_paid}+{service}+MAX(0,-{cfads})"),
        ("available_cash", "Available cash", "={opening_cash}+{draw}+{injection}+MAX(0,{cfads})"),
        ("available_for_service", "Feasible before service", "=MAX(0,{available})"),
        ("obligations", "Unsettled obligations", "={claims}+{debt}-{scheduled_balance}")],
    "Checks": [
        ("balance_check", "Assets less claims and equity", "={assets}-{liabilities}-{book_equity}"),
        ("cash_check", "Cash after distributions", "={cash}-{before}+{dividend}+{liquidation}"),
        ("debt_check", "Debt roll-forward", "={debt}-{opening_debt}-{draw}-{idc}+{principal_paid}"),
        ("fund_check", "Construction sources less uses", "=IF({op}<=0,{draw}+{injection}+{unpaid_cost}-{capex}-{fee_paid}-{cash_change},0)"),
        ("earn_check", "Retained earnings bridge", "={retained}-{_retained}-{net_income}+{dividend}+{liquidation}-{capital_return}"),
        ("cfo_check", "Indirect operating cash bridge", "={cfo}-{net_income}-{depreciation}+{exit_net}+{delta_nwc}-{interest}+{interest_paid}-{active}*{unpaid_cost}")]
}

REFS = {k: (tab, i) for tab, rows in SCHEDULES.items() for i, (k, _, _) in enumerate(rows, 6)}
ALIASES = dict(price_mwh="tariff", fee_paid="fee", om_cost="om", insurance_cost="insurance",
               other="other_cost", renewal="replacement")
METRICS = {
    "project_cost": "MAX({cost_to_date})", "funding_requirement": "C8+{reserve}",
    "equity": "SUM({injection})", "debt_drawn": "SUM({draw})", "idc": "SUM({idc})",
    "peak_debt": "MAX({debt})", "debt_to_capital": 'IFERROR(C13/(C10+C13),"n.a.")',
    "project_npv": "SUM({project_pv})", "operating_dcf": "SUM({operation_pv})",
    "project_irr": 'IF(AND(SUM({p_turn})=1,MIN({fcff})<0),IFERROR(IRR({fcff}),"n.a."),"n.a.")',
    "equity_npv": 'IF(MAX({distressed}),"n.a.",SUM({sponsor_pv}))',
    "equity_irr": 'IF(AND(SUM({e_turn})=1,MAX({distressed})=0,MIN({sponsor_cf})<0),IFERROR(IRR({sponsor_cf}),"n.a."),"n.a.")',
    "wacc": "(1-{debt_share})*{cost_equity}+{debt_share}*{cost_debt}*(1-{tax_rate})",
    "min_dscr": 'IF(COUNT({dscr}),MIN({dscr}),"n.a.")',
    "average_dscr": 'IFERROR(AVERAGE({dscr}),"n.a.")',
    "llcr": 'IF(C13>0,SUM({loan_pv})/C13,"n.a.")',
    "scheduled_service": "SUM({service})", "actual_service": "SUM({actual_service})",
    "shortfall": "SUM({gap})", "breach_years": "SUM({breach})",
    "first_failure": 'IFERROR(MATCH(1,{distressed},0)+{base_year}-2+INDEX({distressed},1,1),"none")',
    "cod_year": "{base_year}+{construction_years}+{delay}",
    "maturity_year": 'IF(C13>0,C29+{tenor}-1,"n.a.")',
    "reserve_warning": "IF(MAX({reserve_gap})>{tol},MAX({reserve_gap}),0)",
}
RATIOS = ("min_dscr", "average_dscr", "llcr", "dscr", "interest_cover", "dscr_floor")
PERCENTS = ("project_irr", "equity_irr", "wacc", "debt_to_capital", "coupon", "weight", "dep_factor")
COUNTS = ("t", "op", "active", "final", "term", "breach", "distressed", "breach_years",
          "first_failure", "cod_year", "maturity_year", "p_sign", "e_sign", "p_turn", "e_turn")


def put(ws, row, column, value, fmt=None, *, edit=False, band=False):
    cell = ws.cell(row, column, value)
    if edit and isinstance(value, str):
        cell.data_type = "s"
    cross = cell.data_type == "f" and "!" in value
    cell.font = Font(name="Calibri", size=14 if row == 2 else 10, bold=band or row == 2,
                     color=BLUE if edit else GREEN if cross else "000000" if fmt else INK)
    if fmt:
        cell.number_format = fmt
    if band or edit:
        cell.fill = PatternFill("solid", fgColor=PALE if edit else BAND)
    if row == 2 or band:
        cell.border = Border(bottom=Side(style="thin", color="97ACB9"))
    cell.alignment = Alignment(vertical="center", horizontal="right" if fmt else "left")
    return cell


def controls(book, c, scenarios, grid, max_delay):
    summary, ws, cases = book["Summary"], book["Assumptions"], book["Scenarios"]
    put(summary, 5, 2, "Select case", band=True)
    put(summary, 5, 3, "Base", edit=True)
    names = dict(scenarios["cases"])
    for i, row in enumerate(grid, 1):
        names[f"Grid {i:02d}"] = {k: row[k] for k in ("price", "capex")}
    for j, key in enumerate(["Case", "Works ×", "Tariff ×", "Output ×", "Costs ×", "Rate Δ", "Delay (yr)"], 2):
        put(cases, 5, j, key, band=True)
    for i, (name, shock) in enumerate(names.items(), 6):
        put(cases, i, 2, name).data_type = "s"
        for j, val in enumerate({**pf.SHOCKS, **shock}.values(), 3):
            put(cases, i, j, val, INT if j == 8 else PCT if j == 7 else RATIO, edit=True)
    end = len(names)+5
    book.defined_names.add(xl.workbook.defined_name.DefinedName("CaseList", attr_text=f"Scenarios!$B$6:$B${end}"))
    dv = DataValidation(type="list", formula1="CaseList", showErrorMessage=True)
    summary.add_data_validation(dv)
    dv.add("C5")
    ws.column_dimensions["D"].width = 34
    for j, title in enumerate(("Driver", "Value", "Unit / convention"), 2):
        put(ws, 5, j, title, band=True)
    refs, guards = {}, []
    inputs = [k for k in c if k in pf.INTS+pf.POSITIVE+pf.FRACTIONS+pf.OTHER+["method"]]
    for i, k in enumerate(inputs, 6):
        ref = f"C{i}"
        key = {"interest": "interest_rate", "tax": "tax_rate"}.get(k, k)
        refs[key] = f"Assumptions!$C${i}"
        structural = k in ("construction_years", "life")
        pct = k in pf.FRACTIONS
        unit = {"mw": "MW", "hours": "hours / year", "tariff": "USD / MWh", "dscr_floor": "× illustrative",
                "method": "annuity or equal_principal", "base_year": "calendar year"}.get(
                    k, "years" if k in pf.INTS else "fraction" if pct else "USD million")
        put(ws, i, 2, k.replace("_", " ").capitalize())
        put(ws, i, 3, c[k], PCT if pct else "0" if k in pf.INTS else NUM if k != "method" else None,
            edit=not structural)
        put(ws, i, 4, unit + (" • resize via JSON" if structural else ""))
        if k == "method":
            guards.append(f'OR({ref}="annuity",{ref}="equal_principal")')
        else:
            guards.extend([f"ISNUMBER({ref})", f"{ref}>=0"])
        if structural:
            guards.append(f"{ref}={c[k]}")
        if pct:
            guards.append(f"{ref}<=1")
        if k in pf.INTS:
            guards.append(f"INT({ref})={ref}")
        if k in pf.POSITIVE:
            guards.append(f"{ref}>0")
    start = len(inputs)+6
    for i, weight in enumerate(c["spend_weights"], start):
        put(ws, i, 2, f"Spend in year {i-start+1}")
        put(ws, i, 3, weight, PCT, edit=True)
    last = start+c["construction_years"]-1
    refs["weights"] = f"Assumptions!$C${start}:$C${last}"
    put(ws, last+1, 2, "Selected stress", band=True)
    put(ws, last+1, 3, "=Summary!C5", band=True)
    for j, k in enumerate(pf.SHOCKS, 3):
        i = last+j-1
        refs["capex_factor" if k == "capex" else k] = f"Assumptions!$C${i}"
        put(ws, i, 2, k.replace("_", " ").capitalize())
        address = f"INDEX(Scenarios!{col(j)}6:{col(j)}{end},MATCH(Summary!C5,Scenarios!B6:B{end},0))"
        put(ws, i, 3, "="+address, INT if j == 8 else PCT if j == 7 else RATIO)
        guards.extend([f"ISNUMBER({address})", f"NOT(ISBLANK({address}))", f"C{i}>=0"])
    refs["tol"] = f"Assumptions!$C${i+1}"
    put(ws, i+1, 2, "Tolerance (USD m)")
    put(ws, i+1, 3, pf.TOL, "0.0E+00")
    guards += ["{base_year}>=1901", "{base_year}<=9800", "{hours}<=8784", "{debt_share}<1", "{tol}=1E-8",
               "{grace}<{tenor}", "{tenor}<={life}", "{replacement_year}>=1",
               "{replacement_year}<{life}", "{depreciation_years}>=1", "{depreciation_years}<={life}",
               "{interest_rate}+{rate_add}<=1", "{capacity_factor}*{generation}<=1", "{capex_factor}>0",
               "{delay}=INT({delay})", "{delay}<="+str(max_delay), "MIN({weights})>=0",
               "ABS(SUM({weights})-1)<1E-12", "COUNT({weights})={construction_years}"]
    refs["valid"] = f"Assumptions!$C${i+2}"
    for group, start in enumerate(range(0, len(guards), 12), i+3):
        put(ws, group, 2, f"Validation group {group-i-2}")
        put(ws, group, 3, ("=IFERROR(AND("+",".join(guards[start:start+12])+"),FALSE)").format(**refs))
    put(ws, i+2, 2, "Input guards", band=True)
    put(ws, i+2, 3, f"=AND(C{i+3}:C{group})", band=True)
    return refs


def workbook(c, scenarios):
    grid = pf.study(c, scenarios)[2]
    book = xl.Workbook()
    book.remove(book.active)
    book.calculation = CalcProperties(calcMode="auto", fullCalcOnLoad=True, iterate=False)
    delay = max(1, max(x.get("delay", 0) for x in scenarios["cases"].values()))
    last = 3+c["construction_years"]+c["life"]+delay
    for name in ["Summary", "Guide", "Assumptions", "Scenarios", *SCHEDULES]:
        ws = book.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.sheet_view.zoomScale = 85
        ws.freeze_panes = "C6"
        ws.sheet_format.defaultRowHeight = 15
        ws.row_dimensions[2].height = 24
        ws.column_dimensions["A"].width = 2
        ws.column_dimensions["B"].width = 36
        for j in range(3, last+1):
            ws.column_dimensions[col(j)].width = 16
        if name not in SCHEDULES:
            ws.column_dimensions["C"].width = 24
        ws.sheet_properties.tabColor = BLUE if name in ("Assumptions", "Scenarios") else GREEN if name in ("Summary", "Checks") else INK
        put(ws, 2, 2, "Solar SPV    /    "+name)
        put(ws, 3, 2, "Synthetic   •   Nominal USD million unless labeled   /   Year-end flows after t0")
    refs = controls(book, c, scenarios, grid, delay)
    guide = book["Guide"]
    for i, (label, description) in enumerate([
        ("Independent research", "Synthetic assumptions only. No actual MDB investment, credit approval or advice."),
        ("01   Select", "Summary C5 drives every schedule. Blue cells are inputs, green formulas link sheets."),
        ("02   Edit", "Edit Assumptions and Scenarios. Regenerate for structural lengths. Spend shares must total 100%."),
        ("03   Test", f"Grid cases run one tariff / cost pair at a time. Delay range 0–{delay} years. See CSV for both full matrices."),
        ("04   Reconcile", "Review Checks, annual unpaid amounts and Credit. A breach locks dividends even if service is paid."),
        ("05   Interpret", "Infeasible means conditional thereafter. No cure. No sponsor valuation. DSCR floor is illustrative only."),
        ("06   Verify", "IRR uses native solver for conventional flows. Confirm root and payback in Python. n.a. means unavailable."),
        ("07   Timing", "t0 is January 1. Next column is December 31. Ignore periods marked Ended. Zero money displays as a dash."),
        ("08   Basis", "Straight-line depreciation. Loss carryforward. CFADS after replacement. See docs/project_finance.md.")
    ], 5):
        put(guide, i, 2, label, band=True)
        put(guide, i, 3, description)
        guide.row_dimensions[i].height = 24
    ranges = {key: f"'{tab}'!C{r}:{col(last)}{r}" for key, (tab, r) in REFS.items()}
    summary = book["Summary"]
    put(summary, 7, 2, "Valuation and credit", band=True)
    put(summary, 7, 3, "Selected case", band=True)
    for i, (k, expr) in enumerate(METRICS.items(), 8):
        put(summary, i, 2, " ".join(word.upper() if word in {"irr","npv","idc","dscr","llcr","wacc","dcf","cod"} else word.title() for word in k.split("_")))
        put(summary, i, 3, "="+expr.format(**refs, **ranges),
            PCT if k in PERCENTS else RATIO if k in RATIOS else "0" if k in COUNTS else NUM, band=i in (15, 18, 21, 26))
    checks = f"'Checks'!C6:{col(last)}11"
    put(summary, 6, 2, "Model status", band=True)
    put(summary, 6, 3, ('=IFERROR(IF(NOT({valid}),"INVALID INPUT",IF(MAX(MAX('+checks+'),-MIN('+checks+
                        '))>{tol},"CHECK ERROR",IF(MAX({distressed}),"INFEASIBLE",IF(C27,"DSCR LOCK","OK")))),"CHECK INPUT")').format(**refs, **ranges), band=True)
    red = PatternFill("solid", fgColor="FDE0D7")
    summary.conditional_formatting.add("C6", CellIsRule(operator="notEqual", formula=['"OK"'], fill=red))
    for i, msg in enumerate(["Illustrative thresholds only. See Guide before editing.",
                             "Peak debt includes capitalized interest. COD = 1 January.",
                             "IRRs use year-end flows. WACC uses target works leverage.",
                             "Annual claims survive missed payments. Review all gap years."], 33):
        put(summary, i, 2, msg)
    for tab, lines in SCHEDULES.items():
        ws = book[tab]
        put(ws, 5, 2, "Period end  /  valuation", band=True)
        for j in range(3, last+1):
            def resolve(match):
                token = match[1]
                if token in refs:
                    return refs[token]
                offset = int(token.startswith("_"))
                if j-offset < 3:
                    return "0"
                other, row = REFS[token.lstrip("_")]
                return ("" if tab == other else f"'{other}'!") + f"{col(j-offset)}${row}"

            date = "=DATE({base_year},1,1)" if j == 3 else f"=DATE({{base_year}}+{j-4},12,31)"
            put(ws, 5, j, date.format(**refs), "dd mmm yyyy", band=True)
            for i, (key, title, expr) in enumerate(lines, 6):
                strong = key in ("net_income", "assets", "liabilities", "book_equity", "cash", "ebitda", "debt", "service", "dscr", "fcff", "sponsor_cf", "net_plant", "delta_nwc", "tax", "cost_to_date")
                if j == 3:
                    put(ws, i, 2, title, band=strong)
                fmt = RATIO if key in RATIOS else PCT if key in PERCENTS else "0" if key in COUNTS else NUM
                put(ws, i, j, re.sub(r"{(\w+)}", resolve, expr), fmt, band=strong)
            if tab == "Credit":
                ws.conditional_formatting.add(f"{col(j)}9", CellIsRule(operator="equal", formula=["1"], fill=red))
    return book


def inspect(book):
    """Resolve direct ranges (including cross-sheet ranges) and reject dependency cycles."""
    from graphlib import TopologicalSorter
    graph = TopologicalSorter()
    count = 0
    pf.require(not book._external_links, "External workbooks are forbidden")
    for ws in book:
        for row in ws:
            for cell in row:
                if cell.data_type != "f":
                    continue
                count += 1
                for token in xl.formula.Tokenizer(cell.value).items:
                    pf.require(token.subtype != "ERROR", f"Broken formula {cell.value}")
                    if token.subtype != "RANGE":
                        continue
                    sheet, _, area = token.value.rpartition("!")
                    target = book[sheet.strip("'")] if sheet else ws
                    left, top, right, bottom = xl.utils.range_boundaries(area)
                    for cells in target.iter_rows(min_row=top, max_row=bottom, min_col=left, max_col=right):
                        for dep in cells:
                            pf.require(dep.value is not None, f"Empty reference {token.value}")
                            graph.add(cell, dep)
    tuple(graph.static_order())
    return count


def reconcile(calc, c, shock):
    import math
    rows, m = pf.model(c, shock)
    expected = "INFEASIBLE" if m["first_distress"] else "DSCR LOCK" if m["breaches"] else "OK"
    pf.require(calc["Summary"]["C6"].value == expected, "Unexpected model check status")
    for ws in calc:
        for row in ws:
            for cell in row:
                pf.require(cell.data_type != "e", f"Formula error {ws.title}!{cell.coordinate}")
    m.update(breach_years=len(m["breaches"]), cod_year=int(m["cod"][:4]),
             maturity_year=int(m["maturity"][:4]) if m["maturity"] else None,
             first_failure=int(m["first_distress"][:4]) if m["first_distress"] else "none",
             reserve_warning=max(r["reserve_gap"] for r in rows))

    def compare(cell, value):
        actual = cell.value
        ok = (math.isclose(actual, value, abs_tol=1e-7, rel_tol=1e-9)
              if isinstance(actual, (float, int)) and isinstance(value, (float, int))
              else actual == ("n.a." if value is None else value))
        pf.require(ok, f"{cell.parent.title}!{cell.coordinate} got {actual}, expected {value}")

    for i, key in enumerate(METRICS, 8):
        compare(calc["Summary"].cell(i, 3), m[key])
    for j, row in enumerate(rows, 3):
        for key, (tab, i) in REFS.items():
            field = ALIASES.get(key, key)
            if tab == "Checks":
                compare(calc[tab].cell(i, j), 0)
            elif field in row and field != "phase":
                compare(calc[tab].cell(i, j), row[field])


def cache(source, calculated, output):
    """Keep native styles and validations. Copy only independently computed formula values."""
    from xml.etree import ElementTree as et
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with ZipFile(source) as original, ZipFile(output, "w") as result:
        for info in original.infolist():
            data = original.read(info)
            match = re.fullmatch(r"xl/worksheets/sheet(\d+).xml", info.filename)
            if match:
                ws = calculated.worksheets[int(match[1])-1]
                tree = et.fromstring(data)
                for cell in tree.iter(ns+"c"):
                    if cell.find(ns+"f") is None:
                        continue
                    value = ws[cell.get("r")].value
                    pf.require(value is not None, "Missing calculated result")
                    if isinstance(value, str):
                        cell.set("t", "str")
                    elif isinstance(value, bool):
                        cell.set("t", "b")
                        value = int(value)
                    elif hasattr(value, "year"):
                        value = xl.utils.datetime.to_excel(value)
                    cell.find(ns+"v").text = str(value)
                data = et.tostring(tree)
            result.writestr(info, data)


def recalculate(files, dest):
    dest.mkdir()
    proc = subprocess.run(["soffice", "-env:UserInstallation="+(dest/"profile").resolve().as_uri(),
                           "--headless", "--convert-to", "xlsx", "--outdir", str(dest), *files],
                          capture_output=True, text=True, timeout=180*len(files))
    pf.require(proc.returncode == 0 and all((dest/f.name).exists() for f in files),
               "LibreOffice could not recalculate: "+proc.stderr[-500:])


def generate(c, scenarios, output, verify=False):
    pf.require(not output.exists() and output.suffix.lower() == ".xlsx", "Use a new .xlsx path")
    book = workbook(c, scenarios)
    print(f"{inspect(book)} formulas checked")
    with TemporaryDirectory() as directory:
        path = Path(directory)
        source = path/"model.xlsx"
        book.save(source)
        if verify:
            dest = path/"recalc"
            recalculate([source], dest)
            calc = xl.load_workbook(dest/source.name, data_only=True)
            reconcile(calc, c, {})
            cache(source, calc, path/"verified.xlsx")
            source = path/"verified.xlsx"
            reconcile(xl.load_workbook(source, data_only=True), c, {})
            inspect(xl.load_workbook(source))
            print("Base recalculated and checked against Python")
        output.parent.mkdir(exist_ok=True, parents=True)
        with source.open("rb") as src, output.open("xb") as target:
            shutil.copyfileobj(src, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=pf.BASE)
    parser.add_argument("--scenarios", type=Path, default=pf.CASES)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true", help="Recalculate Base using local soffice")
    args = parser.parse_args()
    try:
        generate(pf.load(args.config), pf.load(args.scenarios), args.output, args.verify)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
