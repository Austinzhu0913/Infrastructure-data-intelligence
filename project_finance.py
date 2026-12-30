"""Annual, nominal, limited-recourse solar SPV. All commercial inputs are synthetic."""
import argparse
import json
import math
from datetime import date
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "examples/project_finance_base_case.json"
CASES = ROOT / "examples/project_finance_scenarios.json"
VERSION = "1.0.0"
TOL = 1e-8  # USD millions
SHOCKS = dict(capex=1, price=1, generation=1, expenses=1, rate_add=0, delay=0)
LABELS = dict(kind="synthetic", currency="USD", unit="million",
              depreciation="straight_line", loss_treatment="carry_forward")
INTS = "base_year construction_years life replacement_year tenor grace depreciation_years".split()
FRACTIONS = ("capacity_factor availability grid_loss degradation collection receivable_share "
             "payable_share debt_share interest fee tax payout cost_equity cost_debt "
             "project_discount equity_discount inflation escalation").split()
POSITIVE = "mw hours dscr_floor epc".split()
OTHER = "tariff om insurance other_cost contingency development replacement decommission salvage reserve equity_limit".split()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def validate(c):
    keys = set(INTS + FRACTIONS + POSITIVE + OTHER) | LABELS.keys() | {
        "name", "cod", "valuation_date", "spend_weights", "method"}
    require(isinstance(c, dict) and set(c) == keys, "Missing or unknown assumption fields")
    for key, value in LABELS.items():
        require(c[key] == value, f"Expected {key} = {value}")
    require(isinstance(c["name"], str) and c["name"].strip(), "Missing project name")
    for k in INTS:
        require(type(c[k]) is int, f"Expected integer {k}")
    for k in FRACTIONS + POSITIVE + OTHER:
        require(finite(c[k]) and c[k] >= 0, f"Invalid {k}")
    for k in POSITIVE:
        require(c[k] > 0, f"Expected positive {k}")
    for k in FRACTIONS:
        require(c[k] <= 1, f"Expected decimal fraction for {k}")
    require(c["debt_share"] < 1 and c["hours"] <= 8784, "Invalid debt share or annual hours")
    n, life, year = c["construction_years"], c["life"], c["base_year"]
    require(1901 <= year <= 9800 and 1 <= n <= 10 and 2 <= life <= 80, "Invalid timeline")
    require(c["valuation_date"] == date(year, 1, 1).isoformat()
            and c["cod"] == date(year+n, 1, 1).isoformat(), "Inconsistent valuation date or COD")
    weights = c["spend_weights"]
    require(isinstance(weights, list) and len(weights) == n and
            all(finite(w) and 0 <= w <= 1 for w in weights) and abs(sum(weights)-1) < 1e-12,
            "Construction spend weights must sum to one")
    require(1 <= c["depreciation_years"] <= life and 1 <= c["replacement_year"] < life,
            "Invalid depreciation life or replacement timing")
    require(0 <= c["grace"] < c["tenor"] <= life, "Invalid grace or tenor")
    require(c["method"] in ("annuity", "equal_principal"), "Unknown repayment method")


def npv(rate, flows):
    require(finite(rate) and rate > -1, "Discount rate must exceed -100%")
    return math.fsum(x / (1+rate)**t for t, x in enumerate(flows))


def irr(flows, iterations=160):
    """Only solve a conventional series. Do not select one of several possible roots."""
    require(all(finite(x) for x in flows), "Non-finite cash flow")
    signs = [x > 0 for x in flows if x]
    if not signs or min(flows) >= 0:
        return None, "no_investment"
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if changes != 1 or signs[0]:
        return None, "ambiguous_signs" if changes else "no_sign_change"
    lo, hi = -.99, 10.
    if npv(lo, flows) > 0 > npv(hi, flows):
        for _ in range(iterations):
            mid = (lo + hi) / 2
            value = npv(mid, flows)
            if abs(value) < 1e-12 * max(map(abs, flows)) or hi-lo < 1e-13:
                return mid, "ok"
            if value > 0:
                lo = mid
            else:
                hi = mid
        return None, "nonconvergence"
    return None, "outside_open_bracket"


def gap_amount(value):
    """Suppress sub-cent floating point noise in non-negative USD million differences."""
    return value if value >= TOL else 0.


def payback(flows, rate=0):
    balance = flows[0]
    for i, amount in enumerate(flows[1:], 1):
        discounted = amount / (1+rate)**i
        if balance < 0 <= balance + discounted:
            return i-1 - balance / discounted
        balance += discounted
    return None


