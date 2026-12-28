# Spreadsheet <-> software auto-sync

- Drive Live sheet: `Dividend stocks with a vote buy order - Live`
  (id `1Nx10ZPXJoJQIxoE2fPha16DvfsA-5XB3tcTqIfzFsaI`)
- Repo: https://github.com/Frozen-In-Flames/dividend-vote-buy-order
- Live demo: https://frozen-in-flames.github.io/dividend-vote-buy-order/

## Manual
```bash
python3 scripts/sync_drive.py pull   # export Live sheet, report diffs vs repo
python3 scripts/sync_drive.py push   # build workbook from repo data, update Live sheet
python3 scripts/sync_drive.py auto   # pull if sheet changed, push if repo changed
python3 scripts/build_demo.py        # regenerate live demo docs/
```

## Scheduled
Drive credentials live on this machine, so schedule locally (cron):
```
*/30 * * * * cd ~/workspace/dividend-vote-buy-order && python3 scripts/sync_drive.py auto >> /tmp/dividend-sync.log 2>&1
```

## Rules
- Repo `data/*.json` is the software source of truth (1,752 stocks,
  ledger, music distribution funding by royalty type).
- Push writes Buy order, Ledger, Current Holdings, Next Purchases,
  Music Distribution Funding, and Sync sheets to the Live spreadsheet.
- Pull exports the Live sheet and reports price/dividend diffs; it never
  silently overwrites repo data and never invents values. Unknown
  royalty earnings stay unknown.
- `data/sync_state.json` records Drive modified time, repo data hash,
  last direction, and sync timestamp. Conflict rule: whichever side
  changed since last sync wins; if both changed, pull-check first,
  review diffs, then push.
- Current portfolio basis: GOOGL $14 scheduled fractional (0.04778
  shares), cash on hand spent ($0), pending music distribution
  withdrawal $61.43 gross minus $1.12 fee = $60.31 expected net.
  $14.00 GOOGL traced source to purchase: producing for someone else
  (Production Consultations / ghostwriting production), spent through
  Personal / Cash App.
