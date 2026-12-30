"""Deterministic study, scenario diagnostics, dashboard and investment memo."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

import project_finance as pf


def fmt(x, spec=".3f"):
    return "n.a." if x is None else format(x, spec)


def dashboard(c, s, annual, cases, grid):
    """Generate a self-contained SVG, retaining unrounded observations for audit."""
    out = []
    add = out.append
    teal, navy, red = "#00776a", "#173b5f", "#b14125"
    height = 1120+len(cases)*26
    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" width="1200" height="{height}" '
        'role="img" aria-labelledby="title"><title id="title">Synthetic solar SPV investment dashboard</title>'
        '<rect width="100%" height="100%" fill="#eef3f6"/><g font-family="DejaVu Sans, sans-serif">')

    def label(x, y, msg, size=14, color=navy, anchor="start", weight=400):
        add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(msg))}</text>')

    def panel(x, y, title, w=562, h=300):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="white"/>')
        label(x+20, y+32, title, 18, weight=700)

    def line(x, y, x2, y2, color="#cedae2", width=1):
        add(f'<path d="M{x},{y} L{x2},{y2}" stroke="{color}" stroke-width="{width}"/>')

    label(30, 43, f'{c["mw"]} MW   /   Solar project finance', 30, weight=700)
    label(30, 73, "SYNTHETIC STUDY     •     Annual nominal USD million unless specified     •     t0 = "+c["valuation_date"])
    for index, (title, keys) in enumerate([
            ("Operating performance", [("revenue", "Revenue"), ("ebitda", "EBITDA")]),
            ("Investment cash flows", [("fcff", "Project FCFF"), ("sponsor_cf", "Sponsor")]),
            ("Debt profile", [("debt", "Closing principal"), ("service", "Scheduled service")]),
            ("Debt service coverage  /  ×", [("dscr", "DSCR"), ("floor", "Illustrative floor")])]):
        x, y = 28+(index % 2)*582, 98+(index//2)*318
        panel(x, y, title)
        data = [[c["dscr_floor"] if k == "floor" else r[k] for r in annual] for k, _ in keys]
        numbers = [0]+[n for series in data for n in series if n is not None]
        low, high = min(numbers), max(numbers)
        if low == high:
            high = 1

        def px(i):
            return x+76+450*i/(len(annual)-1)

        def py(v):
            return y+253-166*(v-low)/(high-low)

        for i in range(5):
            v = low+(high-low)*i/4
            line(px(0), py(v), px(len(annual)-1), py(v))
            label(x+66, py(v)+5, f"{v:.2f}", 12, anchor="end")
        line(px(0), py(0), px(len(annual)-1), py(0), "#8193a0")
        for i in sorted({round(j*(len(annual)-1)/5) for j in range(6)}):
            label(px(i), y+279, annual[i]["date"][:4] if i else "t0", 13, anchor="middle")
        for j, (k, name) in enumerate(keys):
            color = red if k == "floor" else [teal, navy][j]
            label(x+24+j*215, y+59, "━  "+name, 14, color)
            previous = None
            for i, v in enumerate(data[j]):
                if v is None:
                    previous = None
                    continue
                if previous is not None:
                    line(px(i-1), py(previous), px(i), py(v), color, 2.4)
                add(f'<circle data-key="{k}" data-t="{i}" data-value="{v}" cx="{px(i)}" cy="{py(v)}" '
                    f'r="2.6" fill="{color}"/>')
                previous = v
    panel(28, 735, "Scenario comparison    /    Project NPV (USD m)", 1144, 64+26*len(cases))
    label(930, 767, "Min DSCR", anchor="end")
    label(1142, 767, "First failure", anchor="end")
    scale = 220 / (max(abs(m["project_npv"]) for m in cases.values()) or 1)
    for i, (name, m) in enumerate(cases.items()):
        y = 795+26*i
        v = m["project_npv"]
        label(48, y, name, 13)
        add(f'<rect x="{min(530,530+v*scale)}" y="{y-11}" width="{abs(v)*scale}" height="12" '
            f'fill="{teal if v>=0 else red}" data-key="project_npv" data-value="{v}"/>')
        label(530+v*scale+(7 if v>=0 else -7), y, fmt(v, ".2f"), 13, anchor="start" if v>=0 else "end")
        label(930, y, fmt(m["min_dscr"]), anchor="end")
        label(1142, y, m["first_distress"] or "—", anchor="end")
    line(530, 777, 530, y+5, navy)
    for i, (key, title) in enumerate([("project_npv", "Project NPV  /  USD m"), ("min_dscr", "Minimum DSCR  /  ×")]):
        x, top = 28+i*582, height-306
        panel(x, top, title, h=282)
        label(x+20, top+57, "Rows  ·  tariff      Columns  ·  works cost      *  funding failure", 13)
        dx, dy = 452/len(s["capex_axis"]), 176/len(s["price_axis"])
        for j, col in enumerate(s["capex_axis"]):
            label(x+88+(j+.5)*dx, top+83, f"{col:.0%}", 12, anchor="middle")
        for j, price in enumerate(s["price_axis"]):
            label(x+75, top+93+(j+.5)*dy+4, f"{price:.0%}", 12, anchor="end")
        for n, r in enumerate(grid):
            row, col = divmod(n, len(s["capex_axis"]))
            left, up = x+88+dx*col, top+93+dy*row
            v = r[key]
            good = 0 if not i else c["dscr_floor"]
            bg = "#ebeff3" if v is None else "#a6dfd1" if v >= good else "#ffd8ca"
            add(f'<rect data-key="grid_{key}" data-value="{v}" x="{left}" y="{up}" '
                f'width="{dx-2}" height="{dy-2}" fill="{bg}"/>')
            label(left+dx/2, up+dy/2+4, fmt(v, ".2f")+("*" if r["first_distress"] else ""),
                  13 if dx >= 75 else 9, anchor="middle")
    return "\n".join(out+["</g></svg>\n"])


def memo(c, s, annual, cases, grid):
    m = cases["Base"]
    op = [r for r in annual if r["phase"] == "operation"]
    first = op[0]
    minimum = min((r for r in op if r["dscr"] is not None), key=lambda r: r["dscr"], default=None)
    decision = ("Financially unattractive under stated assumptions" if m["project_npv"] < 0 else
                "Requires restructuring" if m["first_distress"] or m["breaches"] or m["equity_npv"] < 0
                else "Potentially viable")
    table = []
    for name, case in cases.items():
        shock = ", ".join(f"{k} {v}" for k, v in s["cases"][name].items()) or "unchanged"
        values = [fmt(case[k]) for k in ("project_npv", "equity_npv", "min_dscr", "llcr", "shortfall")]
        table.append(" | ".join([name, shock, *values, case["first_distress"] or "—"]))
    lines = "\n".join(table)
    pressure = (f"The weakest period is {minimum['date']}. CFADS of {minimum['cfads']:.3f} covers "
                f"{minimum['service']:.3f} scheduled service after {minimum['replacement']:.3f} replacement spending."
                if minimum else "No scheduled debt service.")
    combined = cases.get("Combined")
    stress = (f"Combined stress gives a project NPV of {combined['project_npv']:.3f} and a cumulative gap "
              f"of {combined['shortfall']:.3f}. First failure date is {combined['first_distress'] or 'absent'}."
              if combined else "")
    return f"""# Illustrative Investment Memorandum: {c['mw']} MW Utility-Scale Solar PV Project

