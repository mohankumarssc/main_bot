# 02 — Live Code Audit (order / lot / SL-TP / state)

Auditor: CODE AUDITOR. Read-only pass over `core/main_bot.py`, `core/regime_router.py`,
`agents/risk_signal_agent.py`, `config/paths.py`, `data/live/optimized_config.json`.
Scope: money-losing correctness defects only. Builds on the already-verified facts
(single-direction JSON strategies, ATR multiplier constants, regime substring match,
non-durable config writes, absence of a live strategy-quality gate).

Ranked by expected money lost. CONFIRMED = read the code, it definitely does this.

---

## 1. CONFIRMED — Breakeven/trailing use M15 ATR while the SL was sized on the strategy's own timeframe ATR

**`core/main_bot.py:1957-1958`** (`breakeven_trigger = ATR_MULT_BREAK_EVEN * atr`,
`trailing_trigger = ATR_MULT_TRAIL * atr`) fed by
**`core/main_bot.py:1910`** (`atr = self.get_latest_atr()`) →
**`core/main_bot.py:2018-2022`** (`get_latest_atr` reads `self.get_recent_data(self.ENTRY_TIMEFRAME)`,
and `ENTRY_TIMEFRAME` is `"M15"` for every symbol — `main_bot.py:739`, configs at `:110`, `:125`, `:143`).

The SL that defines 1R was computed from a *different* ATR:
**`core/main_bot.py:1543`** `atr_at_entry = last_row['atr_14']` and
**`core/main_bot.py:1546`** `sl = entry_price -/+ (atr_at_entry * atr_sl_mult)` — where `last_row`
comes from the **strategy's own timeframe** (`timeframe = strategy.get("timeframe", "M15")`, `:1411`;
`df = self.get_recent_data(timeframe)`, `:1419`).

`data/live/optimized_config.json` holds 76 timeframe declarations spread across
**M1 (2), M5 (12), M15 (37), M30 (13), H1 (4), H4 (8)**, with `atr_sl_mult` 0.75 (17), 1.0 (2), 1.25 (1), 2.0 (1)
and `atr_tp_mult` 1.5 (17), 2.0 (2), 2.5 (1), 4.0 (1). So 39 of 76 rules run on a timeframe other than M15,
and the mismatch is structural, not hypothetical.

Two opposite failure modes, both lose money:

**(a) H4/H1 rules — breakeven fires far too early, converting winners into scratches.**
`ATR_H4 / ATR_M15 ≈ sqrt(240/15) = 4`. Concrete: XAUUSD H4 rule, `atr_sl_mult=0.75`,
`ATR_H4 = $12` → SL is $9 away (= 1R), TP `1.5 × 12 = $18` (= 2R). `ATR_M15 = $3` →
`breakeven_trigger = 1.2 × 3 = $3.60`, i.e. **0.4R**. Price ticks $3.60 in favour, SL is slammed to
`entry + spread_buf` (`:1966`), and any normal H4 pullback scratches the trade for ~$0 minus spread.
The trade needed $18 to win and was disarmed at $3.60. Losers still pay the full $9.
Expectancy goes negative even at a good hit rate: a rule that would be +2R/-1R becomes ~0R/-1R.
This is the classic slow grind-down signature and matches the ~$950 → ~$882 bleed.
Note `main_bot.py:173` claims raising `ATR_MULT_BREAK_EVEN` 0.5 → 1.2 fixed "0.0 exits" —
it did not, because the units on the two sides of the comparison are different.

**(b) M1/M5 rules — breakeven and trailing never fire at all.**
`ATR_M15 / ATR_M1 ≈ sqrt(15) ≈ 3.9`. Concrete: EURUSD M1 rule, `ATR_M1 = 0.00008`, `atr_sl_mult=0.75`
→ SL 0.00006 away (1R), TP `1.5 × 0.00008 = 0.00012` (2R). `ATR_M15 = 0.00031` →
`breakeven_trigger = 1.2 × 0.00031 = 0.00037` ≈ **6R**, `trailing_trigger = 2.0 × 0.00031` ≈ **10R**.
Both are far beyond the 2R TP, so `unrealized_move > breakeven_trigger` (`:1963`) and
`> trailing_trigger` (`:1972`) are unreachable. 14 rules (M1+M5) run with **zero** breakeven and
**zero** trailing protection — every one is a naked full-SL-or-full-TP bet.

