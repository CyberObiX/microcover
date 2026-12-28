# MicroCover

A small tool that shows how pay-as-you-sell micro-insurance could
work for market traders — a tiny daily premium, paid only for the
days you are covered, and a payout when fire, flood or theft takes
a stall.

## The problem

A market trader can lose everything in one night: a fire spreads
from the next stall, heavy rain floods the market, thieves break
in. The trader has no savings to rebuild and no insurance, because
ordinary insurance is priced for businesses with offices and
annual premiums — not for someone who sells from a stall and earns
day by day. Micro-insurance is meant to close that gap: cover
bought a day at a time, for a few hundred Naira, with a payout
that gets the trader trading again.

This tool shows how such a product would work: pick a cover (fire,
flood or theft), get a premium quote from the value of the stall,
report a loss and see how the claim is assessed against the policy
terms — waiting period, excess and cover limit — with the working
shown at every step. It also keeps a demo ledger of fictional
traders, the premiums they have paid and the claims they have
made, and gives a plain-language summary of the policy, so a
trader can see what is covered and what is not.

## What it checks

| Check | Why it matters |
| --- | --- |
| Cover plans | Fire, flood and theft — each with a daily rate, a cover limit, a waiting period and an excess |
| Premium quote | From the stall value and the cover chosen, with the working shown |
| Claim assessment | Reports a loss and checks it against the policy terms in order: waiting period, reporting deadline, excess, cover limit |
| Payout estimate | Loss minus excess, capped at the cover limit, with the working shown |
| DEMO ledger | Six fictional traders, their premiums paid and their claims |
| Policy summary | Plain-language summary of one plan — what it covers, what it does not, and the terms |

The premium is transparent: **daily premium = stall value ×
daily rate**. Weekly is daily × 7, monthly is daily × 30. The
cover limit is **stall value × cover fraction, capped at the
plan's maximum**.

The claim is assessed in order, and the first failed check
decides it:

1. **Waiting period** — if the loss happened before the waiting
   period had passed, cover had not started yet: DECLINED.
2. **Reporting deadline** — if the loss was reported more than 7
   days after it happened: DECLINED.
3. **Excess** — if the loss is not more than the excess, the
   trader bears the whole loss: DECLINED.
4. **Cover limit** — payout = loss − excess, capped at the cover
   limit. If the cap bites, the claim is PARTIAL; otherwise it is
   APPROVED in full.

DEMO rates and terms:

| Cover | Daily rate | Cover limit | Waiting period | Excess |
| --- | --- | --- | --- | --- |
| Fire | 0.05% of stall value | 80% of stall value, up to ₦2,000,000 | 14 days | ₦10,000 |
| Flood | 0.03% of stall value | 70% of stall value, up to ₦1,500,000 | 21 days | ₦15,000 |
| Theft | 0.04% of stall value | 60% of stall value, up to ₦1,000,000 | 30 days | ₦20,000 |

Example — a ₦500,000 stall: fire ₦250/day (₦1,750/week, cover up
to ₦400,000), flood ₦150/day (₦1,050/week, cover up to
₦350,000), theft ₦200/day (₦1,400/week, cover up to ₦300,000).

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/microcover.git
cd microcover
```

## Run

**Command line — the built-in DEMO example (plans, quote, claim and ledger):**

```bash
python cli.py --example
```

**Command line — your own quote or claim:**

```bash
python cli.py --plans
python cli.py --quote --stall-value 500000 --cover fire
python cli.py --claim --cover flood --loss 350000 --stall-value 800000 --days-since-start 150 --days-since-loss 3
python cli.py --ledger
python cli.py --policy fire
```

**Command line — interactive (prompts for everything):**

```bash
python cli.py
```

**Command line — JSON output (quote and claim):**

```bash
python cli.py --example --json
python cli.py --quote --stall-value 800000 --cover flood --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8029
```

## Example

```bash
$ python cli.py --quote --stall-value 500000 --cover fire

Premium quote — Fire cover (DEMO rates)
================================================================
Stall value:    ₦500,000
Daily premium:  ₦250
Weekly premium: ₦1,750
Monthly premium (30 days): ₦7,500
Cover limit:    ₦400,000
Waiting period: 14 days after joining
Excess:         you bear the first ₦10,000 of any loss