> **Independent research prototype. Synthetic illustrative project. Not an actual MDB investment or credit approval.**
>
> All terms are hypothetical. No investment advice. Nominal USD million unless indicated. Valued {c['valuation_date']}.

## 1. Executive Summary

**{decision}.** An independent solar SPV seeks {m['commitment']:.3f} senior cash financing plus capitalized interest.
Project NPV is {m['project_npv']:.3f}, sponsor NPV {fmt(m['equity_npv'])}, minimum DSCR {fmt(m['min_dscr'])} and LLCR {fmt(m['llcr'])}.
The asset is screened at {c['project_discount']:.2%} and the sponsor at {c['equity_discount']:.2%}.
Test replacement funding, contracted revenue and completion before proceeding. {stress}

## 2. Project and Commercial Overview

A limited-recourse company builds for {c['construction_years']} years and operates from {m['cod']} for {c['life']} years.
A hypothetical single buyer pays USD {c['tariff']:.2f}/MWh with {c['escalation']:.2%} annual escalation.
Net sales start at {first['net_mwh']:,.1f} MWh after availability and grid losses. The collection factor is {c['collection']:.2%}.
No buyer, signed contract or physical site has been verified.

## 3. Financing Structure

| Uses | USD m | Sources | USD m |
|---|---:|---|---:|
| Development and works | {c['development']+c['epc']+c['contingency']:.3f} | Cash debt draws | {m['debt_drawn']:.3f} |
| Fees | {m['debt_drawn']*c['fee']:.3f} | Paid-in capital | {m['equity']:.3f} |
| Capitalized interest | {m['idc']:.3f} | Interest added to debt | {m['idc']:.3f} |
| Opening reserve | {c['reserve']:.3f} | Unfunded | {m['construction_gap']:.3f} |
| Total requirement | {m['funding_requirement']:.3f} | Including gap | {m['peak_debt']+m['equity']+m['construction_gap']:.3f} |

