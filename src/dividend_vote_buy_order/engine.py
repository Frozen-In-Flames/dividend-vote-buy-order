"""Dividend vote buy-order engine.

Codifies the four-sheet workbook (Buy order, Ledger, Holdings Summary,
Music Distribution Funding) as deterministic functions over CSV/JSON inputs.
No spreadsheet formulas are required at runtime: every [Auto] column in
the sheet is recomputed here from input columns only.
"""
from __future__ import annotations
import csv, json
from dataclasses import dataclass, asdict
from pathlib import Path

@dataclass(frozen=True)
class Stock:
    rank: int; bought: bool; company: str; ticker: str
    price: float; yearly_dividend: float; notes: str = ""
    source: str = ""; as_of: str = ""; exchange: str = ""
    price_source: str = ""; price_as_of: str = ""
    dividend_source: str = ""; dividend_as_of: str = ""
    @property
    def yield_(self): return self.yearly_dividend / self.price if self.price else 0.0

@dataclass(frozen=True)
class LedgerEntry:
    date: str; action: str; status: str; broker: str; order_type: str
    transaction: str; ticker: str; cash_amount: float; fees: float
    share_price: float; shares: float; realized_gain_loss: float = 0.0
    dividend_received: float = 0.0; notes: str = ""
    funding_source: str = ""; withdrawal_id: str = ""
    @property
    def net_cost(self):
        if self.action == "Sell": return self.cash_amount - self.fees
        if self.action in ("Buy", "DRIP"): return self.cash_amount + self.fees
        return 0.0

def _bool(v): return v is True or str(v).lower() in ("true", "1", "yes")
def load_stocks(path):
    p = Path(path)
    rows = json.loads(p.read_text()) if p.suffix == ".json" else list(csv.DictReader(p.read_text().splitlines()))
    return [Stock(int(r["rank"]), _bool(r["bought"]), r["company"], r["ticker"],
                  float(r["price"]), float(r["yearly_dividend"]), r.get("notes") or "", r.get("source") or "", r.get("as_of") or "", r.get("exchange") or "", r.get("price_source") or r.get("source") or "", r.get("price_as_of") or r.get("as_of") or "", r.get("dividend_source") or r.get("source") or "", r.get("dividend_as_of") or r.get("as_of") or "") for r in rows]
def load_ledger(path):
    p = Path(path)
    rows = json.loads(p.read_text()) if p.suffix == ".json" else list(csv.DictReader(p.read_text().splitlines()))
    out = []
    for r in rows:
        if not r.get("ticker"): continue
        out.append(LedgerEntry(r["date"], r["action"], r["status"], r["broker"], r["order_type"],
            r["transaction"], r["ticker"], float(r["cash_amount"] or 0), float(r["fees"] or 0),
            float(r["share_price"] or 0), float(r["shares"] or 0),
            float(r.get("realized_gain_loss") or 0), float(r.get("dividend_received") or 0),
            r.get("notes") or "", r.get("funding_source") or "", r.get("withdrawal_id") or ""))
    return out
def load_music_distribution(path): return json.loads(Path(path).read_text())

def next_to_buy(stocks):
    """First ticker in rank order not marked bought (sheet D1), else 'All bought'."""
    for s in sorted(stocks, key=lambda x: x.rank):
        if not s.bought: return s.ticker
    return "All bought"