def principal(balance, rate, remaining, method):
    if remaining == 1:
        return balance
    if rate == 0 or method == "equal_principal":
        return balance / remaining
    return balance * rate / math.expm1(remaining * math.log1p(rate))


def tax_due(income, losses, tax):
    return max(0, income-losses)*tax, max(0, losses-income)


def model(c, shock=None):
    validate(c)
    s = {**SHOCKS, **({} if shock is None else shock)}
    require(s.keys() == SHOCKS.keys() and all(finite(v) and v >= 0 for v in s.values())
            and type(s["delay"]) is int and 0 <= s["delay"] <= 5 and s["capex"] > 0,
            "Invalid stress parameters")
    build = c["construction_years"] + s["delay"]
    life, tenor = c["life"], c["tenor"]
    rate = c["interest"] + s["rate_add"]
    require(rate <= 1 and c["capacity_factor"]*s["generation"] <= 1, "Implausible stress inputs")
    share, tax = c["debt_share"], c["tax"]
    cost = (c["epc"]+c["contingency"])*s["capex"]
    commitment = cost*share
    weights = [0, *c["spend_weights"], *([0]*s["delay"])]
    rows = []
    cash = debt = scheduled = equity = retained = claims = nwc = 0.
    basis = plant = accumulated = loss = unlev_loss = 0.
    distressed = False
    for t in range(build+life+1):
        op = t-build
        active, final = op > 0, op == life
        year = c["base_year"] + t-1
        # t=0 is valuation day. Later dates are year ends. Draws earn half-year IDC.
        spend = cost * weights[t] if not active else 0.
        capex = spend + (c["development"] if t == 0 else 0)
        draw = spend*share
        fee = draw*c["fee"]
        idc = (scheduled + draw/2)*rate if not active else 0.
        interest = scheduled*rate if active else 0.
        due = (principal(scheduled, rate, tenor-op+1, c["method"])
               if c["grace"] < op <= tenor else 0.)
        service = due + interest
        equity_call = capex + fee - draw + (c["reserve"] if t == 0 else 0)
        injection = min(equity_call, max(0, c["equity_limit"]-equity))
        gross = c["mw"]*c["hours"]*c["capacity_factor"]*s["generation"]*(1-c["degradation"])**(op-1) if active else 0.
        sales = gross*c["availability"]*(1-c["grid_loss"])
        tariff = c["tariff"]*s["price"]*(1+c["escalation"])**(op-1) if active else 0.
        revenue = sales * tariff*c["collection"]/1e6
        factor = s["expenses"]*(1+c["inflation"])**(op-1) if active else 0.
        om, insurance, other = (c[k]*factor for k in ("om", "insurance", "other_cost"))
        opex = om+insurance+other
        ebitda = revenue-opex
        ar, ap = (0., 0.) if final else (revenue*c["receivable_share"], opex*c["payable_share"])
        delta = ar-ap-nwc
        replacement = c["replacement"] if op == c["replacement_year"] else 0.
        basis += capex + fee + idc
        main_dep = 1/c["depreciation_years"] if 0 < op <= c["depreciation_years"] else 0.
        replace_dep = c["replacement"]/(life-c["replacement_year"]) if op > c["replacement_year"] else 0.
        depreciation = basis*main_dep + replace_dep
        unlev_dep = (cost+c["development"])*main_dep + replace_dep
        exit_net = c["salvage"]-c["decommission"] if final else 0.
        ebit = ebitda-depreciation+exit_net
        ebt = ebit-interest
        taxes, loss = tax_due(ebt, loss, tax)
        unlev_tax, unlev_loss = tax_due(ebitda-unlev_dep+exit_net, unlev_loss, tax)
        income = ebt-taxes
        cfads = ebitda+exit_net-taxes-delta-replacement
        fcff = ebitda+exit_net-unlev_tax-delta-replacement-capex
        dscr = cfads/service if service > 0 else None
        breach = dscr is not None and dscr < c["dscr_floor"]
        # No assumed rescue. Unpaid invoices and debt remain claims. After the first
        # failure, all forward periods are conditional diagnostics, not a workout.
        available = cash + cfads + draw + injection - capex - fee
        unpaid = gap_amount(-available)
        paid_i = min(interest, max(0., available))
        paid_p = min(due, max(0., available-paid_i))
        short = gap_amount(service-(paid_i+paid_p))
        gap = unpaid+short
        reserve_gap = gap_amount(c["reserve"]-(available+unpaid-paid_i-paid_p)) if not final else 0.
        distressed |= gap >= TOL or equity_call-injection >= TOL
        before = available+unpaid-paid_p-paid_i
        dividend = (max(0., min(before-c["reserve"], retained+income))*c["payout"]
                    if active and not (breach or distressed or final) else 0.)
        liquidation = before if final and not distressed else 0.
        # Interest paid is operating. Asset sale and removal are investing.
        cfo = ebitda - taxes - delta - paid_i + (unpaid if active else 0.)
        cfi = -capex-fee-replacement+exit_net + (unpaid if not active else 0.)
        cff = draw+injection-paid_p-dividend-liquidation
        change = cfo+cfi+cff
        closing = cash+change
        if abs(closing) < TOL:
            closing = 0.
        schedule_end = scheduled+draw+idc-due
        balance = debt+draw+idc-paid_p
        claims += unpaid+(interest-paid_i)
        additions = capex+fee+idc+replacement
        disposal = plant+additions if final else 0.
        plant += additions-disposal
        accumulated = 0. if final else accumulated+depreciation
        release = equity if final and not distressed else 0.
        equity += injection-release
        retained += income-dividend-(liquidation-release)
        assets = closing+ar+plant-accumulated
        liabilities = ap+balance+claims
        checks = [assets-liabilities-equity-retained, closing-before+dividend+liquidation,
                  closing-cash-change, balance-schedule_end-sum(r["principal_due"]-r["principal_paid"] for r in rows)-due+paid_p]
        require(max(map(abs, checks)) < TOL and min(balance, closing, plant-accumulated) >= -TOL,
                f"Statement reconciliation failed at t={t}")
        rows.append(dict(t=t, date=c["valuation_date"] if not t else f"{year}-12-31",
                         phase="operation" if active else "construction" if t else "initial",
                         capex=capex, fee=fee, idc=idc, replacement=replacement, additions=additions,
                         disposal=disposal, gross_mwh=gross, net_mwh=sales, tariff=tariff, revenue=revenue,
                         om=om, insurance=insurance, other_cost=other, opex=opex, ebitda=ebitda,
                         depreciation=depreciation, exit_net=exit_net, ebit=ebit, interest=interest,
                         ebt=ebt, tax=taxes, loss_cf=loss, net_income=income, unlevered_tax=unlev_tax,
                         unlevered_loss=unlev_loss, receivables=ar, payables=ap, delta_nwc=delta,
                         gross_plant=plant, accumulated_depreciation=accumulated, net_plant=plant-accumulated,
                         opening_debt=debt, draw=draw, interest_paid=paid_i, principal_due=due,
                         principal_paid=paid_p, service=service, actual_service=paid_i+paid_p,
                         scheduled_balance=schedule_end, debt=balance, claims=claims,
                         equity_required=equity_call, injection=injection, share_capital=equity,
                         capital_return=release, retained=retained, assets=assets, liabilities=liabilities,
                         book_equity=equity+retained, cfo=cfo, cfi=cfi, cff=cff, cash_change=change,
                         opening_cash=cash, cash=closing, dividend=dividend, liquidation=liquidation,
                         cfads=cfads if active else 0., dscr=dscr, breach=breach,
                         interest_cover=ebit/interest if interest else None, fcff=fcff,
                         fcfe=cfads-capex-fee+draw-service, sponsor_cf=dividend+liquidation-injection,
                         available_for_service=max(0.,available), service_shortfall=short,
                         required_cash=capex+fee+service+max(0.,-cfads),
                         available_cash=cash+draw+injection+max(0.,cfads),
                         obligations=gap_amount(claims+balance-schedule_end),
                         unpaid_cost=unpaid, reserve_gap=reserve_gap, distressed=distressed,
                         balance_check=checks[0], cash_check=checks[1], debt_check=checks[3]))
        cash, scheduled, debt, nwc = closing, schedule_end, balance, ar-ap
    return rows, summarize(c, rows, build, rate, commitment)


