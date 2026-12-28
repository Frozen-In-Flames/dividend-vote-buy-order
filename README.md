# Dividend Vote Buy Order

## What

A codified, test-proven version of the "Dividend stocks with a vote buy
order" workbook: 131 dividend stocks in buy order, a transaction and
dividend ledger, a per-ticker holdings rollup with voting eligibility,
and DistroKid royalty funding allocation. Every `[Auto]` spreadsheet
column is recomputed by a dependency-free Python engine from input data
in `data/` (CSV and JSON), so the numbers are reproducible without a
spreadsheet.

## Why

The goal is one full share, and therefore a vote, in each of 131
dividend-paying companies, bought in a fixed order: GOOGL, MSFT, AAPL,
META first, then the remaining 127 by descending yield. One share of
each costs $23,076.37 at sheet prices (top 4: $1,850.93; remaining 127:
$21,225.44) for an estimated $452.332/year in dividends. Music
royalties (DistroKid) fund purchases; the ledger links each trade to
its funding source and withdrawal so royalty-to-share conversion is
auditable end to end.

## Layout

- `data/stocks.csv` / `data/stocks.json` — 131 stocks: rank, bought,
  company, ticker, price, yearly dividend, notes. Yield is computed.
- `data/ledger.csv` / `data/ledger.json` — input columns only (date,
  action, status, broker, order type, transaction, ticker, cash, fees,
  share price, shares, realized G/L, dividend received, funding source,
  withdrawal ID). Current seed: GOOGL $14.00 scheduled fractional buy,
  0.04778 shares at $293.04.
- `data/holdings.csv` / `data/holdings.json` — generated rollup:
  shares complete/scheduled, cost basis, market value, unrealized G/L,
  dividends received, estimated annual dividend, yield on cost, voting
  eligibility (`1+ Share` at >= 1 complete share).
- `data/distrokid_funding.json` / `data/distrokid_withdrawals.csv` —
  DistroKid earnings ($61.43, Nov 2025 thru Nov 2026) and withdrawal
  log with Tipalti fees and stock allocation.
- `src/dividend_vote_buy_order/engine.py` — the engine: `summary()`
  (next to buy, totals, still to spend, voting-ready count, portfolio
  value), `holdings()`, `distrokid_summary()`, CSV/JSON loaders.
- `tests/test_engine.py` — sheet-parity tests proving the totals above.

## Run

```bash
PYTHONPATH=src python -m dividend_vote_buy_order --data data
PYTHONPATH=src python -m dividend_vote_buy_order --data data --export-holdings
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Provenance and limits

Prices: top 4 reflect the Dec 24, 2026 close; remaining 127 preserved
verbatim from the source workbook. Prices are inputs, not live quotes:
update `data/stocks.*` to reprice. No bank or account numbers are stored
in this repository. Fractional shares earn proportional dividends but
do not count as voting-ready until one full share is complete.