def holdings(stocks, ledger):
    """Per-ticker rollup matching Holdings Summary + Buy order [Auto] columns."""
    by = {s.ticker: s for s in stocks}; rows = []
    for s in sorted(stocks, key=lambda x: x.rank):
        e = [x for x in ledger if x.ticker == s.ticker and x.status != "Cancelled"]
        complete = sum(x.shares for x in e if x.status == "Complete")
        scheduled = sum(x.shares for x in e if x.status in ("Scheduled", "Pending"))
        invested = sum(x.net_cost for x in e if x.action in ("Buy", "DRIP"))
        divs = sum(x.dividend_received for x in e if x.status == "Complete")
        total_shares = complete + scheduled
        market = total_shares * s.price
        est_div = total_shares * s.yearly_dividend
        if complete >= 1: voting, goal = "1+ Share", "1+ Full Share"
        elif complete > 0: voting, goal = "Fractional / Building", "Building"
        elif scheduled > 0: voting, goal = "Fractional / Building", "Scheduled"
        else: voting, goal = "Not Started", "Not Started"
        rows.append({
            "rank": s.rank, "ticker": s.ticker, "company": s.company,
            "shares_owned_complete": complete, "scheduled_shares": scheduled,
            "avg_cost_basis": invested / total_shares if total_shares else 0.0,
            "total_invested": invested, "current_price": s.price,
            "market_value": market,
            "unrealized_gain_loss": market - invested if invested else 0.0,
            "unrealized_gain_loss_pct": (market - invested) / invested if invested else 0.0,
            "dividends_received": divs, "est_annual_dividend": est_div,
            "yield_on_cost": est_div / invested if invested else 0.0,
            "voting_eligibility": voting, "voting_goal_status": goal,
            "total_spent": invested, "price_source": s.price_source or s.source,
            "price_as_of": s.price_as_of or s.as_of,
            "dividend_source": s.dividend_source or s.source,
            "dividend_as_of": s.dividend_as_of or s.as_of,
        })
    return rows

def summary(stocks, ledger):
    h = holdings(stocks, ledger)
    complete_buys = [x for x in ledger if x.action in ("Buy", "DRIP") and x.status == "Complete"]
    scheduled = [x for x in ledger if x.action == "Buy" and x.status in ("Scheduled", "Pending")]
    return {
        "next_to_buy": next_to_buy(stocks),
        "total_stocks": len(stocks),
        "cost_one_share_each": round(sum(s.price for s in stocks), 2),
        "top4_openers_subtotal": round(sum(s.price for s in stocks[:4]), 2),
        "remaining_after_top4_subtotal": round(sum(s.price for s in stocks[4:]), 2),
        "original_131_subtotal": round(sum(s.price for s in stocks[:131]), 2),
        "appended_subtotal": round(sum(s.price for s in stocks[131:]), 2),
        # Remaining cost to one full (voting) share of each stock, crediting
        # fractional shares already held or scheduled (top-up cost).
        "still_to_spend": round(sum(
            max(0.0, 1.0 - (r["shares_owned_complete"] + r["scheduled_shares"])) * s.price
            for s, r in zip(sorted(stocks, key=lambda x: x.rank), h)
            if r["shares_owned_complete"] < 1), 2),
        "est_annual_dividend_all": round(sum(s.yearly_dividend for s in stocks), 3),
        "pct_stocks_bought": (sum(s.bought for s in stocks) / len(stocks)) if stocks else 0.0,
        "voting_ready_count": sum(r["voting_goal_status"] == "1+ Full Share" for r in h),
        "total_invested_complete": round(sum(x.net_cost for x in complete_buys), 2),
        "scheduled_pending": round(sum(x.net_cost for x in scheduled), 2),
        "open_orders": len(scheduled),
        "total_fees": round(sum(x.fees for x in ledger), 2),
        "total_dividends_received": round(sum(x.dividend_received for x in ledger if x.status == "Complete"), 2),
        "current_portfolio_value": round(sum(r["market_value"] for r in h), 8),
        "unrealized_gain_loss": round(sum(r["unrealized_gain_loss"] for r in h), 8),
        "est_annual_dividend_income": round(sum(r["est_annual_dividend"] for r in h), 8),
    }

ROYALTY_TYPES = ["streaming","video_ads","video_premium","downloads","sync","mechanical","performance_pro","neighboring_rights","ugc_content_id","physical","licensing","ghostwriting_production","sample_preset_instrument_sales","label_revenue","ebook_publishing","book","print","audiobook","production_consultations"]

def _royalty_slug(entry):
    src = (entry.funding_source or "").strip()
    if src.startswith("music_distribution:"): return src.split(":",1)[1]
    return src if src in ROYALTY_TYPES else None

