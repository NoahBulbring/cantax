"""CanTax engine: Canadian federal + provincial income tax, CPP/CPP2/EI.

Used by the browser app (main.py, via PyScript) and runnable on its own:

    python cantax.py 75000 --province ON
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from math import inf

from tax_data import FEDERAL, PAYROLL, PROVINCES, TAX_YEAR, Bracket


@dataclass(frozen=True)
class BracketPiece:
    start: float
    end: float
    rate: float
    amount: float
    tax: float


@dataclass(frozen=True)
class PayrollResult:
    cpp: float = 0.0
    cpp2: float = 0.0
    ei: float = 0.0

    @property
    def total(self) -> float:
        return self.cpp + self.cpp2 + self.ei


@dataclass(frozen=True)
class TaxResult:
    gross: float
    taxable: float
    fed_tax: float
    prov_tax: float
    surtax: float
    health_premium: float
    payroll: PayrollResult
    total_tax: float
    total_deducted: float
    after_tax: float
    avg_rate: float
    marg_rate: float
    fed_pieces: list[BracketPiece]


def ontario_health_premium(ti: float) -> float:
    """Ontario health premium, piecewise on taxable income."""
    if ti <= 20000:
        return 0.0
    if ti <= 36000:
        return min(300, (ti - 20000) * 0.06)
    if ti <= 48000:
        return min(450, 300 + (ti - 36000) * 0.06)
    if ti <= 72000:
        return min(600, 450 + (ti - 48000) * 0.25)
    if ti <= 200000:
        return min(750, 600 + (ti - 72000) * 0.25)
    return min(900, 750 + (ti - 200000) * 0.25)


def tax_from_brackets(income: float, brackets: tuple[Bracket, ...]) -> tuple[float, list[BracketPiece]]:
    tax, prev = 0.0, 0.0
    pieces: list[BracketPiece] = []
    for b in brackets:
        if income <= prev:
            break
        end = min(income, b.up_to)
        slice_ = end - prev
        t = slice_ * b.rate
        pieces.append(BracketPiece(prev, end, b.rate, slice_, t))
        tax += t
        prev = b.up_to
    return tax, pieces


def marginal_rate(income: float, brackets: tuple[Bracket, ...]) -> float:
    for b in brackets:
        if income <= b.up_to:
            return b.rate
    return brackets[-1].rate


def federal_bpa(net_income: float) -> float:
    """Basic personal amount, phased out linearly between the two thresholds."""
    f = FEDERAL
    if net_income <= f.bpa_phase_start:
        return f.bpa_max
    if net_income >= f.bpa_phase_end:
        return f.bpa_min
    frac = (net_income - f.bpa_phase_start) / (f.bpa_phase_end - f.bpa_phase_start)
    return f.bpa_max - frac * (f.bpa_max - f.bpa_min)


def calc_payroll(income: float, prov_code: str, include: bool) -> PayrollResult:
    if not include:
        return PayrollResult()
    p, is_qc = PAYROLL, prov_code == "QC"
    pension_rate = p.cpp_qc_rate if is_qc else p.cpp_rate
    cpp = max(0, min(income, p.cpp_ympe) - p.cpp_exemption) * pension_rate
    cpp2 = max(0, min(income, p.cpp2_yampe) - p.cpp_ympe) * p.cpp2_rate
    ei = min(income, p.ei_max_insurable) * (p.ei_qc_rate if is_qc else p.ei_rate)
    return PayrollResult(cpp, cpp2, ei)


def calculate(gross: float, deductions: float, prov_code: str, include_payroll: bool = True) -> TaxResult:
    prov = PROVINCES[prov_code]
    taxable = max(0, gross - deductions)

    fed_raw, fed_pieces = tax_from_brackets(taxable, FEDERAL.brackets)
    fed_tax = max(0, fed_raw - federal_bpa(taxable) * FEDERAL.credit_rate)
    # Quebec: 16.5% of federal tax is abated
    if prov.abatement:
        fed_tax *= 1 - prov.abatement

    prov_raw, _ = tax_from_brackets(taxable, prov.brackets)
    prov_credit_rate = prov.brackets[0].rate
    prov_tax = max(0, prov_raw - prov.bpa * prov_credit_rate)
    surtax = 0.0
    # Ontario surtax is charged on provincial tax, not on income
    # TODO: break the surtax out as its own line in the results instead of folding it into provincial tax
    if prov.surtax:
        for s in prov.surtax:
            surtax += max(0, prov_tax - s.over) * s.rate
        prov_tax += surtax
    health_premium = ontario_health_premium(taxable) if prov.health_premium else 0.0
    prov_tax += health_premium

    payroll = calc_payroll(gross, prov_code, include_payroll)
    total_tax = fed_tax + prov_tax
    total_deducted = total_tax + payroll.total
    after_tax = gross - total_deducted

    m_fed = marginal_rate(taxable, FEDERAL.brackets) * (1 - prov.abatement if prov.abatement else 1)
    m_prov = marginal_rate(taxable, prov.brackets)

    return TaxResult(
        gross=gross, taxable=taxable, fed_tax=fed_tax, prov_tax=prov_tax,
        surtax=surtax, health_premium=health_premium, payroll=payroll,
        total_tax=total_tax, total_deducted=total_deducted, after_tax=after_tax,
        avg_rate=total_deducted / gross if gross > 0 else 0.0,
        marg_rate=m_fed + m_prov,
        fed_pieces=fed_pieces,
    )


# ---- formatting (shared with the browser UI) --------------------------------

def _round(x: float, places: int) -> Decimal:
    # Round half away from zero on the exact value, like JS toFixed / Intl.
    return Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def fmt(n: float) -> str:
    """$75,000 style, no cents."""
    if n == inf:
        return "∞"
    d = _round(n, 0)
    return f"{'-' if d < 0 else ''}${abs(d):,.0f}"


def fmt_cents(n: float) -> str:
    d = _round(n, 2)
    return f"{'-' if d < 0 else ''}${abs(d):,.2f}"


def pct(n: float) -> str:
    return f"{_round(n * 100, 1)}%"


# ---- CLI --------------------------------------------------------------------

def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=f"Canadian income tax estimate ({TAX_YEAR} tax year).")
    parser.add_argument("income", type=float, help="annual employment income")
    parser.add_argument("-p", "--province", default="ON", type=str.upper,
                        choices=sorted(PROVINCES), help="province / territory code (default ON)")
    parser.add_argument("-d", "--deductions", type=float, default=0, help="RRSP, union dues, etc.")
    parser.add_argument("--no-payroll", action="store_true", help="exclude CPP and EI")
    args = parser.parse_args(argv)

    r = calculate(args.income, args.deductions, args.province, not args.no_payroll)
    prov = PROVINCES[args.province].name
    rows = [
        ("Gross income", fmt(r.gross)),
        ("Federal tax", fmt(r.fed_tax)),
        (f"{prov} tax", fmt(r.prov_tax)),
        ("CPP + EI", fmt(r.payroll.total)),
        ("Total deductions", fmt(r.total_deducted)),
        ("After-tax income", fmt(r.after_tax)),
        ("  per month", fmt_cents(r.after_tax / 12)),
        ("Average rate", pct(r.avg_rate)),
        ("Marginal rate", pct(r.marg_rate)),
    ]
    width = max(len(k) for k, _ in rows)
    print(f"CanTax {TAX_YEAR} - {prov}")
    for k, v in rows:
        print(f"  {k:<{width}}  {v:>12}")
    print("\n  Federal brackets")
    for p in r.fed_pieces:
        span = f"{fmt(p.start)} - {fmt(p.end)}"
        print(f"  {span:<24} {pct(p.rate):>6}  {fmt(p.amount):>12}  {fmt(p.tax):>10}")


if __name__ == "__main__":
    main()
