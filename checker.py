"""MicroCover — pay-as-you-sell micro-insurance for market traders (DEMO).

What this tool does:
  1. Shows three DEMO coverage plans — fire, flood and theft — with
     a tiny daily premium rate, a cover limit, a waiting period and
     an excess (deductible), all in Naira.
  2. Gives a premium quote from the value of a trader's stall and
     the cover chosen, with the working shown step by step.
  3. Runs a claim through the DEMO policy terms: it checks the
     waiting period, the excess and the cover limit, and estimates
     the payout with the working shown.
  4. Keeps a DEMO ledger of fictional traders, the premiums they
     have paid and the claims they have made.
  5. Gives a plain-language summary of the DEMO policy, so a
     trader can see what is covered and what is not.

What it does NOT do: this is a demonstration of how micro-insurance
pricing and claims *could* work. There is no real insurer behind
it, no real cover is provided, no real money is collected and no
real claim can be paid. Every rate, limit, waiting period, excess,
trader, market and figure in the built-in data is fictional and
labelled DEMO. A quote here is not a price you can buy, and a
payout estimate here is not money anyone will receive. Real
micro-insurance needs a licensed insurer, real risk data and a
regulator-approved policy — none of which this tool has.

Premium formula (explained in full in ``quote``):
  daily premium  = stall value x daily rate for the cover
  weekly premium = daily premium x 7
  cover limit    = stall value x cover fraction,
                   capped at the plan's maximum cover

Claim payout (explained in full in ``assess_claim``):
  1. If the loss happened before the waiting period had passed,
     the claim is DECLINED — cover had not started yet.
  2. If the loss was reported more than 7 days after it happened,
     the claim is DECLINED — it was reported too late.
  3. If the loss is not more than the excess, the claim is
     DECLINED — the loss is below the excess, so the trader
     bears it.
  4. Otherwise the payout is the loss minus the excess, capped at
     the cover limit:
       payout = min(loss - excess, cover limit)
     If the cap bites, the claim is PARTIAL (paid up to the limit);
     otherwise it is APPROVED in full.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Money formatting
# ---------------------------------------------------------------------------


def format_naira(amount: int | float) -> str:
    """Format an amount as Naira, e.g. 250000 -> "₦250,000"."""
    return f"₦{int(round(amount)):,}"


# ---------------------------------------------------------------------------
# Coverage plans
# ---------------------------------------------------------------------------

COVERS = ("fire", "flood", "theft")

COVER_LABELS = {
    "fire": "Fire",
    "flood": "Flood",
    "theft": "Theft",
}

COVER_ALIASES = {
    "fire": "fire",
    "burn": "fire",
    "burning": "fire",
    "flood": "flood",
    "flooding": "flood",
    "water": "flood",
    "rain": "flood",
    "theft": "theft",
    "stealing": "theft",
    "stolen": "theft",
    "robbery": "theft",
    "burglary": "theft",
}


def normalise_cover(value: str | None) -> str:
    """Return the canonical cover key for a user-supplied value.

    Raises ValueError for anything that is not a recognised cover.
    """
    cleaned = str(value or "").strip().lower()
    if cleaned in COVER_ALIASES:
        return COVER_ALIASES[cleaned]
    raise ValueError(
        f"Unknown cover: {value!r}. Choose one of: "
        + ", ".join(COVERS)
        + "."
    )


@dataclass
class Plan:
    """One DEMO coverage plan (fictional rates and terms)."""

    cover: str  # canonical cover key, see COVERS
    daily_rate: float  # fraction of stall value charged per day
    cover_fraction: float  # cover limit as a fraction of stall value
    max_cover: int  # highest cover limit, in Naira
    waiting_days: int  # days after joining before cover starts
    excess: int  # amount the trader bears on every claim, in Naira
    what_it_covers: str  # plain-language description
    what_it_does_not_cover: str  # plain-language exclusions


# *** DEMO RATES AND TERMS — fictional, for demonstration only. ***
# These rates were invented for this project. They are not prices
# from any real insurer, and no real cover can be bought at them.
# A real micro-insurance premium would be set from real loss data,
# and a real policy would carry terms approved by a regulator.
PLANS: dict[str, Plan] = {
    "fire": Plan(
        cover="fire",
        daily_rate=0.0005,  # 0.05% of stall value per day
        cover_fraction=0.80,
        max_cover=2_000_000,
        waiting_days=14,
        excess=10_000,
        what_it_covers=(
            "Fire that damages or destroys your stall and the goods "
            "in it — including fire that spreads from a neighbouring "
            "stall."
        ),
        what_it_does_not_cover=(
            "Fire you started on purpose; fire from illegal "
            "electrical connections you installed yourself; goods "
            "you had already removed from the stall."
        ),
    ),
    "flood": Plan(
        cover="flood",
        daily_rate=0.0003,  # 0.03% of stall value per day
        cover_fraction=0.70,
        max_cover=1_500_000,
        waiting_days=21,
        excess=15_000,
        what_it_covers=(
            "Flood water that damages or destroys your stall and the "
            "goods in it — including heavy rain flooding the market."
        ),
        what_it_does_not_cover=(
            "Damage from a leaking roof you knew about and did not "
            "repair; goods stored on the ground when raised shelves "
            "were available; flood from a burst pipe inside your own "
            "stall."
        ),
    ),
    "theft": Plan(
        cover="theft",
        daily_rate=0.0004,  # 0.04% of stall value per day
        cover_fraction=0.60,
        max_cover=1_000_000,
        waiting_days=30,
        excess=20_000,
        what_it_covers=(
            "Goods stolen from your locked stall overnight, or taken "
            "by force while you were trading — once the theft has "
            "been reported to the market authorities."
        ),
        what_it_does_not_cover=(
            "Goods you left unlocked or unattended in the open; "
            "money or phones kept in the stall; theft by someone "
            "who works for you; theft you did not report within "
            "7 days."
        ),
    ),
}

# A claim reported more than this many days after the loss is
# declined for late reporting (DEMO policy term).
REPORT_DEADLINE_DAYS = 7


def plan_for(cover: str) -> Plan:
    """Return the DEMO plan for one cover key.

    Raises ValueError for an unknown cover.
    """
    return PLANS[normalise_cover(cover)]


# ---------------------------------------------------------------------------
# Premium quote
# ---------------------------------------------------------------------------


@dataclass
class Quote:
    """A premium quote for one stall and one cover."""

    stall_value: int  # value of the trader's stall and goods, Naira
    cover: str  # canonical cover key
    daily_premium: int  # Naira per day
    weekly_premium: int  # Naira per week (daily x 7)
    monthly_premium: int  # Naira per 30 days (daily x 30)
    cover_limit: int  # most the plan would pay on one claim, Naira
    waiting_days: int
    excess: int
    working: str  # step-by-step explanation of the figures


def quote(stall_value: int, cover: str) -> Quote:
    """Quote a DEMO premium for a stall value and a cover.

    daily premium  = stall value x the plan's daily rate
    weekly premium = daily premium x 7
    monthly premium = daily premium x 30
    cover limit    = stall value x the plan's cover fraction,
                     capped at the plan's maximum cover

    Raises ValueError for a non-positive stall value or an unknown
    cover.
    """
    if not isinstance(stall_value, (int, float)) \
            or isinstance(stall_value, bool):
        raise ValueError(
            f"Stall value must be a number, got {stall_value!r}."
        )
    if stall_value <= 0:
        raise ValueError(
            f"Stall value must be more than ₦0, got {stall_value!r}."
        )
    plan = plan_for(cover)
    stall_value = int(stall_value)

    daily = int(round(stall_value * plan.daily_rate))
    weekly = daily * 7
    monthly = daily * 30
    uncapped = int(round(stall_value * plan.cover_fraction))
    limit = min(uncapped, plan.max_cover)
    capped_note = (
        f" — capped at the plan maximum of "
        f"{format_naira(plan.max_cover)}"
        if uncapped > plan.max_cover
        else ""
    )

    working = (
        f"Stall value {format_naira(stall_value)} x daily rate "
        f"{plan.daily_rate * 100:.2f}% = {format_naira(daily)} per day. "
        f"Weekly: {format_naira(daily)} x 7 = {format_naira(weekly)}. "
        f"Monthly (30 days): {format_naira(daily)} x 30 = "
        f"{format_naira(monthly)}. Cover limit: "
        f"{format_naira(stall_value)} x {plan.cover_fraction * 100:.0f}% "
        f"= {format_naira(uncapped)}{capped_note}, so the most this "
        f"plan would pay on one claim is {format_naira(limit)}. "
        f"Cover starts {plan.waiting_days} days after you join, and "
        f"you bear the first {format_naira(plan.excess)} of any loss "
        f"(the excess). (DEMO rates)"
    )
    return Quote(
        stall_value=stall_value,
        cover=plan.cover,
        daily_premium=daily,
        weekly_premium=weekly,
        monthly_premium=monthly,
        cover_limit=limit,
        waiting_days=plan.waiting_days,
        excess=plan.excess,
        working=working,
    )


# ---------------------------------------------------------------------------
# Claim assessment
# ---------------------------------------------------------------------------

CLAIM_STATUSES = ("APPROVED", "PARTIAL", "DECLINED")

STATUS_LABELS = {
    "APPROVED": "Approved — paid in full",
    "PARTIAL": "Partly approved — paid up to the cover limit",
    "DECLINED": "Declined — nothing is paid",
}


@dataclass
class Claim:
    """One claim assessed against the DEMO policy terms."""

    cover: str  # canonical cover key
    loss: int  # value of the loss, in Naira
    days_since_start: int  # days from joining to the loss
    days_since_loss: int  # days from the loss to the report
    cover_limit: int  # cover limit for this claim, in Naira
    excess: int  # excess applied, in Naira
    payout: int  # Naira estimated to be paid (0 if declined)
    status: str  # APPROVED / PARTIAL / DECLINED
    reason: str  # plain-language explanation, with the working
    checks: list[str] = field(default_factory=list)


def assess_claim(cover: str, loss: int, stall_value: int,
                 days_since_start: int, days_since_loss: int) -> Claim:
    """Assess a claim against the DEMO policy terms.

    The checks run in order, and the first failure decides the
    claim:
      1. Waiting period — if the loss happened before the plan's
         waiting period had passed, cover had not started yet.
      2. Late reporting — if the loss was reported more than
         7 days after it happened, the claim is too late.
      3. Excess — if the loss is not more than the excess, the
         trader bears the whole loss.
      4. Cover limit — payout is the loss minus the excess, capped
         at the cover limit. If the cap bites, the claim is
         PARTIAL; otherwise it is APPROVED in full.

    Raises ValueError for an unknown cover, a non-positive loss or
    stall value, or negative day counts.
    """
    plan = plan_for(cover)
    if loss <= 0:
        raise ValueError(f"Loss must be more than ₦0, got {loss!r}.")
    if stall_value <= 0:
        raise ValueError(
            f"Stall value must be more than ₦0, got {stall_value!r}."
        )
    if days_since_start < 0:
        raise ValueError(
            "Days since joining cannot be negative, "
            f"got {days_since_start!r}."
        )
    if days_since_loss < 0:
        raise ValueError(
            "Days since the loss cannot be negative, "
            f"got {days_since_loss!r}."
        )

    limit = min(int(round(stall_value * plan.cover_fraction)),
                plan.max_cover)
    checks: list[str] = []

    # 1. Waiting period.
    if days_since_start < plan.waiting_days:
        checks.append(
            f"Waiting period: FAILED — the loss happened "
            f"{days_since_start} days after joining, but "
            f"{COVER_LABELS[plan.cover]} cover only starts after "
            f"{plan.waiting_days} days."
        )
        return Claim(
            cover=plan.cover, loss=int(loss),
            days_since_start=days_since_start,
            days_since_loss=days_since_loss,
            cover_limit=limit, excess=plan.excess, payout=0,
            status="DECLINED",
            reason=(
                f"DECLINED: the loss happened {days_since_start} days "
                f"after joining, inside the {plan.waiting_days}-day "
                f"waiting period, so cover had not started yet. "
                f"Nothing is paid. (DEMO policy term)"
            ),
            checks=checks,
        )
    checks.append(
        f"Waiting period: passed — {days_since_start} days after "
        f"joining, cover started after {plan.waiting_days} days."
    )

    # 2. Late reporting.
    if days_since_loss > REPORT_DEADLINE_DAYS:
        checks.append(
            f"Reporting deadline: FAILED — reported "
            f"{days_since_loss} days after the loss, but claims must "
            f"be reported within {REPORT_DEADLINE_DAYS} days."
        )
        return Claim(
            cover=plan.cover, loss=int(loss),
            days_since_start=days_since_start,
            days_since_loss=days_since_loss,
            cover_limit=limit, excess=plan.excess, payout=0,
            status="DECLINED",
            reason=(
                f"DECLINED: the loss was reported {days_since_loss} "
                f"days after it happened, past the "
                f"{REPORT_DEADLINE_DAYS}-day reporting deadline. "
                f"Nothing is paid. (DEMO policy term)"
            ),
            checks=checks,
        )
    checks.append(
        f"Reporting deadline: passed — reported {days_since_loss} "
        f"day(s) after the loss, within the "
        f"{REPORT_DEADLINE_DAYS}-day deadline."
    )

    # 3. Excess.
    if loss <= plan.excess:
        checks.append(
            f"Excess: FAILED — the loss of {format_naira(loss)} is "
            f"not more than the excess of "
            f"{format_naira(plan.excess)}, so the trader bears it."
        )
        return Claim(
            cover=plan.cover, loss=int(loss),
            days_since_start=days_since_start,
            days_since_loss=days_since_loss,
            cover_limit=limit, excess=plan.excess, payout=0,
            status="DECLINED",
            reason=(
                f"DECLINED: the loss of {format_naira(loss)} is not "
                f"more than the excess of "
                f"{format_naira(plan.excess)}. On this DEMO policy "
                f"the trader bears the first "
                f"{format_naira(plan.excess)} of any loss, so nothing "
                f"is paid."
            ),
            checks=checks,
        )
    checks.append(
        f"Excess: passed — the loss of {format_naira(loss)} is more "
        f"than the excess of {format_naira(plan.excess)}."
    )

    # 4. Payout, capped at the cover limit.
    after_excess = int(loss) - plan.excess
    if after_excess > limit:
        checks.append(
            f"Cover limit: capped — {format_naira(after_excess)} "
            f"(loss minus excess) is more than the cover limit of "
            f"{format_naira(limit)}."
        )
        return Claim(
            cover=plan.cover, loss=int(loss),
            days_since_start=days_since_start,
            days_since_loss=days_since_loss,
            cover_limit=limit, excess=plan.excess, payout=limit,
            status="PARTIAL",
            reason=(
                f"PARTIAL: {format_naira(loss)} loss minus "
                f"{format_naira(plan.excess)} excess = "
                f"{format_naira(after_excess)}, but the cover limit "
                f"is {format_naira(limit)}, so the payout is capped "
                f"at {format_naira(limit)}. The remaining "
                f"{format_naira(after_excess - limit)} is not paid. "
                f"(DEMO policy term)"
            ),
            checks=checks,
        )
    checks.append(
        f"Cover limit: passed — {format_naira(after_excess)} (loss "
        f"minus excess) is within the cover limit of "
        f"{format_naira(limit)}."
    )
    return Claim(
        cover=plan.cover, loss=int(loss),
        days_since_start=days_since_start,
        days_since_loss=days_since_loss,
        cover_limit=limit, excess=plan.excess, payout=after_excess,
        status="APPROVED",
        reason=(
            f"APPROVED: {format_naira(loss)} loss minus "
            f"{format_naira(plan.excess)} excess = "
            f"{format_naira(after_excess)}, within the cover limit "
            f"of {format_naira(limit)}, so the full "
            f"{format_naira(after_excess)} is paid. (DEMO estimate — "
            f"no real money is paid by this tool.)"
        ),
        checks=checks,
    )


# ---------------------------------------------------------------------------
# Plain-language policy summary
# ---------------------------------------------------------------------------


def policy_summary(cover: str) -> str:
    """Return a plain-language summary of one DEMO plan.

    Raises ValueError for an unknown cover.
    """
    plan = plan_for(cover)
    label = COVER_LABELS[plan.cover]
    return (
        f"{label} cover (DEMO policy — fictional terms, not real "
        f"insurance).\n"
        f"What it covers: {plan.what_it_covers}\n"
        f"What it does NOT cover: {plan.what_it_does_not_cover}\n"
        f"Daily premium: {plan.daily_rate * 100:.2f}% of your stall "
        f"value per day — for example, a {format_naira(500_000)} "
        f"stall costs "
        f"{format_naira(int(round(500_000 * plan.daily_rate)))} a day.\n"
        f"Most it pays on one claim: {plan.cover_fraction * 100:.0f}% "
        f"of your stall value, up to {format_naira(plan.max_cover)}.\n"
        f"Waiting period: cover starts {plan.waiting_days} days after "
        f"you join. Losses before that are not paid.\n"
        f"Excess: you bear the first {format_naira(plan.excess)} of "
        f"any loss — the payout is the loss minus the excess.\n"
        f"Report a loss within {REPORT_DEADLINE_DAYS} days, or the "
        f"claim is declined.\n"
        f"You pay only for the days you are covered — stop paying, "
        f"and cover stops the next day. No real cover is provided "
        f"by this demonstration."
    )


# ---------------------------------------------------------------------------
# DEMO ledger (fictional traders)
# ---------------------------------------------------------------------------


@dataclass
class LedgerTrader:
    """One fictional trader in the DEMO ledger."""

    name: str  # always ends with "(DEMO)" — fictional, invented name
    market: str  # fictional market name
    stall_value: int  # Naira (demo figure)
    cover: str  # canonical cover key
    days_covered: int  # days of cover paid for (demo figure)
    premiums_paid: int  # total premiums paid, Naira (demo figure)
    claims: list[Claim] = field(default_factory=list)

    @property
    def total_paid_out(self) -> int:
        return sum(c.payout for c in self.claims)

    @property
    def claims_count(self) -> int:
        return len(self.claims)


# *** DEMO LEDGER — fictional traders for demonstration only. ***
# These traders do not exist, their names and markets were invented,
# and every premium and claim figure is made up. The market towns
# (Keffi, Abuja, Lafia) are real places used only to make the demo
# feel concrete; no real market or person in any of them is named.
DEMO_LEDGER: list[LedgerTrader] = [
    LedgerTrader(
        name="Mama Adaeze (DEMO)",
        market="Unity Market (DEMO), Keffi",
        stall_value=500_000,
        cover="fire",
        days_covered=120,
        premiums_paid=30_000,
        claims=[
            assess_claim("fire", 200_000, 500_000, 90, 2),
        ],
    ),
    LedgerTrader(
        name="Mallam Sani (DEMO)",
        market="Unity Market (DEMO), Keffi",
        stall_value=800_000,
        cover="flood",
        days_covered=200,
        premiums_paid=48_000,
        claims=[
            assess_claim("flood", 350_000, 800_000, 150, 3),
        ],
    ),
    LedgerTrader(
        name="Iya Bisi (DEMO)",
        market="Riverside Market (DEMO), Abuja",
        stall_value=300_000,
        cover="theft",
        days_covered=90,
        premiums_paid=10_800,
        claims=[
            assess_claim("theft", 15_000, 300_000, 60, 1),
        ],
    ),
    LedgerTrader(
        name="Emeka Okafor (DEMO)",
        market="Riverside Market (DEMO), Abuja",
        stall_value=1_200_000,
        cover="fire",
        days_covered=365,
        premiums_paid=219_000,
        claims=[
            assess_claim("fire", 900_000, 1_200_000, 300, 1),
        ],
    ),
    LedgerTrader(
        name="Hajia Zainab (DEMO)",
        market="Central Market (DEMO), Lafia",
        stall_value=450_000,
        cover="flood",
        days_covered=60,
        premiums_paid=8_100,
        claims=[
            assess_claim("flood", 100_000, 450_000, 10, 2),
        ],
    ),
    LedgerTrader(
        name="Tunde Bakare (DEMO)",
        market="Central Market (DEMO), Lafia",
        stall_value=600_000,
        cover="theft",
        days_covered=150,
        premiums_paid=36_000,
        claims=[],
    ),
]


@dataclass
class LedgerSummary:
    """Totals across the DEMO ledger."""

    traders: int
    total_premiums_paid: int
    total_claims: int
    total_paid_out: int
    approved: int
    partial: int
    declined: int


def ledger_summary() -> LedgerSummary:
    """Summarise the DEMO ledger: premiums in, claims out."""
    total_premiums = sum(t.premiums_paid for t in DEMO_LEDGER)
    all_claims = [c for t in DEMO_LEDGER for c in t.claims]
    return LedgerSummary(
        traders=len(DEMO_LEDGER),
        total_premiums_paid=total_premiums,
        total_claims=len(all_claims),
        total_paid_out=sum(c.payout for c in all_claims),
        approved=sum(1 for c in all_claims if c.status == "APPROVED"),
        partial=sum(1 for c in all_claims if c.status == "PARTIAL"),
        declined=sum(1 for c in all_claims if c.status == "DECLINED"),
    )