def music_distribution_summary(fund, ledger, stocks):
    """Royalty funding by type. Unknown/delayed earnings stay None, never zero-earned."""
    price = {s.ticker: s.price for s in stocks}; ydiv = {s.ticker: s.yearly_dividend for s in stocks}
    types_in = {t["slug"]: t for t in fund.get("royalty_types", [])}
    all_withdrawals = list(fund.get("withdrawals", []))
    for t in fund.get("royalty_types", []):
        for w in t.get("withdrawals", []): all_withdrawals.append({**w, "royalty_type": t["slug"]})
    by_type = {}
    for slug in ROYALTY_TYPES:
        t = types_in.get(slug, {"slug": slug, "name": slug, "earnings": None, "status": "unknown"})
        w = [x for x in all_withdrawals if x.get("royalty_type") == slug and x.get("status") != "Cancelled"]
        gross = sum(float(x["gross_amount"]) for x in w)
        fees = sum(float(x.get("payout_fees") or 0) for x in w)
        net_received = sum(float(x["gross_amount"]) - float(x.get("payout_fees") or 0) for x in w if x.get("status") == "Received")
        entries = [x for x in ledger if _royalty_slug(x) == slug and x.status != "Cancelled"]
        allocated = sum(x.net_cost for x in entries)
        market = sum(x.shares * price.get(x.ticker, 0) for x in entries if x.action in ("Buy", "DRIP"))
        est = sum(x.shares * ydiv.get(x.ticker, 0) for x in entries if x.action in ("Buy", "DRIP"))
        earnings = t.get("earnings")
        by_type[slug] = {"slug": slug, "name": t.get("name", slug), "status": t.get("status", "unknown"),
            "reporting_period": t.get("reporting_period"), "earnings": earnings,
            "total_gross_withdrawals": gross, "total_payout_fees": fees, "net_cash_received": net_received,
            "available": (earnings - gross) if earnings is not None else None,
            "allocated_to_stocks": allocated, "unallocated_cash": net_received - allocated,
            "shares_market_value": market, "gain_loss": market - allocated, "est_annual_dividends": est}
    withdrawals = []
    for x in all_withdrawals:
        linked = [e for e in ledger if e.withdrawal_id == x["withdrawal_id"] and e.status != "Cancelled"]
        expected_net = 0 if x.get("status") == "Cancelled" else float(x["gross_amount"]) - float(x.get("payout_fees") or 0)
        # Pending money is expected, not received: net_received/remaining_cash
        # stay 0 until status is Received.
        net_received = expected_net if x.get("status") == "Received" else 0
        used = sum(e.net_cost for e in linked)
        withdrawals.append({**x, "expected_net": round(expected_net, 2), "net_received": round(net_received, 2),
                            "used_for_stocks": used, "remaining_cash": round(net_received - used, 2),
                            "linked_trades": len(linked)})
    known = sum(v["earnings"] for v in by_type.values() if v["earnings"] is not None)
    personal = list(fund.get("source_trace", []))
    if not personal:
        personal = [{"source": e.funding_source, "amount": e.net_cost, "status": e.status,
                     "ticker": e.ticker, "transaction": e.transaction, "shares": e.shares,
                     "share_price": e.share_price, "notes": e.notes}
                    for e in ledger if _royalty_slug(e) is None and e.action in ("Buy", "DRIP") and e.status != "Cancelled"]
    return {"source_trace": personal,
        "source_trace_total": round(sum(float(x.get("amount") or 0) for x in personal), 2),"reporting_period": fund.get("reporting_period"), "earnings_known": known, "earnings": known,
        "unknown_royalty_types": [k for k,v in by_type.items() if v["earnings"] is None],
        "total_gross_withdrawals": sum(v["total_gross_withdrawals"] for v in by_type.values()),
        "total_payout_fees": sum(v["total_payout_fees"] for v in by_type.values()),
        "net_cash_received": sum(v["net_cash_received"] for v in by_type.values()),
        "available": known - sum(v["total_gross_withdrawals"] for v in by_type.values()),
        "allocated_to_stocks": sum(v["allocated_to_stocks"] for v in by_type.values()),
        "unallocated_cash": sum(v["unallocated_cash"] for v in by_type.values()),
        "shares_market_value": sum(v["shares_market_value"] for v in by_type.values()),
        "gain_loss": sum(v["gain_loss"] for v in by_type.values()),
        "est_annual_dividends": sum(v["est_annual_dividends"] for v in by_type.values()),
        "by_royalty_type": by_type, "withdrawals": withdrawals}

