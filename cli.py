"""Command-line interface for MicroCover.

Usage:
    python cli.py --example
    python cli.py --plans
    python cli.py --quote --stall-value 500000 --cover fire
    python cli.py --claim --cover flood --loss 350000 --stall-value 800000 \
        --days-since-start 150 --days-since-loss 3
    python cli.py --ledger
    python cli.py --policy fire
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

All rates, limits, traders, markets and figures are fictional DEMO
data. This tool is a demonstration of how micro-insurance pricing
and claims could work — it is not a real insurance product, no
real cover is provided, and no real claim can be paid.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    COVER_LABELS,
    COVERS,
    DEMO_LEDGER,
    PLANS,
    REPORT_DEADLINE_DAYS,
    Claim,
    Quote,
    assess_claim,
    format_naira,
    ledger_summary,
    normalise_cover,
    plan_for,
    policy_summary,
    quote,
)


def _print_plans() -> None:
    print("\nMicroCover DEMO plans (fictional rates — not real prices)")
    print("=" * 64)
    for key in COVERS:
        plan = PLANS[key]
        print(f"\n{COVER_LABELS[key]} cover")
        print(f"  Daily rate: {plan.daily_rate * 100:.2f}% of stall "
              f"value per day")
        print(f"  Cover limit: {plan.cover_fraction * 100:.0f}% of "
              f"stall value, up to {format_naira(plan.max_cover)}")
        print(f"  Waiting period: {plan.waiting_days} days after "
              f"joining")
        print(f"  Excess: you bear the first "
              f"{format_naira(plan.excess)} of any loss")
        print(f"  Covers: {plan.what_it_covers}")
        print(f"  Does NOT cover: {plan.what_it_does_not_cover}")
    print("\nExample — a ₦500,000 stall:")
    for key in COVERS:
        q = quote(500_000, key)
        print(f"  {COVER_LABELS[key]:6s} {format_naira(q.daily_premium)}"
              f"/day, {format_naira(q.weekly_premium)}/week, cover up "
              f"to {format_naira(q.cover_limit)}")


def _print_quote(result: Quote) -> None:
    print(f"\nPremium quote — {COVER_LABELS[result.cover]} cover "
          f"(DEMO rates)")
    print("=" * 64)
    print(f"Stall value:    {format_naira(result.stall_value)}")
    print(f"Daily premium:  {format_naira(result.daily_premium)}")
    print(f"Weekly premium: {format_naira(result.weekly_premium)}")
    print(f"Monthly premium (30 days): "
          f"{format_naira(result.monthly_premium)}")
    print(f"Cover limit:    {format_naira(result.cover_limit)}")
    print(f"Waiting period: {result.waiting_days} days after joining")
    print(f"Excess:         you bear the first "
          f"{format_naira(result.excess)} of any loss")
    print(f"\nWorking: {result.working}")
    print("\nThis is a DEMO quote at fictional rates — not a price "
          "you can buy, and no real cover is provided.")


def _print_claim(result: Claim) -> None:
    print(f"\nClaim assessment — {COVER_LABELS[result.cover]} cover "
          f"(DEMO policy terms)")
    print("=" * 64)
    print(f"Loss reported:      {format_naira(result.loss)}")
    print(f"Days since joining: {result.days_since_start} "
          f"(waiting period {plan_for(result.cover).waiting_days} days)")
    print(f"Days since loss:    {result.days_since_loss} "
          f"(report within {REPORT_DEADLINE_DAYS} days)")
    print(f"Excess:             {format_naira(result.excess)}")
    print(f"Cover limit:        {format_naira(result.cover_limit)}")
    print("\nChecks:")
    for check in result.checks:
        print(f"  - {check}")
    print(f"\nResult: {result.status} — estimated payout "
          f"{format_naira(result.payout)}")
    print(f"{result.reason}")
    if result.status != "DECLINED":
        print("\nDEMO estimate only — no real money is paid by this "
              "tool.")


def _print_ledger() -> None:
    summary = ledger_summary()
    print("\nMicroCover DEMO ledger — fictional traders only")
    print("=" * 64)
    for trader in DEMO_LEDGER:
        print(f"\n{trader.name} — {trader.market}")
        print(f"  Stall value: {format_naira(trader.stall_value)} | "
              f"Cover: {COVER_LABELS[trader.cover]} | Days covered: "
              f"{trader.days_covered}")
        print(f"  Premiums paid: {format_naira(trader.premiums_paid)}")
        if not trader.claims:
            print("  Claims: none")
        for claim in trader.claims:
            print(f"  Claim: {COVER_LABELS[claim.cover]} loss "
                  f"{format_naira(claim.loss)} — {claim.status}, "
                  f"payout {format_naira(claim.payout)}")
            print(f"    {claim.reason}")
        print(f"  Total paid out: "
              f"{format_naira(trader.total_paid_out)}")
    print("\nLedger totals (DEMO):")
    print(f"  Traders: {summary.traders}")
    print(f"  Total premiums paid: "
          f"{format_naira(summary.total_premiums_paid)}")
    print(f"  Total claims: {summary.total_claims} "
          f"({summary.approved} approved, {summary.partial} partial, "
          f"{summary.declined} declined)")
    print(f"  Total paid out: {format_naira(summary.total_paid_out)}")
    print("\nAll traders, markets, premiums and claims are fictional "
          "DEMO figures.")


def _print_policy(cover: str) -> None:
    print(f"\nPolicy summary — {COVER_LABELS[normalise_cover(cover)]} "
          f"(DEMO)")
    print("=" * 64)
    print(policy_summary(cover))


def _quote_json(result: Quote) -> dict:
    return {
        "stall_value": result.stall_value,
        "cover": result.cover,
        "cover_label": COVER_LABELS[result.cover],
        "daily_premium": result.daily_premium,
        "weekly_premium": result.weekly_premium,
        "monthly_premium": result.monthly_premium,
        "cover_limit": result.cover_limit,
        "waiting_days": result.waiting_days,
        "excess": result.excess,
        "working": result.working,
        "demo": True,
    }


def _claim_json(result: Claim) -> dict:
    return {
        "cover": result.cover,
        "cover_label": COVER_LABELS[result.cover],
        "loss": result.loss,
        "days_since_start": result.days_since_start,
        "days_since_loss": result.days_since_loss,
        "cover_limit": result.cover_limit,
        "excess": result.excess,
        "payout": result.payout,
        "status": result.status,
        "reason": result.reason,
        "checks": result.checks,
        "demo": True,
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _ask_int(prompt: str) -> int:
    while True:
        raw = _ask(prompt)
        try:
            value = int(raw.replace(",", ""))
        except ValueError:
            print("Please enter a whole number, e.g. 500000.")
            continue
        return value


def _interactive() -> None:
    print("What do you want to do? (DEMO data — fictional rates "
          "and traders only)\n")
    print("  1 — See the cover plans")
    print("  2 — Get a premium quote")
    print("  3 — Report a loss and assess a claim")
    print("  4 — See the DEMO ledger of traders")
    print("  5 — Read a plain-language policy summary")
    choice = _ask("\nChoose 1–5: ")
    if choice == "1":
        _print_plans()
    elif choice == "2":
        stall = _ask_int("Stall value in Naira (e.g. 500000): ")
        cover = _ask("Cover — fire, flood or theft: ")
        _print_quote(quote(stall, cover))
    elif choice == "3":
        cover = _ask("Cover — fire, flood or theft: ")
        loss = _ask_int("Loss in Naira (e.g. 200000): ")
        stall = _ask_int("Stall value in Naira (e.g. 500000): ")
        start = _ask_int("Days since you joined (e.g. 90): ")
        since = _ask_int("Days since the loss happened (e.g. 2): ")
        _print_claim(assess_claim(cover, loss, stall, start, since))
    elif choice == "4":
        _print_ledger()
    elif choice == "5":
        cover = _ask("Cover — fire, flood or theft: ")
        _print_policy(cover)
    else:
        print(f"Unknown choice: {choice!r}. Choose 1–5.")
        raise SystemExit(2)


def _example() -> None:
    """The DEMO example: plans, a quote, a claim, the ledger."""
    _print_plans()
    _print_quote(quote(500_000, "fire"))
    _print_claim(assess_claim("fire", 200_000, 500_000, 90, 2))
    _print_ledger()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MicroCover — pay-as-you-sell micro-insurance "
                    "for market traders (DEMO). All rates, limits, "
                    "traders and figures are fictional; no real "
                    "cover is provided."
    )
    parser.add_argument("--plans", action="store_true",
                        help="Show the three DEMO cover plans")
    parser.add_argument("--quote", action="store_true",
                        help="Get a DEMO premium quote")
    parser.add_argument("--claim", action="store_true",
                        help="Assess a DEMO claim")
    parser.add_argument("--ledger", action="store_true",
                        help="Show the DEMO ledger of fictional traders")
    parser.add_argument("--policy",
                        help="Plain-language policy summary for a "
                             "cover: fire, flood or theft")
    parser.add_argument("--stall-value", type=int,
                        help="Stall value in Naira (for --quote and "
                             "--claim)")
    parser.add_argument("--cover",
                        help="Cover: fire, flood or theft")
    parser.add_argument("--loss", type=int,
                        help="Loss in Naira (for --claim)")
    parser.add_argument("--days-since-start", type=int,
                        help="Days from joining to the loss "
                             "(for --claim)")
    parser.add_argument("--days-since-loss", type=int,
                        help="Days from the loss to the report "
                             "(for --claim)")
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in DEMO example: plans, "
                             "quote, claim and ledger")
    parser.add_argument("--interactive", action="store_true",
                        help="Choose what to do interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON "
                             "(quote and claim only)")
    args = parser.parse_args(argv)

    try:
        if args.example:
            if args.json:
                data = {
                    "demo": True,
                    "plans": [
                        {
                            "cover": key,
                            "daily_rate": PLANS[key].daily_rate,
                            "cover_fraction":
                                PLANS[key].cover_fraction,
                            "max_cover": PLANS[key].max_cover,
                            "waiting_days": PLANS[key].waiting_days,
                            "excess": PLANS[key].excess,
                        }
                        for key in COVERS
                    ],
                    "quote": _quote_json(quote(500_000, "fire")),
                    "claim": _claim_json(
                        assess_claim("fire", 200_000, 500_000, 90, 2)),
                    "ledger": {
                        "traders": len(DEMO_LEDGER),
                        "total_premiums_paid":
                            ledger_summary().total_premiums_paid,
                        "total_claims": ledger_summary().total_claims,
                        "total_paid_out":
                            ledger_summary().total_paid_out,
                    },
                }
                print(json.dumps(data, indent=2))
            else:
                _example()
        elif args.interactive or len(sys.argv) == 1:
            _interactive()
        elif args.plans:
            _print_plans()
        elif args.quote:
            if args.stall_value is None or args.cover is None:
                print("Error: --quote needs --stall-value and --cover.")
                return 2
            result = quote(args.stall_value, args.cover)
            if args.json:
                print(json.dumps(_quote_json(result), indent=2))
            else:
                _print_quote(result)
        elif args.claim:
            missing = [name for name, value in (
                ("--stall-value", args.stall_value),
                ("--cover", args.cover),
                ("--loss", args.loss),
                ("--days-since-start", args.days_since_start),
                ("--days-since-loss", args.days_since_loss),
            ) if value is None]
            if missing:
                print(f"Error: --claim needs {' '.join(missing)}.")
                return 2
            result = assess_claim(args.cover, args.loss,
                                  args.stall_value,
                                  args.days_since_start,
                                  args.days_since_loss)
            if args.json:
                print(json.dumps(_claim_json(result), indent=2))
            else:
                _print_claim(result)
        elif args.ledger:
            _print_ledger()
        elif args.policy:
            _print_policy(args.policy)
        else:
            parser.print_help()
            return 2
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