def summarize(c, rows, build, rate, commitment):
    def total(field):
        return math.fsum(r[field] for r in rows)

    cod = rows[build]
    debt, equity = cod["debt"], cod["share_capital"]
    cost = total("capex")+total("fee")+total("idc")
    funding = cost+c["reserve"]
    funding_gap = gap_amount(funding-debt-equity)
    service = [r for r in rows if r["dscr"] is not None]
    ratios = [r["dscr"] for r in service]
    life_cfads = [r["cfads"] for r in rows[build+1:build+c["tenor"]+1]]
    llcr = npv(rate, [0, *life_cfads])/debt if debt else None
    first = next((r["date"] for r in rows if r["distressed"]), None)
    breaches = [r["date"] for r in service if r["breach"]]
    warnings = []
    if first:
        warnings.append(f"Infeasible from {first}. Subsequent schedules are conditional. Sponsor returns withheld.")
    if breaches:
        warnings.append("Illustrative DSCR breach and distribution lock.")
    if any(r["reserve_gap"] > TOL for r in rows):
        warnings.append("Cash below reserve target.")
    if any(r["loss_cf"] > TOL for r in rows):
        warnings.append("Tax losses carried forward without a cash refund.")
    project = [r["fcff"] for r in rows]
    sponsor = [r["sponsor_cf"] for r in rows]
    pirr, ps = irr(project)
    eirr, es = (None, "distress") if first else irr(sponsor)
    for label, status in (("project", ps), ("equity", es)):
        if status != "ok":
            warnings.append(f"{label} IRR unavailable ({status})")
    d = c["debt_share"]
    wacc = (1-d)*c["cost_equity"] + d*c["cost_debt"]*(1-c["tax"])
    operating_pv = npv(c["project_discount"], [0.]*(build+1)+project[build+1:])
    return dict(cod=f'{c["base_year"]+build}-01-01', maturity=service[-1]["date"] if service else None,
                project_cost=cost, funding_requirement=funding, equity=equity, equity_required=funding-debt,
                commitment=commitment, debt_drawn=total("draw"), idc=total("idc"), peak_debt=debt,
                debt_to_equity=debt/equity if equity else None, debt_to_capital=debt/(equity+debt) if equity+debt else None,
                interest_paid=total("interest_paid"), scheduled_service=total("service"),
                actual_service=total("actual_service"), construction_gap=funding_gap,
                service_shortfall=total("service_shortfall"),
                shortfall=funding_gap+total("service_shortfall")+sum(r["unpaid_cost"] for r in rows[build+1:]),
                first_distress=first, min_cash=min(r["cash"] for r in rows[:-1]),
                min_dscr=min(ratios, default=None), average_dscr=mean(ratios) if ratios else None,
                llcr=llcr, breaches=breaches, under_one=[r["date"] for r in service if r["dscr"] < 1],
                wacc=wacc, project_irr=pirr, project_irr_status=ps, equity_irr=eirr, equity_irr_status=es,
                project_npv=npv(c["project_discount"], project), operating_dcf=operating_pv,
                equity_npv=None if first else npv(c["equity_discount"], sponsor),
                payback=payback(project), discounted_payback=payback(project, c["project_discount"]),
                warnings=warnings)


