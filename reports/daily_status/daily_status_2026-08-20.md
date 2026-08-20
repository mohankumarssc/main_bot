# Daily Bot Status — 2026-08-20 (Thursday)

## Session Summary
- **Date:** 2026-08-20
- **Day:** Thursday
- **Phase:** Investigation & Improvement Phase (Aug 2026)
- **Session Type:** Investigation day — one-sided strategy bias discovered across 6 of 7 Forex pairs
- **Bot Status:** Running — Multi-asset live mode (ALL portfolio)

## Trading Activity (Real Data from DB)
| Metric | Value |
|--------|-------|
| Trades Closed | 0 |
| Wins | 0 |
| Losses | 0 |
| Win Rate | 0.0% |
| Net P&L (after commission) | $0.00 (no closed trades) |
| Est. Account Balance | ~$862 |
| Active Symbols Today | GBPUSD, USDCAD |

No trades closed today. Bot in monitoring / analysis mode.

## Active Strategy Summary
| Symbol | Strategies | Direction | Regime |
|--------|-----------|-----------|--------|
| GBPUSD | 6 JSON + 1 Plugin | BUY-only ⚠️ | RANGE |
| USDCAD | 6 JSON + 1 Plugin | BUY-only ⚠️ | RANGE |
| EURUSD | 4 JSON + 1 Plugin | BUY-only ⚠️ | TREND |
| AUDUSD | 3 JSON + 1 Plugin | SELL-only ⚠️ | RANGE |
| USDCHF | 3 JSON + 1 Plugin | SELL-only ⚠️ | RANGE |
| NZDUSD | 5 JSON + 1 Plugin | Mixed | RANGE |
| USDJPY | 4 JSON + 1 Plugin | BUY-only ⚠️ | RANGE |
| XAUUSD | 1 JSON + 2 Plugins | LONG only | TREND |
| BTCUSD | 2 JSON + 1 Plugin | LONG only | TREND_LOW_VOL |

> ⚠️ **Known Issue:** One-sided strategy bias affects 8 of 9 symbols. Fix in progress.


## Known Issues (Under Investigation)
1. **One-sided bias** — All Forex pairs lack SELL or BUY counterpart strategies
2. **XAUUSD silence** — `gemini_risk_level=MEDIUM` locks out 10 of 11 strategies  
3. **SL too tight** — 0.75× ATR default stops out trades on normal market noise
4. **BTCUSD AMT Model 1** — 20.7% win rate, structurally unprofitable (marked for removal)
5. **Commission drag** — SL too close means commission eats profit on BE trades


## Pending Code Changes (Approved — Not Yet Live)
- [ ] Add SELL strategies for GBPUSD, USDCAD, EURUSD
- [ ] Add BUY strategies for AUDUSD, USDCHF  
- [ ] Fix XAUUSD: change `gemini_risk_level` MEDIUM → LOW_RISK
- [ ] Increase ATR SL multiplier: 0.75× → 1.5× across all JSON strategies
- [ ] Move breakeven trigger: 1.2× → 2.0× ATR
- [ ] Disable BTCUSD AMT_MODEL1 (20.7% win rate)

## Bot Configuration
- **Portfolio:** ALL (BTCUSD, XAUUSD, GBPUSD, USDCAD, EURUSD, AUDUSD, USDJPY, NZDUSD, USDCHF)
- **Max Open Trades:** 6 global / 2 per symbol
- **Profit Gate:** ENABLED — prevents stacking on same pair
- **Breakeven Trigger:** 1.2× ATR (upgrade to 2.0× pending)
- **ATR SL Multiplier:** 0.75× (upgrade to 1.5× pending)
- **Weekend Mode:** BTCUSD-only Sat/Sun

## Tomorrow's Plan
- Continue live monitoring
- Review any newly closed trades
- Check regime router classification for all symbols
