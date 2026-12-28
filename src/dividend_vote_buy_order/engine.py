"""Dividend vote buy-order engine.

Codifies the four-sheet workbook (Buy order, Ledger, Holdings Summary,
DistroKid Funding) as deterministic functions over CSV/JSON inputs.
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
                  float(r["price"]), float(r["yearly_dividend"]), r.get("notes") or "") for r in rows]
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
def load_distrokid(path): return json.loads(Path(path).read_text())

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
            "total_spent": invested,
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
        "remaining_127_subtotal": round(sum(s.price for s in stocks[4:]), 2),
        "still_to_spend": round(sum(s.price for s in stocks if not s.bought), 2),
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

def distrokid_summary(dk, ledger, stocks):
    w = [x for x in dk.get("withdrawals", []) if x.get("status") != "Cancelled"]
    gross = sum(float(x["gross_amount"]) for x in w)
    fees = sum(float(x["tipalti_fees"]) for x in w)
    net_received = sum(float(x["gross_amount"]) - float(x["tipalti_fees"])
                       for x in w if x.get("status") == "Received")
    h = {r["ticker"]: r for r in holdings(stocks, ledger)}
    dk_entries = [x for x in ledger if x.funding_source == "DistroKid" and x.status != "Cancelled"]
    allocated = sum(x.net_cost for x in dk_entries)
    price = {s.ticker: s.price for s in stocks}; ydiv = {s.ticker: s.yearly_dividend for s in stocks}
    market = sum(x.shares * price.get(x.ticker, 0) for x in dk_entries if x.action in ("Buy", "DRIP"))
    est = sum(x.shares * ydiv.get(x.ticker, 0) for x in dk_entries if x.action in ("Buy", "DRIP"))
    withdrawals = []
    for x in dk.get("withdrawals", []):
        linked = [e for e in ledger if e.withdrawal_id == x["withdrawal_id"] and e.status != "Cancelled"]
        net = 0 if x.get("status") == "Cancelled" else float(x["gross_amount"]) - float(x["tipalti_fees"])
        used = sum(e.net_cost for e in linked)
        withdrawals.append({**x, "net_received": net, "used_for_stocks": used,
                            "remaining_cash": net - used, "linked_trades": len(linked)})
    return {
        "reporting_period": dk["reporting_period"], "earnings": dk["earnings"],
        "total_gross_withdrawals": gross, "total_tipalti_fees": fees,
        "net_cash_received": net_received, "available_in_distrokid": dk["earnings"] - gross,
        "allocated_to_stocks": allocated, "unallocated_cash": net_received - allocated,
        "shares_market_value": market, "gain_loss": market - allocated,
        "est_annual_dividends": est, "withdrawals": withdrawals,
    }

def export_holdings(stocks, ledger, csv_path, json_path):
    rows = holdings(stocks, ledger)
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    Path(json_path).write_text(json.dumps(rows, indent=2) + "\n")
    return rows
