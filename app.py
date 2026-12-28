"""Web UI for MicroCover (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8029
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. All
rates, limits, traders, markets and figures are fictional DEMO
data — this tool is a demonstration of how micro-insurance pricing
and claims could work. It is not a real insurance product, no real
cover is provided, and no real claim can be paid.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import (
    COVER_LABELS,
    COVERS,
    DEMO_LEDGER,
    PLANS,
    REPORT_DEADLINE_DAYS,
    assess_claim,
    format_naira,
    ledger_summary,
    policy_summary,
    quote,
)

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>MicroCover — pay-as-you-sell micro-insurance (DEMO)</title>
<style>
body {{ font-family: sans-serif; max-width: 860px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input[type=text], input[type=number], select {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.box {{ background: #e8f4fd; border: 1px solid #7fb3d5; padding: 0.75em; margin-top: 1em; }}
.status {{ font-weight: bold; }}
.approved {{ color: #1a7f37; }}
.partial {{ color: #9a6700; }}
.declined {{ color: #b3261e; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1em; }}
th, td {{ border: 1px solid #ccc; padding: 0.4em 0.6em; text-align: left; }}
h2 {{ margin-top: 1.5em; }}
</style></head>
<body>
<h1>MicroCover</h1>
<p>A market trader loses a stall to fire or flood and has nothing.
MicroCover shows how pay-as-you-sell micro-insurance could work:
a tiny daily premium, paid only for the days you are covered, and a
payout when disaster strikes. Get a premium quote, report a loss
and see how the claim is assessed, or look at the demo ledger of
fictional traders. Everything runs on this computer — nothing you
enter leaves it.</p>
<p class="demo"><b>DEMO DATA WARNING:</b> every rate, limit, waiting
period, excess, trader and market here is fictional, for
demonstration only. This is <b>not</b> a real insurance product: no
real cover is provided, no real money is collected, and no real
claim can be paid. A quote here is not a price you can buy.</p>
<h2>Cover plans (DEMO)</h2>
<table>
<tr><th>Cover</th><th>Daily rate</th><th>Cover limit</th>
<th>Waiting period</th><th>Excess</th></tr>
{plan_rows}
</table>
<h2>Get a premium quote</h2>
<form method="post" action="/">
  <input type="hidden" name="action" value="quote">
  <label>Stall value in Naira (e.g. 500000)
    <input type="number" name="stall_value" value="{stall_value}" min="1"></label>
  <label>Cover
    <select name="cover">
      {cover_options}
    </select></label>
  <button type="submit">Get a quote</button>
</form>
<h2>Report a loss — assess a claim</h2>
<form method="post" action="/">
  <input type="hidden" name="action" value="claim">
  <label>Cover
    <select name="claim_cover">
      {claim_cover_options}
    </select></label>
  <label>Loss in Naira (e.g. 200000)
    <input type="number" name="loss" value="{loss}" min="1"></label>
  <label>Stall value in Naira (e.g. 500000)
    <input type="number" name="claim_stall_value" value="{claim_stall_value}" min="1"></label>
  <label>Days since you joined (e.g. 90)
    <input type="number" name="days_since_start" value="{days_since_start}" min="0"></label>
  <label>Days since the loss happened (e.g. 2)
    <input type="number" name="days_since_loss" value="{days_since_loss}" min="0"></label>
  <button type="submit">Assess the claim</button>
</form>
<h2>Plain-language policy summary</h2>
<form method="post" action="/">
  <input type="hidden" name="action" value="policy">
  <label>Cover
    <select name="policy_cover">
      {policy_cover_options}
    </select></label>
  <button type="submit">Show the policy summary</button>
</form>
<p><a href="/?ledger=1">See the DEMO ledger of fictional traders</a></p>
{result}
</body></html>
"""

PLAN_ROW_HTML = """<tr><td>{label}</td><td>{rate}% of stall value/day</td>
<td>{fraction}% of stall value, up to {max_cover}</td>
<td>{waiting} days</td><td>{excess}</td></tr>
"""

