"""Refresh prices/dividends from public live data; no fake data.

Primary source (GitHub Actions / server-side, no API key): Yahoo Finance
equity screener via yfinance, the same source family used to build the
appended universe. Every updated row records price_source/price_as_of and
dividend_source/dividend_as_of separately, so a price can refresh without
pretending the dividend refreshed too. Rows with no valid live quote keep
their dated values and dated provenance, labeled as such. Existing tickers
only: refresh never adds/removes securities or invents a price/dividend.
Original ranks 1-131 keep order; appended ranks re-sort by yield.
"""
import csv, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from dividend_vote_buy_order import load_stocks, load_ledger, export_holdings

FIELDS = ["rank","bought","company","ticker","price","yearly_dividend","notes",
          "source","as_of","exchange","price_source","price_as_of",
          "dividend_source","dividend_as_of"]

def _valid_price(v):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return v if 0 < v < 1_000_000 else None

def _valid_dividend(v, price):
    try: v = float(v)
    except (TypeError, ValueError): return None
    # Reject missing/anomalous (e.g. foreign-currency ADR rates): yield >100%.
    return v if 0 < v <= price else None

def merge_refresh(stocks, quotes, as_of, source):
    """quotes: {ticker: {price, yearly_dividend, exchange}}. Pure/testable."""
    out, updated_price, updated_div = [], 0, 0
    for s in stocks:
        row = {k: getattr(s, k) for k in FIELDS}
        row["price_source"] = row["price_source"] or row["source"]
        row["price_as_of"] = row["price_as_of"] or row["as_of"]
        row["dividend_source"] = row["dividend_source"] or row["source"]
        row["dividend_as_of"] = row["dividend_as_of"] or row["as_of"]
        q = quotes.get(s.ticker) or {}
        price = _valid_price(q.get("price"))
        if price is not None:
            row["price"] = price; row["price_source"] = source
            row["price_as_of"] = as_of; updated_price += 1
        div = _valid_dividend(q.get("yearly_dividend"), row["price"])
        if div is not None:
            row["yearly_dividend"] = div; row["dividend_source"] = source
            row["dividend_as_of"] = as_of; updated_div += 1
        if q.get("exchange"): row["exchange"] = q["exchange"]
        row["source"] = row["price_source"]; row["as_of"] = row["price_as_of"]
        out.append(row)
    original, appended = out[:131], out[131:]
    appended.sort(key=lambda r: (-(r["yearly_dividend"] / r["price"]), r["ticker"]))
    rows = original + appended
    for i, r in enumerate(rows, 1): r["rank"] = i
    return rows, {"updated_prices": updated_price, "updated_dividends": updated_div,
                  "kept_dated_prices": len(rows) - updated_price}

def fetch_yahoo_screener():
    """All US dividend-yield>0 equities via yfinance screener (no key)."""
    import yfinance as yf
    from yfinance import EquityQuery
    query = EquityQuery("and", [
        EquityQuery("gt", ["forward_dividend_yield", 0]),
        EquityQuery("is-in", ["exchange", "NMS", "NGM", "NCM", "NYQ", "ASE"]),
    ])
    quotes, offset, size = {}, 0, 250
    while True:
        page = yf.screen(query, offset=offset, size=size,
                         sortField="forward_dividend_yield", sortAsc=False)
        rows = (page or {}).get("quotes") or []
        if not rows: break
        for q in rows:
            sym = q.get("symbol")
            if sym:
                quotes[sym] = {"price": q.get("regularMarketPrice"),
                               "yearly_dividend": q.get("trailingAnnualDividendRate"),
                               "exchange": q.get("exchange") or ""}
        offset += len(rows)
        if len(rows) < size or offset > 20000: break
    return quotes

def main():
    stocks = load_stocks(ROOT / "data/stocks.json")
    as_of = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    source = "Yahoo Finance screener via yfinance (live refresh)"
    quotes = fetch_yahoo_screener()
    if not quotes:
        print("No live quotes returned; keeping dated data, no fake data.")
        return 1
    rows, stats = merge_refresh(stocks, quotes, as_of, source)
    (ROOT / "data/stocks.json").write_text(json.dumps(rows, indent=2) + "\n")
    with open(ROOT / "data/stocks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    meta = {"refreshed_at": as_of, "source": source, "quotes_returned": len(quotes),
            **stats, "total_stocks": len(rows),
            "note": "Rows not updated keep dated price/dividend provenance per row."}
    (ROOT / "data/live_refresh.json").write_text(json.dumps(meta, indent=2) + "\n")
    export_holdings(load_stocks(ROOT / "data/stocks.json"),
                    load_ledger(ROOT / "data/ledger.json"),
                    ROOT / "data/holdings.csv", ROOT / "data/holdings.json")
    print(json.dumps(meta))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
