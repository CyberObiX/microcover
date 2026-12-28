"""Tests for MicroCover."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from checker import (  # noqa: E402
    CLAIM_STATUSES,
    COVERS,
    DEMO_LEDGER,
    PLANS,
    REPORT_DEADLINE_DAYS,
    assess_claim,
    format_naira,
    ledger_summary,
    normalise_cover,
    plan_for,
    policy_summary,
    quote,
)

HERE = Path(__file__).parent.parent

ALLOWED_MARKETS = {
    "Unity Market (DEMO), Keffi",
    "Riverside Market (DEMO), Abuja",
    "Central Market (DEMO), Lafia",
}


class TestCoverNormalisation(unittest.TestCase):
    def test_canonical_covers_accepted(self):
        for key in COVERS:
            self.assertEqual(normalise_cover(key), key)

    def test_aliases_accepted(self):
        self.assertEqual(normalise_cover("burn"), "fire")
        self.assertEqual(normalise_cover("flooding"), "flood")
        self.assertEqual(normalise_cover("stolen"), "theft")
        self.assertEqual(normalise_cover("Burglary"), "theft")
        self.assertEqual(normalise_cover("RAIN"), "flood")

    def test_invalid_cover_raises(self):
        for bad in ("", "earthquake", "accident", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalise_cover(bad)


class TestFormatNaira(unittest.TestCase):
    def test_format_naira(self):
        self.assertEqual(format_naira(0), "₦0")
        self.assertEqual(format_naira(250), "₦250")
        self.assertEqual(format_naira(250000), "₦250,000")
        self.assertEqual(format_naira(2000000), "₦2,000,000")


class TestPlans(unittest.TestCase):
    def test_three_plans(self):
        self.assertEqual(set(PLANS), {"fire", "flood", "theft"})

    def test_plan_terms(self):
        fire = plan_for("fire")
        self.assertEqual(fire.daily_rate, 0.0005)
        self.assertEqual(fire.cover_fraction, 0.80)
        self.assertEqual(fire.max_cover, 2_000_000)
        self.assertEqual(fire.waiting_days, 14)
        self.assertEqual(fire.excess, 10_000)
        flood = plan_for("flood")
        self.assertEqual(flood.daily_rate, 0.0003)
        self.assertEqual(flood.waiting_days, 21)
        self.assertEqual(flood.excess, 15_000)
        theft = plan_for("theft")
        self.assertEqual(theft.daily_rate, 0.0004)
        self.assertEqual(theft.waiting_days, 30)
        self.assertEqual(theft.excess, 20_000)

    def test_plan_for_unknown_raises(self):
        with self.assertRaises(ValueError):
            plan_for("earthquake")

    def test_every_plan_has_cover_text(self):
        for key in COVERS:
            plan = PLANS[key]
            self.assertTrue(plan.what_it_covers)
            self.assertTrue(plan.what_it_does_not_cover)

    def test_report_deadline_is_seven_days(self):
        self.assertEqual(REPORT_DEADLINE_DAYS, 7)


class TestQuote(unittest.TestCase):
    def test_fire_quote_500k_stall(self):
        # 500,000 x 0.05% = 250/day; weekly 1,750; monthly 7,500;
        # cover limit 500,000 x 80% = 400,000.
        result = quote(500_000, "fire")
        self.assertEqual(result.daily_premium, 250)
        self.assertEqual(result.weekly_premium, 1_750)
        self.assertEqual(result.monthly_premium, 7_500)
        self.assertEqual(result.cover_limit, 400_000)
        self.assertEqual(result.waiting_days, 14)
        self.assertEqual(result.excess, 10_000)

    def test_flood_quote_800k_stall(self):
        # 800,000 x 0.03% = 240/day; cover limit 800,000 x 70% = 560,000.
        result = quote(800_000, "flood")
        self.assertEqual(result.daily_premium, 240)
        self.assertEqual(result.weekly_premium, 1_680)
        self.assertEqual(result.cover_limit, 560_000)

    def test_theft_quote_300k_stall(self):
        # 300,000 x 0.04% = 120/day; cover limit 300,000 x 60% = 180,000.
        result = quote(300_000, "theft")
        self.assertEqual(result.daily_premium, 120)
        self.assertEqual(result.cover_limit, 180_000)

    def test_cover_limit_is_capped_at_plan_maximum(self):
        # Fire on a 5,000,000 stall: 80% = 4,000,000, capped at 2,000,000.
        result = quote(5_000_000, "fire")
        self.assertEqual(result.cover_limit, 2_000_000)
        # Theft on a 5,000,000 stall: 60% = 3,000,000, capped at 1,000,000.
        result = quote(5_000_000, "theft")
        self.assertEqual(result.cover_limit, 1_000_000)

    def test_quote_working_shows_the_maths(self):
        result = quote(500_000, "fire")
        self.assertIn("₦250", result.working)
        self.assertIn("₦1,750", result.working)
        self.assertIn("₦400,000", result.working)
        self.assertIn("DEMO rates", result.working)

    def test_quote_alias_accepted(self):
        self.assertEqual(quote(500_000, "burn").cover, "fire")

    def test_zero_or_negative_stall_value_raises(self):
        for bad in (0, -1000):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    quote(bad, "fire")

    def test_unknown_cover_raises(self):
        with self.assertRaises(ValueError):
            quote(500_000, "earthquake")


class TestAssessClaim(unittest.TestCase):
    def test_approved_fire_claim(self):
        # 200,000 loss - 10,000 excess = 190,000, within the 400,000 limit.
        claim = assess_claim("fire", 200_000, 500_000, 90, 2)
        self.assertEqual(claim.status, "APPROVED")
        self.assertEqual(claim.payout, 190_000)
        self.assertEqual(claim.cover_limit, 400_000)
        self.assertIn("190,000", claim.reason)

    def test_partial_claim_capped_at_cover_limit(self):
        # Flood on a 300,000 stall: limit 210,000. Loss 500,000 - 15,000
        # excess = 485,000, capped at 210,000.
        claim = assess_claim("flood", 500_000, 300_000, 100, 1)
        self.assertEqual(claim.status, "PARTIAL")
        self.assertEqual(claim.payout, 210_000)
        self.assertIn("capped", claim.reason)

    def test_declined_inside_waiting_period(self):
        # Fire waiting period is 14 days; loss on day 10 is too early.
        claim = assess_claim("fire", 200_000, 500_000, 10, 2)
        self.assertEqual(claim.status, "DECLINED")
        self.assertEqual(claim.payout, 0)
        self.assertIn("waiting period", claim.reason)

    def test_claim_on_last_waiting_day_still_declined(self):
        claim = assess_claim("fire", 200_000, 500_000, 13, 2)
        self.assertEqual(claim.status, "DECLINED")

    def test_claim_on_first_covered_day_approved(self):
        claim = assess_claim("fire", 200_000, 500_000, 14, 2)
        self.assertEqual(claim.status, "APPROVED")

    def test_declined_for_late_reporting(self):
        # Reported 8 days after the loss, past the 7-day deadline.
        claim = assess_claim("fire", 200_000, 500_000, 90, 8)
        self.assertEqual(claim.status, "DECLINED")
        self.assertEqual(claim.payout, 0)
        self.assertIn("reported", claim.reason)

    def test_reported_on_day_seven_is_allowed(self):
        claim = assess_claim("fire", 200_000, 500_000, 90, 7)
        self.assertEqual(claim.status, "APPROVED")

    def test_declined_when_loss_is_below_excess(self):
        # Theft excess is 20,000; a 15,000 loss is below it.
        claim = assess_claim("theft", 15_000, 300_000, 60, 1)
        self.assertEqual(claim.status, "DECLINED")
        self.assertEqual(claim.payout, 0)
        self.assertIn("excess", claim.reason)

    def test_declined_when_loss_equals_excess(self):
        claim = assess_claim("theft", 20_000, 300_000, 60, 1)
        self.assertEqual(claim.status, "DECLINED")

    def test_waiting_period_checked_before_excess(self):
        # Both checks would fail; the waiting period decides.
        claim = assess_claim("fire", 5_000, 500_000, 5, 2)
        self.assertEqual(claim.status, "DECLINED")
        self.assertIn("waiting period", claim.reason)

    def test_checks_list_records_each_step(self):
        claim = assess_claim("fire", 200_000, 500_000, 90, 2)
        self.assertEqual(len(claim.checks), 4)
        self.assertTrue(all("passed" in c for c in claim.checks))

    def test_declined_claim_checks_stop_at_first_failure(self):
        claim = assess_claim("fire", 200_000, 500_000, 5, 2)
        self.assertEqual(len(claim.checks), 1)

    def test_statuses_are_known(self):
        for status in CLAIM_STATUSES:
            self.assertIn(status, ("APPROVED", "PARTIAL", "DECLINED"))

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            assess_claim("fire", 0, 500_000, 90, 2)
        with self.assertRaises(ValueError):
            assess_claim("fire", 200_000, 0, 90, 2)
        with self.assertRaises(ValueError):
            assess_claim("fire", 200_000, 500_000, -1, 2)
        with self.assertRaises(ValueError):
            assess_claim("fire", 200_000, 500_000, 90, -1)
        with self.assertRaises(ValueError):
            assess_claim("earthquake", 200_000, 500_000, 90, 2)


class TestPolicySummary(unittest.TestCase):
    def test_each_cover_has_a_summary(self):
        for key in COVERS:
            summary = policy_summary(key)
            self.assertIn("DEMO policy", summary)
            self.assertIn("Waiting period", summary)
            self.assertIn("Excess", summary)
            self.assertIn("not real", summary.lower())

    def test_fire_summary_has_fire_terms(self):
        summary = policy_summary("fire")
        self.assertIn("14 days", summary)
        self.assertIn("₦10,000", summary)
        self.assertIn("₦250", summary)

    def test_unknown_cover_raises(self):
        with self.assertRaises(ValueError):
            policy_summary("earthquake")


class TestDemoLedger(unittest.TestCase):
    def test_ledger_has_six_traders(self):
        self.assertEqual(len(DEMO_LEDGER), 6)

    def test_every_demo_trader_is_labelled_demo(self):
        for trader in DEMO_LEDGER:
            with self.subTest(name=trader.name):
                self.assertIn("(DEMO)", trader.name)
                self.assertIn("(DEMO)", trader.market)

    def test_demo_markets_are_fictional(self):
        for trader in DEMO_LEDGER:
            with self.subTest(name=trader.name):
                self.assertIn(trader.market, ALLOWED_MARKETS)

    def test_demo_covers_are_known(self):
        for trader in DEMO_LEDGER:
            self.assertIn(trader.cover, COVERS)

    def test_demo_figures_are_positive(self):
        for trader in DEMO_LEDGER:
            self.assertGreater(trader.stall_value, 0)
            self.assertGreater(trader.days_covered, 0)
            self.assertGreater(trader.premiums_paid, 0)

    def test_ledger_claims_match_assessment(self):
        # Mama Adaeze: fire, 200,000 loss, approved, 190,000 payout.
        adaeze = DEMO_LEDGER[0]
        self.assertEqual(len(adaeze.claims), 1)
        self.assertEqual(adaeze.claims[0].status, "APPROVED")
        self.assertEqual(adaeze.claims[0].payout, 190_000)
        # Iya Bisi: theft loss below the excess, declined.
        bisi = DEMO_LEDGER[2]
        self.assertEqual(bisi.claims[0].status, "DECLINED")
        # Hajia Zainab: flood loss inside the waiting period, declined.
        zainab = DEMO_LEDGER[4]
        self.assertEqual(zainab.claims[0].status, "DECLINED")
        # Tunde Bakare: no claims.
        self.assertEqual(DEMO_LEDGER[5].claims, [])

    def test_ledger_summary_totals(self):
        summary = ledger_summary()
        self.assertEqual(summary.traders, 6)
        self.assertEqual(summary.total_premiums_paid, 351_900)
        self.assertEqual(summary.total_claims, 5)
        self.assertEqual(summary.total_paid_out, 1_415_000)
        self.assertEqual(summary.approved, 3)
        self.assertEqual(summary.partial, 0)
        self.assertEqual(summary.declined, 2)


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Mama Adaeze (DEMO)", result.stdout)
        self.assertIn("₦250", result.stdout)
        self.assertIn("APPROVED", result.stdout)
        self.assertIn("DEMO", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertTrue(data["demo"])
        self.assertEqual(data["quote"]["daily_premium"], 250)
        self.assertEqual(data["quote"]["cover_limit"], 400_000)
        self.assertEqual(data["claim"]["status"], "APPROVED")
        self.assertEqual(data["claim"]["payout"], 190_000)
        self.assertEqual(data["ledger"]["traders"], 6)

    def test_cli_quote_flags_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--quote",
             "--stall-value", "800000", "--cover", "flood"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("₦240", result.stdout)
        self.assertIn("₦560,000", result.stdout)

    def test_cli_claim_flags_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--claim",
             "--cover", "theft", "--loss", "15000",
             "--stall-value", "300000", "--days-since-start", "60",
             "--days-since-loss", "1"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("DECLINED", result.stdout)
        self.assertIn("excess", result.stdout)

    def test_cli_plans_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--plans"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Fire cover", result.stdout)
        self.assertIn("Flood cover", result.stdout)
        self.assertIn("Theft cover", result.stdout)

    def test_cli_ledger_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--ledger"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("₦351,900", result.stdout)
        self.assertIn("₦1,415,000", result.stdout)

    def test_cli_policy_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--policy", "fire"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Waiting period", result.stdout)

    def test_cli_invalid_cover_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--quote",
             "--stall-value", "500000", "--cover", "earthquake"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_cli_claim_missing_args_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--claim",
             "--cover", "fire"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