QUOTE_HTML = """<hr>
<h2>Premium quote — {label} cover (DEMO rates)</h2>
<table>
<tr><th>Stall value</th><td>{stall}</td></tr>
<tr><th>Daily premium</th><td>{daily}</td></tr>
<tr><th>Weekly premium</th><td>{weekly}</td></tr>
<tr><th>Monthly premium (30 days)</th><td>{monthly}</td></tr>
<tr><th>Cover limit</th><td>{limit}</td></tr>
<tr><th>Waiting period</th><td>{waiting} days after joining</td></tr>
<tr><th>Excess</th><td>You bear the first {excess} of any loss</td></tr>
</table>
<p><b>Working:</b> {working}</p>
<p><b>DEMO quote only</b> — fictional rates, not a price you can buy.</p>
"""

CLAIM_HTML = """<hr>
<h2>Claim assessment — {label} cover (DEMO policy terms)</h2>
<p>Loss reported: <b>{loss}</b> | Days since joining: {start} |
Days since loss: {since} | Excess: {excess} | Cover limit: {limit}</p>
<h3>Checks</h3>
<ul>{checks}</ul>
<p class="status {css}">Result: {status} — estimated payout {payout}</p>
<p>{reason}</p>
<p><b>DEMO estimate only</b> — no real money is paid by this tool.</p>
"""

POLICY_HTML = """<hr>
<h2>Policy summary — {label} cover (DEMO)</h2>
<div class="box"><pre style="white-space: pre-wrap; font-family: sans-serif;">{summary}</pre></div>
"""

LEDGER_HTML = """<hr>
<h2>DEMO ledger — fictional traders only</h2>
<table>
<tr><th>Trader (DEMO)</th><th>Market (DEMO)</th><th>Stall value</th>
<th>Cover</th><th>Days covered</th><th>Premiums paid</th>
<th>Claims</th><th>Paid out</th></tr>
{rows}
</table>
<p>Totals: {traders} traders, {premiums} premiums paid, {claims} claims
({approved} approved, {partial} partial, {declined} declined),
{paid_out} paid out. All figures are fictional DEMO figures.</p>
"""

LEDGER_ROW_HTML = """<tr><td>{name}</td><td>{market}</td><td>{stall}</td>
<td>{cover}</td><td>{days}</td><td>{premiums}</td>
<td>{claims}</td><td>{paid_out}</td></tr>
"""

STATUS_CSS = {
    "APPROVED": "approved",
    "PARTIAL": "partial",
    "DECLINED": "declined",
}


def _plan_rows() -> str:
    return "".join(
        PLAN_ROW_HTML.format(
            label=html.escape(COVER_LABELS[key]),
            rate=f"{PLANS[key].daily_rate * 100:.2f}",
            fraction=f"{PLANS[key].cover_fraction * 100:.0f}",
            max_cover=html.escape(format_naira(PLANS[key].max_cover)),
            waiting=PLANS[key].waiting_days,
            excess=html.escape(format_naira(PLANS[key].excess)),
        )
        for key in COVERS
    )


def _render_quote(result) -> str:
    return QUOTE_HTML.format(
        label=html.escape(COVER_LABELS[result.cover]),
        stall=html.escape(format_naira(result.stall_value)),
        daily=html.escape(format_naira(result.daily_premium)),
        weekly=html.escape(format_naira(result.weekly_premium)),
        monthly=html.escape(format_naira(result.monthly_premium)),
        limit=html.escape(format_naira(result.cover_limit)),
        waiting=result.waiting_days,
        excess=html.escape(format_naira(result.excess)),
        working=html.escape(result.working),
    )


def _render_claim(result) -> str:
    checks = "".join(
        f"<li>{html.escape(c)}</li>" for c in result.checks
    )
    return CLAIM_HTML.format(
        label=html.escape(COVER_LABELS[result.cover]),
        loss=html.escape(format_naira(result.loss)),
        start=result.days_since_start,
        since=result.days_since_loss,
        excess=html.escape(format_naira(result.excess)),
        limit=html.escape(format_naira(result.cover_limit)),
        checks=checks,
        css=STATUS_CSS[result.status],
        status=html.escape(result.status),
        payout=html.escape(format_naira(result.payout)),
        reason=html.escape(result.reason),
    )