Same defect also poisons `spread_buf = max(self.get_spread() * 1.5, atr * BREAKEVEN_BUFFER_MULT)` (`:1962`).

Fix direction: capture the entry ATR *and its timeframe* on the position at fill time and manage
against that, or key `get_latest_atr` off the originating strategy's timeframe.

---

## 2. CONFIRMED — `min_lot` floor silently overrides the risk cap; broker volume limits never read

**`core/main_bot.py:1312`** `final_lot = round(max(min_lot, min(scaled_lot, max_lot)), 2)`

`max(min_lot, ...)` means the risk calculation is a *ceiling only*. When correct sizing says
"smaller than 0.01 lot", the bot trades 0.01 anyway and takes whatever loss that implies.
`min_lot`/`max_lot` are hardcoded per symbol (`:1238` XAUUSD `0.01, 0.05`, `:1242` BTCUSD `0.01, 0.02`,
`:1246`/`:1250` forex `0.01, 0.20`) — `symbol_info.volume_min`, `volume_max`, `volume_step` are
**never** read anywhere in the file (grep: zero hits).

Concrete: equity $882, `MAX_RISK_PCT = 1.0` (`:162`) → `risk_dollars = $8.82`. ICSRS Stage 1 is
locked at `0.5` (`:1267-1270`, and see finding 10 — it never leaves Stage 1), so the target risk is
~$4.41. Take the XAUUSD H4 rule with `atr_sl_mult = 2.0` and `ATR_H4 = $15` → `sl_distance = $30`.
`raw_lot = 8.82 / (30 × 100) = 0.0029`; `× 0.5 = 0.0015`; `max(0.01, 0.0015)` = **0.01**.
Realised risk = `30 × 100 × 0.01 = $30` = **3.4% of equity on one trade — 6.8× the intended 0.5%**.
With the per-symbol cap bypass (finding 4) that is ~10% of the account committed in one direction in one cycle.

Second-order: if the broker's `volume_min` for XAUUSD is 0.10 (common on non-micro accounts) every
order is rejected with `10014 invalid volume` and the bot silently never trades that symbol —
`place_trade` only logs (`:1891`) and returns False.

---

## 3. CONFIRMED — SL/TP are computed off a stale bar close but the order fills at the live tick; no stops-level, no side check, no `order_check`

**`core/main_bot.py:1542-1547`** `entry_price = last_row['close']` … `sl`/`tp` derived from it.
**`core/main_bot.py:1852/1855`** the actual fill price is `tick.ask` / `tick.bid`.
**`core/main_bot.py:1860-1874`** the request ships `sl`/`tp` **unchanged** from the stale entry.

There is no validation between those two points:
- no `SYMBOL_TRADE_STOPS_LEVEL` / `trade_stops_level` check (grep: zero hits in the file),
- no check that `sl` is on the loss side of the *actual* fill price,
- no `mt5.order_check()` call anywhere (grep: zero hits),
- `mt5.order_send` result is dereferenced as `result.retcode` at **`:1875`** with **no `None` guard** —
  compare `:1946` where the author *did* write `if result and result.retcode in (...)`. Same bug at **`:2015`**.

Concrete: XAUUSD M15 rule, `last_row['close'] = 2400.00` on the **still-forming** bar,
`atr_at_entry = 2.0`, `atr_sl_mult = 0.75` → `sl = 2398.50`, `tp = 2403.00`. The 30-second loop
(`:2266`) re-evaluates and by the time `place_trade` runs, gold has ticked to `tick.ask = 2401.20`.
The order fills at 2401.20 with SL still at 2398.50: true risk is $2.70, not the $1.50 the lot was
sized for — **80% more risk than budgeted**, and the R:R the trade was accepted on (`:1652`, `:1770`)
is now 0.67 instead of 2.0. If gold instead ticked *down* to 2398.30, the BUY's SL is above the fill
price → `10016 invalid stops`, and because `result.retcode` is read without a `None` guard a terminal-level
failure raises `AttributeError` instead (see finding 5).

Same class of bug on the exit side: **`:2006-2013`** `modify_trade_sl` sends `TRADE_ACTION_SLTP`
with no stops-level check and no verification that `rounded_new` is on the correct side of the
current price, so breakeven/trailing modifies inside the freeze/stops band fail and are only logged (`:2016`).

