"""Synthetic acceptance contract for a future statement importer.

The demo accepts normalized POS gross and a separate platform cost only.
This test-only reference compares alternative presentations of one sale total.
It neither posts to the ledger nor defines HQ Net Sales or the royalty base.
Run python3 -B -m unittest -v test_fee_basis from the project directory.
"""
import unittest

SCOPE = dict(store="Sorbet Quay", period="2026-09", currency="CAD")
POS = dict(SCOPE, gross=1_000_000)
FEE = dict(SCOPE, charge_id="SQ-91", kind="platform_fee", cents=40_000)
GROSS = dict(SCOPE, basis="gross", total=1_000_000, fee_ref=dict(FEE))
NET = dict(SCOPE, basis="after_platform_fee", total=960_000, fee_ref=dict(FEE))
HOLD = ("HOLD", None)


def contribution(pos, summary, charge):
    """One documented fee, no other adjustments. fee_ref links both presentations."""
    ref = summary.get("fee_ref")
    if not charge or not ref or summary.get("basis") not in ("gross", "after_platform_fee"):
        return HOLD
    for key in ("store", "period", "currency"):
        if not pos.get(key) or any(row.get(key) != pos[key] for row in (summary, charge, ref)):
            return HOLD
    if (not charge.get("charge_id") or charge.get("kind") != "platform_fee"
            or any(ref.get(k) != charge.get(k) for k in ("charge_id", "kind", "cents"))):
        return HOLD
    gross, total, fee = pos.get("gross"), summary.get("total"), charge.get("cents")
    if any(type(n) is not int or n < 0 for n in (gross, total, fee, ref.get("cents"))):
        return HOLD
    if fee > gross:
        return HOLD
    result = total - fee if summary["basis"] == "gross" else total
    return ("OK", result) if result == gross - fee else HOLD


class FeeBasis(unittest.TestCase):
    def test_same_contribution(self):
        for summary in (GROSS, NET):
            with self.subTest(basis=summary["basis"]):
                self.assertEqual(contribution(POS, summary, FEE), ("OK", 960_000))

    def test_unknowns_hold(self):
        for summary in (GROSS, NET):
            for basis in (None, "unknown", "net"):
                self.assertEqual(contribution(POS, dict(summary, basis=basis), FEE), HOLD)
            self.assertEqual(contribution(POS, summary, None), HOLD)
            self.assertEqual(contribution(POS, dict(summary, fee_ref=None), FEE), HOLD)
            for key in FEE:
                incomplete = FEE.copy()
                del incomplete[key]
                self.assertEqual(contribution(POS, dict(summary, fee_ref=incomplete), incomplete), HOLD)

    def test_match_each_dimension(self):
        for key, wrong in dict(store="Sundae Dune", period="2026-08", currency="USD",
                               kind="service_tax", cents=40_001, charge_id="SQ-92").items():
            for summary in (GROSS, NET):
                with self.subTest(key=key, basis=summary["basis"]):
                    mismatch = dict(FEE, **{key: wrong})
                    self.assertEqual(contribution(POS, summary, mismatch), HOLD)
                    self.assertEqual(contribution(POS, dict(summary, fee_ref=mismatch), FEE), HOLD)
                    if key in SCOPE:
                        self.assertEqual(contribution(POS, dict(summary, **{key: wrong}), FEE), HOLD)

    def test_reconciliation_and_exact_cents(self):
        for amount in (920_000, 959_999, 960_001, 960_000.0):
            self.assertEqual(contribution(POS, dict(NET, total=amount), FEE), HOLD)
        self.assertEqual(contribution(POS, dict(NET, basis="gross"), FEE), HOLD)
        self.assertEqual(contribution(POS, dict(GROSS, basis="after_platform_fee"), FEE), HOLD)
        odd = dict(FEE, cents=40_001)
        self.assertEqual(contribution(POS, dict(NET, total=959_999, fee_ref=odd), odd),
                         ("OK", 959_999))