Investment before reserve is {m['project_cost']:.3f}. Debt at commissioning is {m['peak_debt']:.3f}
({fmt(m['debt_to_capital'], '.2%')} of funded capital). Coupon {c['interest']:.2%}, tenor {c['tenor']} operating years,
principal grace of {c['grace']} year{"s" if c["grace"] != 1 else ""}, then {c['method'].replace('_',' ')} repayment. Sponsor funding cap {c['equity_limit']:.3f}.
Third-party participation would require documented commitments and allocation of completion risk. No mobilization is claimed.

## 4. Financial Analysis and Valuation

| Measure | Project | Sponsor |
|---|---:|---:|
| First operating year cash flow | {first['fcff']:.3f} | {first['sponsor_cf']:.3f} |
| Financial IRR | {fmt(m['project_irr'], '.3%')} | {fmt(m['equity_irr'], '.3%')} |
| Discount rate | {c['project_discount']:.2%} | {c['equity_discount']:.2%} |
| NPV | {m['project_npv']:.3f} | {fmt(m['equity_npv'])} |

First-year revenue of {first['revenue']:.3f} yields EBITDA of {first['ebitda']:.3f}. Operating FCFF discounted to inception
is {m['operating_dcf']:.3f} before upfront investment. Sponsor value reflects actual distributions and liquidation less calls.
The target-weight WACC of {m['wacc']:.2%} assumes a usable tax shield. The loan amortizes and tax capacity varies.
Project IRR excludes wider social benefits and costs.

## 5. Credit Assessment

{pressure} Average DSCR is {fmt(m['average_dscr'])}. The loan-life ratio discounts at the coupon at COD.
Maturity is {m['maturity'] or 'n.a.'}. Minimum pre-liquidation closing cash is {m['min_cash']:.3f}.
Periods below the {c['dscr_floor']:.2f}× distribution threshold — {', '.join(m['breaches']) or 'none'}.
Illustrative analytical thresholds only. A cash buffer may cover low annual CFADS.
Unpaid scheduled debt service totals {m['service_shortfall']:.3f}.

## 6. Scenario and Sensitivity Analysis

Multipliers apply to works, price, generation and expenses. Rate additions are fractions of one (0.01 = 100 bp) and delays are years.
Gaps include construction and operating failures. Later flows are conditional after first failure.

Case | Drivers | Project NPV | Sponsor NPV | Min DSCR | LLCR | Gap | First failure
---|---|---:|---:|---:|---:|---:|---
{lines}

Across {len(grid)} price and cost pairs, {sum(r['project_npv'] < 0 for r in grid)} have negative project NPV.
Price and output multiply the same sales base, so equal proportional cuts have equal effects with fixed operating costs.
A coupon shock affects service and sponsor value while leaving unlevered NPV unchanged.

## 7. Key Risks and Mitigants

Exposure | Modeled extent | Evidence or mitigation to seek
---|---|---
Construction, completion and overruns | Works multipliers and carry year only | Fixed-price scope, completion tests, damages, contingency and sponsor capacity
Technology, operations and resource | Degradation, output, replacement and expense stresses | Independent yield cases, inverter warranties, availability guarantees and outage plan
Offtaker credit and tariff | Collection haircut and price stress, no buyer default | Audited accounts, payment security, curtailment compensation and indexed PPA
Regulation and FX | Neither repricing nor currency mismatch quantified | Check change-in-law protection, convertibility and hedge terms
Interest and refinancing | Fixed coupon stresses, no refinancing assumed | Confirm hedge availability, maturity tail and prepayment costs
Sponsor support | Capped equity only | Verify liquidity, enforceability and draw conditions before financial close

## 8. Environmental and Social Considerations

No field diligence was performed. Map land acquisition and livelihood impacts, survey biodiversity and habitat,
consult affected communities and establish a grievance process. Review labor and working conditions,
trace module supply chains for integrity risks and budget for recycling, waste handling and site restoration.

