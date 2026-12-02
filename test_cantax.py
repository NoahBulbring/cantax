"""CanTax engine tests — run with: python -m unittest

Reference values were recorded from the original JavaScript implementation,
so these also guard against the Python port drifting from it.
"""
import unittest

from cantax import calculate, federal_bpa, fmt, fmt_cents, ontario_health_premium, pct, tax_from_brackets
from tax_data import FEDERAL, PROVINCES


class ReferenceValues(unittest.TestCase):
    def check(self, prov, income, deductions, payroll, **expected):
        r = calculate(income, deductions, prov, payroll)
        actual = {
            "fed_tax": r.fed_tax, "prov_tax": r.prov_tax, "surtax": r.surtax,
            "health_premium": r.health_premium, "cpp": r.payroll.cpp, "cpp2": r.payroll.cpp2,
            "ei": r.payroll.ei, "after_tax": r.after_tax, "marg_rate": r.marg_rate,
        }
        for key, value in expected.items():
            self.assertAlmostEqual(actual[key], value, places=6, msg=f"{prov} {income}: {key}")

    def test_ontario_75k(self):
        self.check("ON", 75000, 0, True, fed_tax=9593.795, prov_tax=4800.4505, health_premium=750,
                   cpp=4034.1, cpp2=148, ei=1077.48, after_tax=55346.1745, marg_rate=0.2965)

    def test_ontario_200k_surtax_and_health_premium(self):
        self.check("ON", 200000, 0, True, fed_tax=40638.639308240214, prov_tax=24873.20188,
                   surtax=6241.32888, health_premium=750, after_tax=128980.57881175978, marg_rate=0.4116)

    def test_quebec_abatement_and_qc_payroll_rates(self):
        self.check("QC", 100000, 0, True, fed_tax=12290.193825, prov_tax=13737.31,
                   cpp=4339.2, cpp2=396, ei=860.67, after_tax=68376.626175, marg_rate=0.361175)

    def test_bc_with_deductions_no_payroll(self):
        self.check("BC", 300000, 12500, False, fed_tax=67540.22, prov_tax=35359.3593,
                   cpp=0, cpp2=0, ei=0, after_tax=197100.4207, marg_rate=0.535)

    def test_low_income_owes_no_federal_tax(self):
        self.check("ON", 15000, 0, True, fed_tax=0, prov_tax=113.7765, cpp=684.25, ei=246, after_tax=13955.9735)

    def test_zero_income(self):
        r = calculate(0, 0, "AB", True)
        self.assertEqual((r.after_tax, r.total_deducted, r.avg_rate), (0, 0, 0))


class Rules(unittest.TestCase):
    def test_every_jurisdiction_calculates(self):
        self.assertEqual(len(PROVINCES), 13)
        for code in PROVINCES:
            r = calculate(90000, 0, code, True)
            self.assertGreater(r.after_tax, 0, code)
            self.assertAlmostEqual(r.gross, r.after_tax + r.total_deducted, msg=code)

    def test_bracket_pieces_add_up(self):
        tax, pieces = tax_from_brackets(150000, FEDERAL.brackets)
        self.assertAlmostEqual(sum(p.amount for p in pieces), 150000)
        self.assertAlmostEqual(sum(p.tax for p in pieces), tax)
        self.assertEqual(len(pieces), 3)

    def test_bpa_phase_out(self):
        self.assertEqual(federal_bpa(100000), FEDERAL.bpa_max)
        self.assertEqual(federal_bpa(400000), FEDERAL.bpa_min)
        mid = (FEDERAL.bpa_phase_start + FEDERAL.bpa_phase_end) / 2
        self.assertAlmostEqual(federal_bpa(mid), (FEDERAL.bpa_max + FEDERAL.bpa_min) / 2)

    def test_health_premium_caps_at_900(self):
        self.assertEqual(ontario_health_premium(20000), 0)
        self.assertEqual(ontario_health_premium(1_000_000), 900)

    def test_deductions_reduce_tax(self):
        self.assertLess(calculate(80000, 10000, "ON").total_tax, calculate(80000, 0, "ON").total_tax)


class Formatting(unittest.TestCase):
    def test_currency(self):
        self.assertEqual(fmt(75000), "$75,000")
        self.assertEqual(fmt(1234.5), "$1,235")
        self.assertEqual(fmt(-42), "-$42")
        self.assertEqual(fmt_cents(4612.18125), "$4,612.18")

    def test_percent(self):
        self.assertEqual(pct(0.2965), "29.6%")  # 29.649999… in binary, like JS toFixed
        self.assertEqual(pct(0.145), "14.5%")


if __name__ == "__main__":
    unittest.main()
