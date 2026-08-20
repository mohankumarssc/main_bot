# Daily Bot Status — 2026-08-20 (Thursday)

## Session Summary
- **Date:** 2026-08-20
- **Status:** Active — Investigation & Analysis Day

## Work Done Today
- Conducted deep-dive investigation into one-sided strategy bias across all Forex pairs
- Ran full audit of `optimized_config.json` — confirmed all 7 Forex pairs have BUY-only strategies in JSON config
- Discovered XAUUSD regime mismatch: `gemini_risk_level = MEDIUM` locks out 10 LOW_RISK strategies
- Identified BTCUSD `AMT_MODEL1` has 20.7% win rate — flagged for disabling
- Created `scripts/sim_routing.py` — live simulation of strategy routing logic
- Created `scripts/dump_active_strats.py` — full detail dump of active JSON strategies
- Created `scripts/inspect_btc_xau_config.py` — BTC/XAU config inspector
- Created `scripts/diag_symbols.py` — symbol diagnostics helper
- Created `scripts/fix_btc_regime.py` — BTCUSD regime fix utility

## Files Modified
- `scripts/sim_routing.py` (new)
- `scripts/dump_active_strats.py` (new)
- `scripts/inspect_btc_xau_config.py` (new)
- `scripts/diag_symbols.py` (new)
- `scripts/fix_btc_regime.py` (new)

## Key Findings
- GBPUSD, USDCAD, EURUSD, AUDUSD, USDCHF, USDJPY = BUY-only (no SELL strategies)
- XAUUSD: `MEDIUM` risk level routing locks out 10 of 11 available strategies
- BTCUSD AMT Model 1: 20.7% win rate — structurally unprofitable
- ATR SL at 0.75× too tight — causes breakeven stops before TP

## Bot Performance
- Balance at session start: ~$882
- No live code changes today — analysis only day