def _render_policy(cover: str) -> str:
    return POLICY_HTML.format(
        label=html.escape(COVER_LABELS[cover]),
        summary=html.escape(policy_summary(cover)),
    )


def _render_ledger() -> str:
    summary = ledger_summary()
    rows = ""
    for trader in DEMO_LEDGER:
        if trader.claims:
            claims = "; ".join(
                f"{COVER_LABELS[c.cover]} loss "
                f"{format_naira(c.loss)} — {c.status}, payout "
                f"{format_naira(c.payout)}"
                for c in trader.claims
            )
        else:
            claims = "none"
        rows += LEDGER_ROW_HTML.format(
            name=html.escape(trader.name),
            market=html.escape(trader.market),
            stall=html.escape(format_naira(trader.stall_value)),
            cover=html.escape(COVER_LABELS[trader.cover]),
            days=trader.days_covered,
            premiums=html.escape(format_naira(trader.premiums_paid)),
            claims=html.escape(claims),
            paid_out=html.escape(format_naira(trader.total_paid_out)),
        )
    return LEDGER_HTML.format(
        rows=rows,
        traders=summary.traders,
        premiums=html.escape(format_naira(summary.total_premiums_paid)),
        claims=summary.total_claims,
        approved=summary.approved,
        partial=summary.partial,
        declined=summary.declined,
        paid_out=html.escape(format_naira(summary.total_paid_out)),
    )


def _select_options(items, labels, selected) -> str:
    return "\n".join(
        f'<option value="{key}"'
        f' {"selected" if key == selected else ""}>'
        f"{html.escape(labels[key])}</option>"
        for key in items
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, cover="fire", stall_value="", loss="",
              claim_stall_value="", days_since_start="",
              days_since_loss="", result="") -> str:
        return FORM_HTML.format(
            plan_rows=_plan_rows(),
            stall_value=html.escape(stall_value),
            cover_options=_select_options(COVERS, COVER_LABELS, cover),
            claim_cover_options=_select_options(
                COVERS, COVER_LABELS, cover),
            policy_cover_options=_select_options(
                COVERS, COVER_LABELS, cover),
            loss=html.escape(loss),
            claim_stall_value=html.escape(claim_stall_value),
            days_since_start=html.escape(days_since_start),
            days_since_loss=html.escape(days_since_loss),
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        result = ""
        if query.get("ledger", [""])[0] == "1":
            result = _render_ledger()
        self._send(self._page(result=result))

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        action = get("action")
        cover = get("cover") or get("claim_cover") \
            or get("policy_cover") or "fire"
        stall_value = get("stall_value")
        claim_stall_value = get("claim_stall_value")
        loss = get("loss")
        days_since_start = get("days_since_start")
        days_since_loss = get("days_since_loss")
        try:
            if action == "quote":
                rendered = _render_quote(
                    quote(int(stall_value), cover))
            elif action == "claim":
                rendered = _render_claim(assess_claim(
                    cover, int(loss), int(claim_stall_value),
                    int(days_since_start), int(days_since_loss)))
            elif action == "policy":
                rendered = _render_policy(cover)
            else:
                rendered = "<hr><p><b>Error:</b> unknown action.</p>"
        except (ValueError, TypeError) as exc:
            rendered = (
                "<hr><p><b>Error:</b> "
                f"{html.escape(str(exc))}</p>"
                "<p>Check the numbers and the cover chosen and try "
                "again.</p>"
            )
        self._send(self._page(
            cover=cover,
            stall_value=stall_value,
            loss=loss,
            claim_stall_value=claim_stall_value,
            days_since_start=days_since_start,
            days_since_loss=days_since_loss,
            result=rendered,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="MicroCover web UI")
    parser.add_argument("--port", type=int, default=8029)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