Working: Stall value ₦500,000 x daily rate 0.05% = ₦250 per day. Weekly: ₦250 x 7 = ₦1,750. Monthly (30 days): ₦250 x 30 = ₦7,500. Cover limit: ₦500,000 x 80% = ₦400,000, so the most this plan would pay on one claim is ₦400,000. Cover starts 14 days after you join, and you bear the first ₦10,000 of any loss (the excess). (DEMO rates)

This is a DEMO quote at fictional rates — not a price you can buy, and no real cover is provided.
```

```bash
$ python cli.py --claim --cover fire --loss 200000 --stall-value 500000 --days-since-start 90 --days-since-loss 2

Claim assessment — Fire cover (DEMO policy terms)
================================================================
Loss reported:      ₦200,000
Days since joining: 90 (waiting period 14 days)
Days since loss:    2 (report within 7 days)
Excess:             ₦10,000
Cover limit:        ₦400,000

Checks:
  - Waiting period: passed — 90 days after joining, cover started after 14 days.
  - Reporting deadline: passed — reported 2 day(s) after the loss, within the 7-day deadline.
  - Excess: passed — the loss of ₦200,000 is more than the excess of ₦10,000.
  - Cover limit: passed — ₦190,000 (loss minus excess) is within the cover limit of ₦400,000.

Result: APPROVED — estimated payout ₦190,000
APPROVED: ₦200,000 loss minus ₦10,000 excess = ₦190,000, within the cover limit of ₦400,000, so the full ₦190,000 is paid. (DEMO estimate — no real money is paid by this tool.)

DEMO estimate only — no real money is paid by this tool.
```

The DEMO ledger's six fictional traders have paid ₦351,900 in
premiums between them and made 5 claims — 3 approved, 0 partial,
2 declined — with ₦1,415,000 paid out in DEMO estimates. The two
declines show the terms working: one loss fell below the theft
excess (₦15,000 loss against a ₦20,000 excess), and one flood
loss happened 10 days after joining, inside the 21-day waiting
period.

All traders, markets, premiums, claims and rates in the examples
are fictional DEMO data. No real insurer, market or person is
named.

## Project structure

```
microcover/
├── checker.py             # micro-insurance engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8029)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **It is not real insurance.** There is no insurer behind this
  tool, no policy is issued, no real cover is provided, no real
  money is collected and no real claim can be paid. A quote here
  is not a price you can buy, and a payout estimate here is not
  money anyone will receive.
- **There is no live data source.** No insurer, regulator or
  market publishes real micro-insurance rates, loss data or claim
  outcomes that this tool could query, so it cannot price real
  risk. It works only from its own built-in rates and terms.
- **All data is fictional DEMO data.** The three plans, their
  rates, limits, waiting periods and excesses, the six traders,
  their markets, premiums and claims were invented for this
  project so the pricing and claims logic can be demonstrated and
  tested. No real insurer, market or person is named anywhere in
  this project.
- **It cannot pay a real claim**, collect a real premium, or
  enrol a real trader. A real micro-insurance product needs a
  licensed insurer, real loss data to set the rates, a
  regulator-approved policy, and a way to pay claims — none of
  which this tool has.
- **It cannot judge a real loss.** The claim assessment checks
  only the numbers you type against the DEMO terms. A real claim
  needs proof of the loss, a visit or a photo, and a human
  assessor — this tool does none of that, and an APPROVED result
  here is only an estimate from made-up terms.
- **It is not financial or insurance advice.** The DEMO rates are
  not a recommendation of what a premium should be, and the
  plain-language summaries are explanations of fictional terms,
  not advice on what cover to buy. Anyone buying real cover
  should compare real policies from licensed insurers.

## Notes and limits

- The premium is a simple, explained formula (stall value × daily
  rate). Real premiums would be set from real loss data — how
  often stalls actually burn or flood, and how much is lost —
  which varies by market, season and construction, and which this
  tool does not have.
- The claim rules are deliberately simple (waiting period, 7-day
  reporting deadline, excess, cover limit). Real policies carry
  more terms: proof of loss, fraud checks, exclusions for
  negligence, and limits on how often you can claim.
- The DEMO ledger is a snapshot, not a business: in it, payouts
  (₦1,415,000) are far higher than premiums collected (₦351,900),
  which would bankrupt a real insurer. A real product would need
  rates set from real loss data, many more paying traders, and
  reinsurance behind it.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
```

