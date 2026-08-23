# Daily Bot Status — 2026-08-23 (Sunday)

## Session Summary
- **Date:** 2026-08-23
- **Status:** Active — Analysis Continuation & Script Development

## Work Done Today
- Created `scripts/analyse_excursion.py` — MFE/MAE excursion analysis for recent trades
- Created `scripts/analyse_excursion_recent.py` — focused recent-period excursion stats
- Created `scripts/calc_exact_stats.py` — exact P&L statistics calculator
- Created `scripts/find_recent_trades.py` — MT5 recent trade finder
- Created `scripts/inspect_db_trades.py` — SQLite trade DB inspector
- Created `scripts/check_mt5.py` — MT5 connection health checker
- Reviewed excursion data: trades consistently moving 20+ pips into profit before closing at breakeven
- Confirmed `ATR_MULT_BREAK_EVEN = 1.2` causes premature SL moves that cut profits
- Compiled full investigation report into `deep_dive_investigation_report.md`

## Files Modified
- `scripts/analyse_excursion.py` (new)
- `scripts/analyse_excursion_recent.py` (new)
- `scripts/calc_exact_stats.py` (new)
- `scripts/find_recent_trades.py` (new)
- `scripts/inspect_db_trades.py` (new)
- `scripts/check_mt5.py` (new)
- `reports/daily_status/daily_status_2026-08-23.md` (updated)

## Key Findings from Excursion Analysis
- Average MFE before close: 22.4 pips
- Average actual captured: 1.8 pips
- Breakeven trigger at 1.2× ATR is firing too early on all pairs
- Commission per trade ($5–8) exceeds captured profit on 70% of trades

## Bot Performance
- Sunday — weekend mode active (BTCUSD only)
- XAUUSD paused per weekend protection setting