## 9. Legal and Integrity Due Diligence Gaps

All remain unverified. Trace corporate and beneficial ownership and screen counterparties for AML and sanctions risk.
Obtain permits, regulatory approvals, land rights and grid access. Review the power purchase agreement, EPC and O&M
contracts for enforceable obligations and termination payments. Confirm insurance exclusions, security priority,
assignment rights and lender step-in provisions with local counsel.

## 10. Preliminary Investment Recommendation

**{decision}.** The project { 'meets' if m['project_npv'] >= 0 else 'misses' } its hurdle.
{ 'Sponsor valuation is withheld after failure.' if m['first_distress'] else 'Sponsor cash flows miss the required return.' if m['equity_npv'] < 0 else 'Sponsor cash flows meet the required return.' }
The coverage test locks distributions in {len(m['breaches'])} period{'s' if len(m['breaches']) != 1 else ''}.
Before any further review, test lower leverage or longer amortization and a prefunded replacement reserve.
Reprice or reconsider if the equity hurdle still fails. Require credible downside liquidity and a verified PPA.
This is a screening judgment only.

## 11. Monitoring Framework

No actual observations or approved plan exist. Use the simulated path only as a planning comparator.
Keep dated actuals, approved budget and forecast revisions separate.

Owner and cadence | Indicator | Escalation
---|---|---
Engineer, monthly | Certified milestones, cumulative CAPEX vs budget and days to commissioning | Reforecast remaining cost and carry on slippage
Operator, monthly | Metered MWh and revenue vs plan | Separate yield, outage, tariff and collection variance
Treasury, quarterly | CFADS, service, DSCR, debt outstanding and liquidity vs schedule | Investigate reserve erosion and payment gaps before distribution
Credit review, annual | Covenant status and forward replacement funding | Document any lock, waiver request or remediation separately

## 12. Limitations and Assumptions

Annual timing can hide interim funding needs. No lender consent, unlimited support, arrears cure, recovery value,
tax opinion or economic return analysis is assumed. Post-failure flows cannot establish feasibility.
Base warnings — {' '.join(m['warnings']) or 'none'}

## 13. Reproducibility Instructions

From the repository root run `python project_finance.py --output outputs/new_study` for the published defaults.
For alternate runs pass the saved configuration and scenarios via `--config` and `--scenarios`.
Compare the input and output SHA-256 entries in the manifest. Model version {pf.VERSION}.
"""


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, list) else v for k, v in row.items()})


def dump(obj):
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+"\n"


def run(config_path, scenario_path, output):
    pf.require(not output.exists(), "Use a new output directory")
    inputs = {"base_case.json": config_path.read_bytes(), "scenarios.json": scenario_path.read_bytes()}
    c, s = (json.loads(data) for data in inputs.values())
    annual, cases, grid = pf.study(c, s)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)/"study"
        work.mkdir()

        def file(name):
            return work/("project_finance_"+name)

        def write(name, data):
            file(name).write_bytes(data.encode("utf-8"))

        for name, data in inputs.items():
            file(name).write_bytes(data)
        write_csv(file("annual.csv"), annual)
        write_csv(file("scenarios.csv"), [dict(case=name, **m) for name, m in cases.items()])
        write_csv(file("sensitivity.csv"), grid)
        for metric in ("project_npv", "min_dscr"):
            matrix = []
            for price in s["price_axis"]:
                cells = {str(r["capex"]): r[metric] for r in grid if r["price"] == price}
                matrix.append({"price_factor / capex_factor": price, **cells})
            write_csv(file(metric+"_matrix.csv"), matrix)
        write("summary.json", dump(dict(name=c["name"], kind=c["kind"], version=pf.VERSION,
                                        units="nominal USD million, annual", base=cases["Base"])))
        write("investment_memo.md", memo(c, s, annual, cases, grid))
        write("dashboard.svg", dashboard(c, s, annual, cases, grid))
        manifest = dict(version=pf.VERSION, provenance="Synthetic analyst assumptions only. No external records.",
                        conventions="docs/project_finance.md", scope="SHA-256 of exact file bytes by basename",
                        inputs=["project_finance_"+n for n in inputs],
                        sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in work.iterdir()})
        write("manifest.json", dump(manifest))
        write("run.json", dump(dict(executed_utc=datetime.now(timezone.utc).isoformat(),
                                    manifest_sha256=sha256(file("manifest.json").read_bytes()).hexdigest())))
        work.rename(output)
    return cases