def study(c, scenarios):
    require(isinstance(scenarios, dict) and isinstance(scenarios.get("cases"), dict)
            and set(scenarios) == {"cases", "capex_axis", "price_axis"} and
            scenarios["cases"].get("Base") == {}, "Expected unmodified Base and two axes")
    for axis in ("price_axis", "capex_axis"):
        values = scenarios[axis]
        require(isinstance(values, list) and 2 <= len(values) <= 10
                and all(finite(x) and x > 0 for x in values)
                and sorted(set(values)) == values, f"Invalid grid {axis}")
    names = list(scenarios["cases"])
    require(all(isinstance(n, str) and n and n[0].isalpha() and len(n) <= 32 and
                not n.lower().startswith("grid ") and all(a.isalnum() or a in " _-+%." for a in n)
                for n in names) and len(set(n.lower() for n in names)) == len(names), "Invalid case names")
    cases = {}
    for name, shock in scenarios["cases"].items():
        require(isinstance(shock, dict), "Expected shock object")
        rows, metrics = model(c, shock)
        cases[name] = metrics
        if name == "Base":
            annual = rows
    grid = []
    for price in scenarios["price_axis"]:
        for capex in scenarios["capex_axis"]:
            _, m = model(c, dict(price=price, capex=capex))
            grid.append(dict(price=price, capex=capex, project_npv=m["project_npv"],
                             min_dscr=m["min_dscr"], first_distress=m["first_distress"]))
    return annual, cases, grid


def main():
    import project_finance_report as report
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=BASE)
    parser.add_argument("--scenarios", type=Path, default=CASES)
    parser.add_argument("--output", type=Path, required=True, help="New directory")
    args = parser.parse_args()
    try:
        report.run(args.config, args.scenarios, args.output)
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