def export_holdings(stocks, ledger, csv_path, json_path):
    rows = holdings(stocks, ledger)
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    Path(json_path).write_text(json.dumps(rows, indent=2) + "\n")
    return rows

def current_holdings(stocks, ledger):
    """Only positions actually held or scheduled; never sells, hold for life."""
    return [r for r in holdings(stocks, ledger)
            if r["shares_owned_complete"] > 0 or r["scheduled_shares"] > 0]

def recommended_purchases(stocks, ledger, budget=None, limit=25):
    """Next full-share voting targets.

    Goal: reach one full (voting) share as fast as possible, hold for
    life, never sell. Score balances the two stated drivers:
        score = dividend yield / cost_to_one_full_share
    so a lower cost to vote and a higher yield both rank higher.
    cost_to_one_full_share credits fractional shares already held or
    scheduled (top-up cost), otherwise it is the full share price.
    Ties break by lower cost, then higher yield, then rank.
    Voting-ready tickers (>=1 complete share) are excluded: the vote
    is already gained. No prices are invented; dated input prices only.
    """
    held = {r["ticker"]: r for r in holdings(stocks, ledger)}
    out = []
    for s in stocks:
        r = held[s.ticker]
        if r["shares_owned_complete"] >= 1:
            continue
        total = r["shares_owned_complete"] + r["scheduled_shares"]
        remaining = max(0.0, 1.0 - total)
        cost = remaining * s.price
        if cost <= 0:
            continue
        out.append({
            "ticker": s.ticker, "company": s.company, "rank": s.rank,
            "price": s.price, "yearly_dividend": s.yearly_dividend,
            "yield": s.yield_, "shares_held_or_scheduled": total,
            "shares_to_full": remaining, "cost_to_full_share": round(cost, 4),
            "score": s.yield_ / cost,
            "affordable": (budget is not None and cost <= budget),
            "voting_goal_status": r["voting_goal_status"],
            "source": s.source, "as_of": s.as_of, "notes": s.notes,
            "price_source": s.price_source or s.source, "price_as_of": s.price_as_of or s.as_of,
            "dividend_source": s.dividend_source or s.source, "dividend_as_of": s.dividend_as_of or s.as_of,
        })
    out.sort(key=lambda x: (-x["score"], x["cost_to_full_share"], -x["yield"], x["rank"]))
    for i, row in enumerate(out, 1):
        row["recommendation_rank"] = i
    return out[:limit] if limit else out


def pending_withdrawal_summary(fund):
    """Pending (not yet received) withdrawal totals from funding data.

    Derived from the withdrawal records, never hardcoded: when a pending
    withdrawal is marked Received in the data, these totals drop to zero.
    """
    pending = []
    for x in fund.get("withdrawals", []):
        if x.get("status") == "Pending": pending.append(x)
    for t in fund.get("royalty_types", []):
        for x in t.get("withdrawals", []):
            if x.get("status") == "Pending": pending.append(x)
    gross = round(sum(float(x["gross_amount"]) for x in pending), 2)
    fees = round(sum(float(x.get("payout_fees") or 0) for x in pending), 2)
    return {"pending_withdrawal_gross": gross, "pending_payout_fees": fees,
            "pending_expected_net": round(gross - fees, 2),
            "pending_status": "Pending, not cash in hand" if pending else "No pending withdrawal",
            "pending_withdrawal_ids": [x.get("withdrawal_id") for x in pending]}