Also `place_trade` rounds to the **hardcoded** `self.config['decimals']` (`:1859`) — 2 for XAUUSD/BTCUSD
(`:108`, `:123`), 3 for USDJPY (`:155`), 5 for the rest — while `modify_trade_sl` rounds to the real
`symbol_info.digits` (`:1997`). The two paths disagree by construction on any symbol whose broker
digits differ from the table.

---

## 4. CONFIRMED — the per-symbol cap of 2 is enforced outside `run_iteration` and bypassed inside it; profit gate is checked once, before any fill

**`core/main_bot.py:2255-2260`** (outer loop) checks `MAX_PER_SYMBOL = 2` **before** calling
`bot.run_iteration()` at **`:2262`**. Inside `run_iteration`:

- **`:2106`** `trades_to_place = min(MAX_SIGNALS_PER_CYCLE, slots_available)` with
  `MAX_SIGNALS_PER_CYCLE = 3` (`:2086`) and `MAX_OPEN_TRADES = 6` (`:164`).
- **`:2108-2116`** the profit gate is evaluated **once, at the top**, before anything is placed.
- **`:2118-2122`** the JSON engine places one trade, `trades_to_place -= 1`.
- **`:2131-2155`** the custom-strategy loop places up to `trades_to_place` more.
- **`:2142-2145`** the only mid-cycle re-check is the **global** cap (`MAX_OPEN_TRADES`) — the
  per-symbol cap is never re-checked, and neither is the profit gate.

Concrete: flat account, XAUUSD passes the outer check (0 positions < 2). `check_profit_gate` returns
`(True, 0, 0)` because there are no positions (`:2072-2075`). JSON engine fires a LONG (all JSON
strategies are single-direction — `:1411`, `:1541`), then two custom signals fire. Result: **3 XAUUSD
positions opened in one iteration** against a documented per-symbol cap of 2 (`:2207` even logs
"Per-symbol cap: 2"). Because the JSON side is direction-locked and the custom signals are ranked by
R:R with no direction diversification (`:1836`), all three are typically the same direction — 3×
correlated risk. Combined with finding 2, that is ~10% of a $882 account on one side of gold.

---

## 5. CONFIRMED — any non-`KeyboardInterrupt` exception kills the bot with positions still open and unmanaged

**`core/main_bot.py:2212-2274`** (`run_continuous_both`) and **`:2164-2174`** (`run_continuous`) wrap the
entire `while True:` in `try: … except KeyboardInterrupt: … finally: mt5.shutdown()`.
`bot.run_iteration()` (`:2262`) and `bot.manage_trades()` (`:2246`) have **no inner `try`**.

Concrete: MT5 drops the terminal connection for one call. `mt5.order_send` returns `None`, and
**`:2015`** `if result.retcode != mt5.TRADE_RETCODE_DONE:` raises
`AttributeError: 'NoneType' object has no attribute 'retcode'`. That propagates out of
`modify_trade_sl` → `manage_trades` → `run_iteration` → past `except KeyboardInterrupt` → into
`finally: mt5.shutdown()`, and the **process exits**. Live positions remain open on the broker with
whatever SL/TP they had, and nothing is trailing them, moving them to breakeven, or taking partial TPs.
Identical exposure at **`:1875`** in `place_trade`.

Secondary: the same unguarded `result.retcode` at `:2015` sits inside the `for pos in positions:` loop
(`:1906`), so it aborts management of every *remaining* position in that pass even when it does not kill
the process.

---

## 6. CONFIRMED — `manage_trades` has no magic-number filter, so it rewrites the SLs of the user's manual trades

**`core/main_bot.py:1895`** `positions = mt5.positions_get(symbol=self.SYMBOL)` — no `magic` filter,
and `MAGIC_NUMBER = 123456` (`:165`) is a single shared constant across all symbol instances.
Every position on the symbol then flows through breakeven (`:1963-1971`) and trailing (`:1972-1986`).

Concrete: the user manually opens a long-term XAUUSD swing position with a deliberately wide $40 SL.
The bot's next `manage_trades` pass sees `unrealized_move > 1.2 × ATR_M15` (≈ $3.60), calls
`modify_trade_sl(ticket, price_open + spread_buf)` (`:1970`) and **moves the user's SL to breakeven**.
The swing trade is then scratched out on the next pullback. The user never asked the bot to touch it.
Same path can partial-close it if the ticket ever lands in `partial_tp_tracker`.

