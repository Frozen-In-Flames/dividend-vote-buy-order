# Dividend Vote Buy Order

## What

Codified dividend-stock buy order, transaction/dividend ledger,
per-ticker holdings with voting eligibility, and music distribution
funding by royalty type. A dependency-free Python engine recomputes
every spreadsheet `[Auto]` column from CSV/JSON inputs in `data/`.

Universe: **1,752 stocks**. Ranks 1-131 are the original workbook in
original order (GOOGL, MSFT, AAPL, META first). Ranks 132-1,752 append
the comprehensive US-listed dividend-paying common-equity universe found
in public sources, ranked by trailing yearly dividend / price,
descending. One share of each costs $164,921.03 at dated input prices
(original 131: $23,076.37; appended 1,621: $141,844.66) for an estimated
$3,006.353/year in dividends.

## Sources and method (2026-12-28)

- Original workbook: ranks 1-131; top-4 prices Dec 24, 2026 close,
  remaining original prices preserved from the workbook.
- Yahoo Finance equity screener via `yfinance`, retrieved 2026-12-28:
  US exchanges NMS/NGM/NCM/NYQ/ASE, `forward_dividend_yield > 0`;
  price = regular market price, yearly dividend = trailing annual
  dividend rate. Rows carry `source`, `as_of`, and `exchange`.
- Nasdaq Trader symbol directories (`nasdaqlisted.txt`,
  `otherlisted.txt`), retrieved 2026-12-28: security-type filter.
- Kept common/ordinary/ADS/beneficial shares/common units. Excluded
  ETFs, test issues, preferred, warrants, rights, notes, OTC, and
  missing/anomalous price or dividend data (computed yield >100% or
  inconsistent with reported yield, e.g. foreign-currency ADR rates).
  Exclusion counts and limits: `data/universe.json`.

This is comprehensive from those public sources, not a guarantee that
every security in existence is present. Prices/dividends are dated
inputs, not live quotes; no prices were invented.

## Music distribution funding

Royalties fund purchases, tracked per type in
`data/music_distribution_funding.json`, `data/royalty_types.csv`, and
`data/music_distribution_withdrawals.csv`: streaming, YouTube ads,
YouTube Premium, downloads, sync, mechanical, performance/PRO,
neighboring rights, UGC/Content ID, physical, licensing,
ghostwriting/production, sample/preset/instrument sales, label revenue,
Amazon Kindle, book, print, and audiobook royalties.

Known: streaming/distribution $61.43 (Nov 2025 thru Nov 2026). Every
other type is `unknown` (Amazon Kindle `delayed_unknown`) with earnings
`null`: not invented and not treated as zero earned. Ledger trades tag
`funding_source` as `music_distribution:<royalty_type>` plus a
withdrawal ID, so each type's withdrawals, payout fees, allocation to
stocks, market value, and estimated dividends are auditable separately.

## Layout

- `data/stocks.csv` / `stocks.json` — 1,752 stocks with source/date.
- `data/universe.json` — universe method, sources, exclusions, limits.
- `data/ledger.csv` / `ledger.json` — trades; seed GOOGL $14.00
  scheduled fractional buy, 0.04778 shares at $293.04.
- `data/holdings.csv` / `holdings.json` — generated rollup and voting
  eligibility (`1+ Share` at >= 1 complete share).
- `src/dividend_vote_buy_order/engine.py` — `summary()`, `holdings()`,
  `music_distribution_summary()`, `ROYALTY_TYPES`, loaders.
- `tests/test_engine.py` — parity, universe, and royalty-type tests.

## Run

```bash
PYTHONPATH=src python -m dividend_vote_buy_order --data data
PYTHONPATH=src python -m dividend_vote_buy_order --data data --export-holdings
PYTHONPATH=src python -m unittest discover -s tests -v
```

No bank or account numbers are stored in this repository. Fractional
shares earn proportional dividends but are not voting-ready until one
full share is complete.
