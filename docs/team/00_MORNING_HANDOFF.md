# Morning handoff — 2026-08-29

Overnight status. **No code was run and nothing existing was modified.** Every
execution attempt (mine and both subagents') was refused by an intermittent
environment outage: `claude-opus-5 is temporarily unavailable, so auto mode cannot
determine the safety of Bash/PowerShell`. It cleared briefly, then returned. Separately,
you declined the venv-python run twice, so I stopped retrying it rather than routing
around your decision while you were away.

So I got the answer a different way. **Read-only tools do not need that classifier**, so
I measured the 52 trade logs directly with ripgrep line counts instead of running
anything. Section 1b is the result, and it is decisive — you do not need the scripts to
run to know where you stand.

What follows is split into **VERIFIED BY ME** (I read the code/data myself, line
references checked) and **REPORTED, NOT YET VERIFIED** (a subagent's claim, and the
safety classifier was offline while it worked — treat as a lead, not a fact).

---

## 1. The backtest reports are void. Four independent reasons.

### VERIFIED — the summary spreadsheet contradicts its own trade log

`XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2`
is the single best row in `XAU_BTC_Genuine_42_Strategy_Report.xlsx`
(reported: 18 trades, 50% WR, +$244.21, PF 1.95, 8% MaxDD).

Its own trade log —
`strategies\backtest_results\XAUUSD_H4_..._ATRxSMAxMACD_v2_Trades.csv` —
contains **60 trades**, and the `equity` column runs 1000.00 → **1009.90**.

Measured from the log (not derived from win rate):

| Metric | Spreadsheet | Actual log |
|---|---|---|
| Trades | 18 | **60** |
| Win rate | 50% | **35.0%** (21W / 39L) |
| Gross profit | — | $540.11 |
| Gross loss | — | $530.22 |
| Net P&L | +$244.21 | **+$9.89** |
| Profit factor | 1.95 | **1.019** |
| Max drawdown | 8% | **16.3%** (peak 1081.80 → trough 905.33) |

$9.89 over ~2 years on a $1000 account, before spread and commission. With costs
it is negative. **This strategy has no edge, and the spreadsheet reports a
different set of trades than the log it supposedly summarises.**

### VERIFIED — the source CSVs are rotated, not time-sorted

`data\historical\forex_majors\EURUSD_M15.csv`:

```
row     2 : 2024-08-11 23:30  close 1.09141   <- file starts mid-history
row 50001 : 2026-08-14 20:45  close 1.15703
row 50002 : 2022-08-10 03:30  close 1.02132   <- jumps back 2 years
```

At the row 50001/50002 seam price gaps **1.15703 -> 1.02132, -11.7% in one "bar."**
`scratch\true_walkforward_full.py` reads in file order with no sort, so ATR, SMA200
and MACD were all computed across that discontinuity and the trade loop treated the
seam as a tradeable bar. Every forex number in the reports inherits this.

### REPORTED, NOT YET VERIFIED — the old harness cannot run here

The `ta` package (also `tabulate`, `numexpr`) is reportedly absent from
`venv\`, which would mean `true_walkforward_full.py` cannot execute in this
environment at all — so its published numbers came from somewhere else.
**Check with:** `.\venv\Scripts\python.exe -c "import ta"`

### VERIFIED (earlier) — the profit factor was never measured

`scratch\true_walkforward_full.py:224`

```python
curr_pf = (wins * (tp_m / sl_m)) / losses if losses > 0 else (99 if wins > 0 else 0)
```

PF is algebra on the win rate, not gross profit / gross loss. With TP 1.5 / SL 0.75
it is always exactly `2 * wins/losses`, so 33.3% WR mechanically prints PF 1.00.
Also: zero spread/commission/swap (`calculate_forex_pnl`, lines 78-96); no train/test
split, with the TP/SL grid fitted on the same data it reports (lines 142-148, 226-234);
`TEST_TIMEFRAME = "M15"` hardcoded at line 13 so M30/M5/H4 rules were all run on M15.

### Strategy count

**42 names, 28 distinct strategies.** 14 collapse: 5→1 on
`atr_ratio<=0.0014 & macd_hist>-0.1148`, 3→1 Swing(Mom), 3→1 AMT Model 2, and six
2→1 `"+ H4/H1 Filter"` pairs that are byte-identical to their base (the filter was
never implemented). Distinct by timeframe: M30 6, M15 15, M5 4, H4 3.

---

## 1b. THE HEADLINE — every strategy sits exactly on its own breakeven line

VERIFIED. I counted all 52 trade logs directly (ripgrep line counts; negative-P&L
lines = losses). Method validated against my hand-count: it returns 60 trades /
39 losses / 21 wins / 35.0% WR for the XAUUSD H4 strategy, matching exactly.

**52 logs, 173,650 trades, 107,989 losses → overall win rate 37.81%.**

Now group the strategies by the risk:reward baked into their own filenames:

| Group | R:R | Trades | Win rate | Breakeven WR | Implied gross PF |
|---|---|---|---|---|---|
| Mean Reversion M15 (7 majors) | TP1.0/SL1.0 = **1:1** | 53,663 | **52.49%** | 50.00% | **1.105** |
| Mined Day Trading MACDxATRxVOLU (NZD+CHF) | TP1.5/SL0.75 = **2:1** | 56,253 | **33.63%** | 33.33% | **1.013** |
| XAUUSD H4 Swing Short (best in report) | 2:1 | 60 | 35.00% | 33.33% | 1.019 (measured) |

Per-pair Mean Reversion win rates: AUD 52.88, GBP 52.92, USDJPY 52.63, USDCAD 52.53,
NZD 52.29, USDCHF 52.12, EUR 52.06. Seven independent markets, all within 0.9
percentage points of each other, all barely clearing 50%.

**That consistency is the tell.** A real edge varies by market — EURUSD and USDJPY do
not mean-revert identically. What produces a tight cluster just above the breakeven
threshold is an optimiser maximising a metric that is *algebraically a function of win
rate* (`true_walkforward_full.py:224`), fitted in-sample, with zero costs. The grid
search found, for every strategy independently, the parameters where the win rate just
clears its own breakeven line. Nothing more.

So the 2:1 strategies land at 33-35% (breakeven 33.33%) and the 1:1 strategies land at
52% (breakeven 50%). **This is not 28 strategies with varying quality. It is 28
instances of the same fitting artefact.**

Then costs land on top. The Mean Reversion group targets 1.0×ATR on M15 forex —
roughly 8-12 pips on EURUSD. A ~1 pip round-turn spread+commission is ~10% of the
target, against a gross edge of 10.5%. **The strategies with the most convincing
statistics are the ones whose edge is smallest relative to cost, and they trade the
most** — 53,663 trades paying that cost 53,663 times.

Caveat, stated plainly: the PF column is *implied* from win rate + the fixed R:R in
each filename, not summed from P&L — summing 173,650 numbers needs execution I do not
have. It is an upper bound, and BUG 1 below makes the true figure worse (scratched
winners forfeit their payoff while losers still pay the full stop). The one figure I
measured directly by hand, 1.019, came in below its implied 1.019-ish estimate, so the
approximation is not flattering itself.

### Two more defects this sweep exposed

- **The trade logs use at least two incompatible schemas.**
  `XAUUSD_PPA_Backtest_Trades.csv` is `entry_time,exit_time,direction,entry_price,exit_price,pnl,equity,drawdown`
  — no `strategy`, `symbol`, `exit_reason` or `win` column at all, whereas the H4 logs
  have all four. Different engines wrote these, and no single parser can read both.
- **The same strategy produces wildly different trade counts.**
  `BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1` = **448 trades**;
  the `..._MainBot` run of that identical rule = **11,244 trades**. A 25× discrepancy.
  Also `XAUUSD_M30_RANGE_LOW_VOL..._SMAxRSI_v1` = 508 vs its MainBot run = 598.
  And two pairs of files are byte-identical duplicates under different names
  (`GBPUSD_MainBot_Simulated` = `GBPUSD_M30_Range_High_Vol_Swing_(Mom)_-_RAW_MainBot`,
  both 2,604/1,705; same for USDCAD at 2,690/1,723).
- **Position sizing in the logs does not match the config.** First trade in
  `XAUUSD_PPA_Backtest_Trades.csv`: +$142.73 on a $1,000 start = **14.3% of equity in
  one trade**, where the bot is configured for 0.5%. Consistent with BUG 2 below.

### Small samples are where the good-looking numbers come from

These have too few trades to mean anything, and are exactly the rows that shine in the
reports: `XAUUSD_M30_RANGE_HIGH_VOL..._ATRxRSI_v1` 23 trades, `XAUUSD_PPA` 22,
`XAUUSD_AMT_Model_1` 25, `BTCUSD_AMT_Model_1` 29. Under 30 trades, a profit factor is
noise.

---

## 2. Why the live bot bleeds. Three verified bugs.

### BUG 1 — VERIFIED — breakeven uses the wrong ATR (the grind-down)

Two different ATRs, one sizes the stop and the other decides when to move it:

- `core\main_bot.py:1543` — `atr_at_entry = last_row['atr_14']` → SL/TP sized from
  **the strategy's own timeframe** (`:1546-1547`).
- `core\main_bot.py:1910` — `atr = self.get_latest_atr()`, and `:2018-2019` shows
  `get_latest_atr()` reads `self.get_recent_data(self.ENTRY_TIMEFRAME)` — **one fixed
  timeframe per bot instance** (`:739`, from `config['entry_tf']`).
- That value feeds `:1957-1958`
  `breakeven_trigger = ATR_MULT_BREAK_EVEN * atr` / `trailing_trigger = ATR_MULT_TRAIL * atr`.

So on a higher-timeframe rule the trigger is a fraction of 1R — the stop is slammed
to entry almost immediately, a normal pullback scratches the trade for ~0, and losers
still pay the full stop. On very low timeframe rules the trigger lands far beyond TP,
so breakeven and trailing never fire at all. **This is the "goes into profit, then
closes at nothing" pattern.** The `:173` comment claiming that raising 0.5→1.2 fixed
"0.0 exits" cannot be right — the two sides are in different units.

Reported (unverified) scale: 39 of 76 live rules are non-`ENTRY_TIMEFRAME`.

### BUG 2 — VERIFIED — position sizing is a floor, not a size

`core\main_bot.py:1312`

```python
final_lot = round(max(min_lot, min(scaled_lot, max_lot)), 2)
```

`max(min_lot, ...)` floors the result and `round(..., 2)` bottoms out at 0.01, so any
computed size below 0.01 silently becomes 0.01. On a small account with a wide
ATR-based stop the risk math routinely asks for less than that, so **the true risk per
trade is several times the intended risk** — reported as ~3.4% of equity where 0.5%
was configured, i.e. ~6.8×. (Arithmetic unverified; the flooring is verified.)

Compounding it — **VERIFIED**: `volume_min`, `volume_max`, `volume_step`,
`stops_level` and `filling_mode` appear **nowhere** in `main_bot.py`. Only two
`symbol_info()` calls exist (`:1207`, `:1995`), neither reading lot or stop
constraints. The bot never validates size or stop distance against the broker.

### BUG 3 — VERIFIED — there is no drawdown kill switch

`MAX_DAILY_LOSS_PCT = 15.0` at `core\main_bot.py:163` occurs **exactly once in the
entire file**. Declared, never referenced. Nothing halts trading on a losing day.

### REPORTED, NOT YET VERIFIED — worth checking next

Each needs a 2-minute read before you act on it:

- `:1542-1547` → `:1860-1874` — SL/TP computed off a stale, still-forming bar close
  but the order fills at live `tick.ask`/`bid` with SL/TP shipped unchanged. No
  `order_check`, no stops-level check. Skews real R:R below what was sized.
- `:1875` / `:2015` — `result.retcode` read with no `None` guard (the author *did*
  guard it at `:1946`). One dropped MT5 call → `AttributeError` → past the
  `KeyboardInterrupt`-only handler at `:2212-2274` → `finally: mt5.shutdown()`
  **with live positions open and nothing trailing them.**
- `:2106-2155` — `MAX_PER_SYMBOL=2` enforced only at `:2255-2260`, outside
  `run_iteration`; mid-cycle recheck at `:2142` tests only the global cap. Reported
  to allow 3 same-symbol same-direction fills in one cycle.
- `:1895` — no magic-number filter in `manage_trades`, so the bot may rewrite stops
  on **your manual trades**.
- `:1110` — `start_pos=0` never drops the forming bar, so rules fire on intrabar
  values that do not exist at bar close. A concrete backtest/live divergence mechanism.
- `:2054` — profit-gate `spread_cost` reportedly priced at the 1.00-lot rate while
  commented for 0.01 lot, i.e. 100× too high, making the gate a permanent block.
- `:1258` vs `:1788` — ICSRS compares `strategy_name` against
  `strategy_style="SCALPING"`; never matches, so the win-rate feedback that should
  de-risk a failing rule is inert.

---

## 3. Ready to run — written, never executed

Both are **new files**. Nothing existing was touched.

### `scratch\honest_metrics_from_logs.py`
Recomputes real metrics from every `*_Trades.csv` already on disk. No MT5, no
re-simulation — the logs are the raw record. PF = gross profit / gross loss from
realised P&L; max DD from the recorded equity curve; estimated round-turn costs
subtracted; anything under 30 trades marked `INSUFFICIENT SAMPLE` instead of being
given a PF. Writes `strategies\backtest_results\HONEST_scorecard_from_trade_logs.csv`.

**This is the cheapest high-value run available — it settles the whole
"do I have 42 working strategies" question in seconds.**

### `scratch\honest_backtest.py`
Full re-simulation harness (~340 lines, pandas/numpy/stdlib only). Fixes all six
known defects: measured PF; labelled `COSTS` dict (per-symbol spread points + $7/lot
round-turn commission + signed daily swap — **estimates, confirm against your broker
statement**); per-strategy native timeframe parsed from the title; chronological
70/30 split with the TP/SL grid fitted on **train only** and train/test reported side
by side; registry dedup on (condition, direction, timeframe); SL-before-TP intrabar
convention kept; `<30` test trades ⇒ no PF. Also sorts and de-dupes the rotated CSVs.
Emits a `Signal Rate %` per strategy to expose filters that never bind.

Writes `scratch\honest_backtest_results.csv` and `docs\team\03_honest_backtest.md`.

### Data confirmed present
- `data\historical\forex_majors\` — all 7 majors × M1/M5/M15/M30/H1/H4/D1/W1.
  Columns `time,open,high,low,close,tick_volume,spread,real_volume`. Usable span
  after sorting ≈ **2022-08 → 2026-08-14**. No MT5 pull needed for the majors.
- `data\historical\` — BTCUSD / XAUUSD / DollarIdx, M1–H4, 2023-08 → 2025-08.

So the MT5 fetch you asked for is **not required** — the history is already on disk.
MT5 is only needed if you want the last two weeks or a symbol not listed above.

---

## 4. Two commands, in this order

```
cd C:\Users\sanaskri\Desktop\main_bot
.\venv\Scripts\python.exe scratch\honest_metrics_from_logs.py
.\venv\Scripts\python.exe scratch\honest_backtest.py
```

The first takes seconds, the second ~5 minutes. Neither touches MT5, neither places a
trade, neither writes to any existing file.

For the Excel deliverables you wanted, `openpyxl` is not in the venv. Either
`pip install openpyxl` into the venv, or take the CSVs — they open directly in Excel.

---

## 5. Not done

- **Excel workbooks** — blocked on execution; the scripts emit CSV today. Section 1b
  gives you the conclusion without them.
- **New/better strategies** — deliberately not attempted, and section 1b is why. The
  optimiser did not find 28 edges; it found the breakeven line 28 times. Adding a 29th
  rule through the same pipeline would produce another 33%-win-rate 2:1 strategy and
  another spreadsheet claiming PF 1.95. The measurement has to be fixed before any new
  strategy means anything — otherwise I would just be manufacturing more fiction.
- **Repo map / SaaS architecture docs** — the two agents for these could not launch
  during the outage.
- The `.env` file was never opened.

## 6. My recommendation

**Do not restart the bot.** Two separate reasons, and the second is the urgent one:

1. No strategy has a demonstrated edge (section 1b). Every group sits within 0.3-2.5
   percentage points of its own breakeven win rate, gross, before costs.
2. Independent of strategy quality, BUG 2 means real risk per trade is several times
   what you configured with no broker lot validation, and BUG 3 means nothing halts a
   losing day. Those are live-money bugs that would hurt even with a good strategy, and
   they are small isolated fixes.

Order I would go in:

1. Fix BUG 1, 2, 3 (small, contained, in `core\main_bot.py`).
2. Run `honest_metrics_from_logs.py` to get exact measured PF per strategy — my 1b
   numbers are implied from win rate and R:R; this replaces them with summed P&L.
3. Re-derive strategies with the fixed harness (`honest_backtest.py`) — costs modelled,
   train/test split, PF measured. Expect most of the 28 to fail. That is the correct
   outcome, not a setback.
4. Only then discuss new strategies or the SaaS build.

One thing worth knowing before step 3: the Mean Reversion M15 group is the *least* bad
of what you have — 53,663 trades and a genuine 2.5-point margin over breakeven is at
least a real statistical signal, unlike the 2:1 group's 0.3 points. If anything here
survives costs, it is that. Test it first, on a broker-accurate spread, and if a 1:1
mean-reversion edge holds on out-of-sample M15 it is worth building on.