`check_profit_gate` (`:2072`) and the slot counters (`:2099`, `:2142`, `:2249`) likewise count
manual positions as bot positions, so manual trades also consume the bot's 6 slots.

---

## 7. CONFIRMED — the currently-forming bar is included in the data, so rules fire on intrabar noise that never exists at bar close

**`core/main_bot.py:1110`** `rates = mt5.copy_rates_from_pos(self.SYMBOL, tf_const, 0, 250)` —
`start_pos = 0` is the **incomplete** bar, and it is never dropped (`:1123` returns the frame as-is).
**`:1507`** `last_row = df.iloc[-1]` is therefore the forming bar, and the rule conditions
(`:1526-1529`), `entry_price` (`:1542`) and `atr_at_entry` (`:1543`) are all evaluated on it.

Concrete: an M15 rule requires `rsi_14 <= 30`. The loop runs every 30s (`:2266`), so the same forming
M15 bar is evaluated up to 30 times. A single spike takes intrabar RSI to 29.4, the rule fires, and the
bar closes back at RSI 34 — a signal that **never existed on closed-bar data**. The mined rules in
`data/live/optimized_config.json` were fit on closed bars, so live behaviour and backtest behaviour
diverge systematically toward more, worse trades. This is a concrete mechanism for the known
"backtest numbers are not trustworthy" gap. `atr_14` on a partial bar is also understated, which
shrinks the SL and inflates the lot via `:1253`.

The per-rule cooldown (`:1441-1445`, registered at `:1677` as `df['time'].iloc[-1]`, the bar *open*
time) does correctly throttle re-entry to one per 2 bars, so this does not stack duplicates — it
changes *which* trades are taken, not how many.

---

## 8. CONFIRMED — `MAX_DAILY_LOSS_PCT` is declared and never used: there is no drawdown kill switch

**`core/main_bot.py:163`** `MAX_DAILY_LOSS_PCT = 15.0`. Grep across the whole file returns
**exactly one hit** — the declaration. Nothing reads it.

Concrete: the bot has an unbroken losing session. `MAX_OPEN_TRADES = 6` positions cycle through
SL after SL and there is no equity-, daily-loss- or drawdown-based halt anywhere in the trading path
(`run_iteration` gates on market open, slot counts and the profit gate only, `:2093-2116`). The account
bleeds until the user notices and stops it manually — which is what appears to have happened
($950 → $882). Note that even if wired up, 15% of $882 is $132, which is far too loose for this account size.

---

## 9. CONFIRMED — profit-gate spread cost is ~100× too large, so the gate is a permanent block rather than a threshold

**`core/main_bot.py:2052-2054`**
```
spread      = self.get_spread()                    # PRICE units (:1218-1222, tick.ask - tick.bid)
pip_value   = self.config.get("pip_value", 0.0001)
spread_cost = spread / pip_value * 10.0            # "rough USD cost for 0.01 lot"
```
`spread / pip_value` yields spread **in pips**; multiplying by `10.0` prices those pips at $10/pip,
which is the **1.00-lot** rate, not 0.01 lot ($0.10/pip). The comment says 0.01 lot. Off by 100×.

Concrete: XAUUSD, spread $0.30, `pip_value = 0.1` (`:120`) → `spread_cost = 0.30/0.1 × 10 = $30`.
`get_profit_gate_usd` takes `max(0.005 × 882 = $4.41, 30 × 3.0 = $90, floor $15)` (`:2034-2038`,
`PROFIT_GATE_SPREAD_MULT = 3.0` at `:194`) = **$90**. On 0.01 lot gold, $90 of unrealised profit
requires a $90 gold move. `check_profit_gate` (`:2081`) therefore returns False essentially forever,
so `run_iteration` returns at `:2110-2116` and no second same-symbol entry is ever added.
Directionally protective, but it means the intended graduated scaling is dead code and the real
same-symbol stacking control is finding 4's bypass, not this gate.

---

## 10. CONFIRMED — ICSRS never leaves Stage 1 for custom strategies, and `confidence` is fed an R:R ratio where a win rate is expected

**`core/main_bot.py:1258`**
`live_trades_for_rule = [t for t in trades if ... t.strategy_name == strategy_style ...]`

The filter compares the stored `strategy_name` against the `strategy_style` argument.
- JSON path passes `strategy_style=rule_name` (`:1639`) — matches, fine.
- Custom path passes **`strategy_style="SCALPING"`** (`:1788`), but the record's `strategy_name` is set
  to `rule_name or f"{strategy.name}-{self.SYMBOL}"` (`:1829-1830`). `"SCALPING"` never equals either,
  so `live_trades_for_rule` is **always empty** → `num_live_trades = 0` → `:1267` locks
  `icsrs_multiplier = 0.5` permanently and `live_win_rate` stays at its 0.50 default (`:1262`).

Custom strategies can therefore never scale risk up on merit *and, more importantly, never scale it
down* — the win-rate feedback loop that was supposed to de-risk a failing strategy is inert.
Combined with the absence of a live strategy-quality gate, nothing in the system reacts to a rule
that is losing.

Separately, **`:1793`** passes `confidence=rr_ratio` (a reward:risk ratio, typically 1.0-4.0) into a
parameter that `:1281` interprets as a win rate in 0..1 (`hist_wr = max(0.01, confidence)`, formula at
`:1282-1288`). With `rr_ratio = 2.0` the Stage-3 denominator becomes `1.5` instead of a
`hist_wr - 0.50` in ±0.5, silently flattening the multiplier toward 0.5. Currently masked by the
Stage-1 lock above, so it is latent rather than active — but it will bite the moment the
`strategy_name` mismatch is fixed.

---

## Checked and found NOT defective (so the team does not re-audit these)

- **Lot-size currency conversion is correct for the configured symbol set.** The
  `JPY/CHF/CAD` branch's `pips_or_dist = sl_distance / entry_price` (`:1247`) is the right
  quote-currency→USD conversion for USDJPY/USDCAD/USDCHF, and the `else` branch's raw
  `sl_distance` (`:1251`) is right for USD-quoted EURUSD/GBPUSD/AUDUSD/NZDUSD. `SYMBOL_CONFIGS`
  (`:104-160`) contains only USD-paired majors plus XAUUSD/BTCUSD, so no cross-pair (EURJPY-style)
  wrong-rate case is reachable today. It *would* break if a cross were added.
- **Trailing cannot walk a stop backwards.** `:1976` / `:1983` clamp with
  `max(raw_sl, price_open + spread_buf)` / `min(raw_sl, price_open - spread_buf)`, and `:1977` / `:1984`
  additionally require the new SL to improve on `current_sl`. Direction handling for SELL is correct
  throughout (`:1966-1968`, `:1974`, `:1981`).
- **`modify_trade_sl` does not wipe the TP.** `current_tp` is preserved from the live position at
  `:2000`; the `tp = 0.0` path (`:1992` + `:2003-2004`) is only reached when the ticket no longer
  exists, in which case the `TRADE_ACTION_SLTP` fails harmlessly.
- **The router and the bot read the same file.** Both use `PATHS["optimized_config"]` =
  `data/live/optimized_config.json` (`config/paths.py:24`; `regime_router.py:49`;
  `risk_signal_agent.py:482`; `main_bot.py:992-993`). The 712-byte `config/optimized_config.json` is
  the separate `optimized_config_router` key (`paths.py:23`) and is stale/unused by this path — not a split-brain bug.
- **JSON-engine cooldown is registered.** `:1677` writes `last_strategy_entry_time[rule_name]`, and the
  bar-open-time arithmetic at `:1441-1445` correctly yields a 2-bar block. (It is in-memory only —
  `:751` — so a restart clears every cooldown; PLAUSIBLE duplicate-entry vector if the healer/watchdog
  restarts the process frequently, but not confirmed to happen.)
- **Partial-TP tracker hygiene is correct.** `:1899` and `:1904` prune closed tickets.

## Not reachable from this audit

- Whether the broker's real `volume_min` / `volume_step` / `trade_stops_level` / `digits` actually differ
  from the hardcoded tables in findings 2 and 3 needs one live `mt5.symbol_info()` dump per symbol.
  The defect (never consulting them) is confirmed; the magnitude depends on that dump.
- `ORDER_FILLING_IOC` is hardcoded at `:1872`, `:1943`, `:2012` with no
  `symbol_info.filling_mode` check. Whether this broker accepts IOC on these symbols is unverified —
  if it does not, every order fails with `10030 unsupported filling mode`. PLAUSIBLE, cheap to confirm
  from the same dump.
