"""
backtest_1year_optimized.py
============================
1-YEAR LIVE MT5 BACKTEST WITH ATR OPTIMIZATION
================================================
- Fetches LIVE MT5 data from today backwards 365 days for all 9 symbols.
- Tests all 6 deployed strategies across all 9 symbols.
- Runs ATR parameter grid search per (strategy, symbol) to find mathematically
  best Breakeven ATR multiplier, Trailing ATR multiplier, and RR ratio.
- Reports both raw baseline results AND optimized results side-by-side.

Symbols: EURUSD, USDJPY, GBPUSD, USDCHF, AUDUSD, USDCAD, NZDUSD, XAUUSD, BTCUSD
Strategies: All 6 from strategies/ plugin folder
Window: 365 days back from TODAY (live MT5 data)

Optimization Grid:
  ATR_BE  : [0.5, 0.8, 1.0, 1.2, 1.5, 2.0]
  ATR_TRAIL: [1.0, 1.5, 2.0, 2.5, 3.0]
  RR_TARGET: [1.5, 2.0, 2.5, 3.0]  (used for TP placement from entry + SL distance * RR)

Output: reports/backtest/1year_optimized_backtest_report.md
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np
import datetime
from pathlib import Path
from itertools import product
import MetaTrader5 as mt5

# ─── Project Root Bootstrap ───────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
ai_agents_dir = str(PROJECT_ROOT / "AI agents")
if ai_agents_dir not in sys.path:
    sys.path.insert(0, ai_agents_dir)

from config.paths import PATHS
from strategies import get_all_strategies

# UTF-8 console safeguard
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# ─── Constants ─────────────────────────────────────────────────────────────────
SYMBOLS      = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "XAUUSD", "BTCUSD"]
INITIAL_BAL  = 10000.0
DAYS_BACK    = 365
TODAY        = datetime.datetime.now(datetime.timezone.utc)
START_DT     = (TODAY - datetime.timedelta(days=DAYS_BACK)).replace(tzinfo=None)
END_DT       = TODAY.replace(tzinfo=None)

# Baseline (previously fixed) parameters
BASELINE_BE    = 1.2
BASELINE_TRAIL = 2.0
BASELINE_BB    = 0.1  # Breakeven buffer multiplier

# Optimization Grid
GRID_BE     = [0.5, 0.8, 1.0, 1.2, 1.5, 2.0]
GRID_TRAIL  = [1.0, 1.5, 2.0, 2.5, 3.0]
GRID_RR     = [1.5, 2.0, 2.5, 3.0]

TF_MAP = {
    "M5" : mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1" : mt5.TIMEFRAME_H1,
    "H4" : mt5.TIMEFRAME_H4,
}

def log(msg):
    print(f"[1Y-OPT] {msg}", flush=True)

# ─── MT5 Data Fetcher ──────────────────────────────────────────────────────────
def fetch_mt5(symbol, timeframe, days=DAYS_BACK):
    mt5_tf = TF_MAP.get(timeframe, mt5.TIMEFRAME_M15)
    mt5.symbol_select(symbol, True)
    bars_per_day = {"M5": 288, "M15": 96, "M30": 48, "H1": 24, "H4": 6}.get(timeframe, 96)
    count = bars_per_day * (days + 30)  # 30-day extra lookback buffer for indicators
    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
    if rates is None or len(rates) == 0:
        return None
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = df.rename(columns={'tick_volume': 'volume'}).drop(columns=['spread', 'real_volume'], errors='ignore')
    df = df[['time', 'open', 'high', 'low', 'close', 'volume']].sort_values('time').reset_index(drop=True)
    return df

# ─── Technical Indicators ──────────────────────────────────────────────────────
def compute_atr(df, period=14):
    """Compute ATR using Wilder's smoothing method."""
    h = df['high']
    l = df['low']
    c = df['close'].shift(1)
    tr = pd.concat([
        h - l,
        (h - c).abs(),
        (l - c).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    return atr

def compute_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).ewm(com=period - 1, min_periods=period).mean()
    loss = (-delta.where(delta < 0, 0.0)).ewm(com=period - 1, min_periods=period).mean()
    rs = gain / (loss + 1e-9)
    return 100 - (100 / (1 + rs))

def compute_indicators(df):
    df = df.copy()
    df['atr14']     = compute_atr(df, 14)
    df['atr7']      = compute_atr(df, 7)
    df['rsi14']     = compute_rsi(df['close'], 14)
    df['ema20']     = df['close'].ewm(span=20, adjust=False).mean()
    df['ema50']     = df['close'].ewm(span=50, adjust=False).mean()
    df['ema200']    = df['close'].ewm(span=200, adjust=False).mean()
    df['sma20']     = df['close'].rolling(20).mean()
    df['bb_std']    = df['close'].rolling(20).std()
    df['bb_upper']  = df['sma20'] + 2 * df['bb_std']
    df['bb_lower']  = df['sma20'] - 2 * df['bb_std']
    df['macd']      = df['close'].ewm(span=12).mean() - df['close'].ewm(span=26).mean()
    df['macd_sig']  = df['macd'].ewm(span=9).mean()
    df['vol_ratio'] = df['volume'] / (df['volume'].rolling(20).mean() + 1e-9)
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0)
    return df

def get_symbol_info(symbol):
    info = mt5.symbol_info(symbol)
    if info:
        point    = info.point
        spread   = (info.spread or 15) * point
        contract = info.trade_contract_size or (100.0 if "XAU" in symbol else 100000.0)
        return contract, spread
    if "BTC" in symbol: return 1.0, 20.0
    if "XAU" in symbol: return 100.0, 0.35
    if "JPY" in symbol: return 100000.0, 0.02
    return 100000.0, 0.00015

# ─── Core Backtest Engine ──────────────────────────────────────────────────────
def run_backtest(df_m15, df_h1, symbol, signal_fn,
                 atr_be, atr_trail, rr_target):
    """
    Bar-by-bar M15 backtest using H1 ATR for SL/TP sizing.
    signal_fn(df_m15_slice, df_h1_slice) -> ('BUY'|'SELL'|None, confidence)
    """
    if df_m15 is None or len(df_m15) < 100:
        return []

    contract, spread = get_symbol_info(symbol)
    risk_dollars  = INITIAL_BAL * 0.01  # Risk 1% per trade

    # Pre-compute ATR on H1 for SL sizing (more stable than M15)
    if df_h1 is not None and len(df_h1) > 50:
        df_h1 = compute_indicators(df_h1)
        has_h1 = True
    else:
        has_h1 = False

    df_m15 = compute_indicators(df_m15)

    # Find start index at START_DT
    start_indices = df_m15[df_m15['time'] >= START_DT].index
    if len(start_indices) == 0:
        return []
    start_idx = max(100, int(start_indices[0]))

    trades      = []
    in_pos      = False
    pos_type    = None
    pos_entry   = 0.0
    pos_sl      = 0.0
    pos_tp      = 0.0
    pos_lot     = 0.01
    pos_atr     = 0.0
    pos_time    = None
    be_done     = False

    for i in range(start_idx, len(df_m15)):
        bar         = df_m15.iloc[i]
        curr_time   = bar['time']
        curr_close  = bar['close']
        curr_high   = bar['high']
        curr_low    = bar['low']
        bar_atr14   = bar['atr14']

        # ── Manage Open Position ───────────────────────────────────────────────
        if in_pos:
            exited = False
            exit_p = 0.0
            exit_r = ""

            if pos_type == 'BUY':
                move = curr_high - pos_entry
                if curr_high >= pos_tp:
                    exited = True; exit_p = pos_tp; exit_r = "TP"
                elif curr_low <= pos_sl:
                    exited = True; exit_p = pos_sl; exit_r = "SL"
                else:
                    be_trigger  = pos_atr * atr_be
                    trail_dist  = pos_atr * atr_trail
                    spread_buf  = max(spread * 1.5, pos_atr * BASELINE_BB)
                    if move >= be_trigger and not be_done:
                        new_be = pos_entry + spread_buf
                        if new_be > pos_sl:
                            pos_sl = new_be; be_done = True
                    if move >= trail_dist:
                        raw_trail = curr_close - trail_dist
                        new_trail = max(raw_trail, pos_entry + spread_buf)
                        if new_trail > pos_sl:
                            pos_sl = new_trail

            elif pos_type == 'SELL':
                move = pos_entry - curr_low
                if curr_low <= pos_tp:
                    exited = True; exit_p = pos_tp; exit_r = "TP"
                elif curr_high >= pos_sl:
                    exited = True; exit_p = pos_sl; exit_r = "SL"
                else:
                    be_trigger  = pos_atr * atr_be
                    trail_dist  = pos_atr * atr_trail
                    spread_buf  = max(spread * 1.5, pos_atr * BASELINE_BB)
                    if move >= be_trigger and not be_done:
                        new_be = pos_entry - spread_buf
                        if new_be < pos_sl or pos_sl == 0:
                            pos_sl = new_be; be_done = True
                    if move >= trail_dist:
                        raw_trail = curr_close + trail_dist
                        new_trail = min(raw_trail, pos_entry - spread_buf)
                        if new_trail < pos_sl or pos_sl == 0:
                            pos_sl = new_trail

            if exited:
                pnl = ((exit_p - pos_entry) if pos_type == 'BUY' else (pos_entry - exit_p)) * pos_lot * contract
                trades.append({
                    "entry_time": pos_time, "exit_time": curr_time,
                    "direction": pos_type, "entry": pos_entry,
                    "exit": exit_p, "sl": pos_sl, "tp": pos_tp,
                    "lot": pos_lot, "pnl": round(pnl, 2),
                    "exit_reason": exit_r, "atr_used": pos_atr
                })
                in_pos = False
                continue

        # ── Generate Signal ────────────────────────────────────────────────────
        if not in_pos:
            try:
                direction, atr_val = signal_fn(df_m15.iloc[:i+1],
                                               df_h1[df_h1['time'] <= curr_time] if has_h1 else None)
            except Exception:
                direction, atr_val = None, bar_atr14

            if direction in ('BUY', 'SELL') and atr_val and atr_val > 0:
                # Use ATR for dynamic SL/TP placement
                sl_dist = atr_val * 1.5          # SL = 1.5 ATR from entry
                tp_dist = sl_dist * rr_target    # TP = RR * SL distance
                spread_buf = max(spread, atr_val * 0.05)

                if direction == 'BUY':
                    pos_sl  = curr_close - sl_dist - spread_buf
                    pos_tp  = curr_close + tp_dist
                    pos_entry = curr_close + spread  # account for spread on buy
                else:
                    pos_sl  = curr_close + sl_dist + spread_buf
                    pos_tp  = curr_close - tp_dist
                    pos_entry = curr_close  # sell at market

                risk_dist = abs(pos_entry - pos_sl)
                if risk_dist > 0:
                    pos_lot = max(0.01, min(round(risk_dollars / (risk_dist * contract), 2),
                                           1.0 if "BTC" not in symbol else 0.10))
                else:
                    pos_lot = 0.01

                in_pos    = True
                pos_type  = direction
                pos_atr   = atr_val
                pos_time  = curr_time
                be_done   = False

    return trades

# ─── Strategy Signal Wrappers ──────────────────────────────────────────────────
def make_signal_fn(strategy_plugin, symbol, data_cache, contract):
    """Wraps a strategy plugin into the (df_m15_slice, df_h1_slice) -> (dir, atr) interface."""
    def fn(df_m15_slice, df_h1_slice):
        curr_time = df_m15_slice.iloc[-1]['time']

        def get_data_cb(tf):
            df = data_cache.get(symbol, {}).get(tf)
            if df is None: return None
            return df[df['time'] <= curr_time].copy()

        try:
            sig = strategy_plugin.check_signal(symbol, get_data_cb, INITIAL_BAL, contract)
            if sig is not None:
                # Compute ATR from latest slice
                atr = df_m15_slice['atr14'].iloc[-1] if 'atr14' in df_m15_slice.columns else (df_m15_slice['close'].iloc[-1] * 0.003)
                return sig.signal, float(atr)
        except Exception:
            pass
        return None, 0.0

    return fn

# ─── Performance Metrics ───────────────────────────────────────────────────────
def calc_metrics(trades, symbol):
    if not trades:
        return None
    df = pd.DataFrame(trades)
    total   = len(df)
    wins    = len(df[df['pnl'] > 0])
    losses  = len(df[df['pnl'] <= 0])
    wr      = wins / total * 100 if total else 0
    tot_pnl = df['pnl'].sum()
    gp      = df[df['pnl'] > 0]['pnl'].sum()
    gl      = abs(df[df['pnl'] < 0]['pnl'].sum())
    pf      = (gp / gl) if gl > 0 else (gp if gp > 0 else 1.0)
    avg     = tot_pnl / total if total else 0

    # Drawdown
    equity = INITIAL_BAL + df['pnl'].cumsum()
    peak   = equity.cummax()
    dd     = (equity - peak) / peak * 100
    max_dd = abs(dd.min())

    # Sharpe (simplified daily returns)
    daily_pnl = df.groupby(df['exit_time'].dt.date)['pnl'].sum()
    sharpe    = (daily_pnl.mean() / (daily_pnl.std() + 1e-9)) * (252 ** 0.5)

    return {
        "total": total, "wins": wins, "losses": losses, "wr": wr,
        "pnl": tot_pnl, "pf": pf, "avg": avg,
        "max_dd": max_dd, "sharpe": sharpe
    }

# ─── Grid Optimization ────────────────────────────────────────────────────────
def optimize_params(signal_fn, df_m15, df_h1, symbol):
    """
    Grid-search ATR_BE x ATR_TRAIL x RR_TARGET and return best combo by Profit Factor.
    """
    best_score  = -1e9
    best_params = (BASELINE_BE, BASELINE_TRAIL, 2.0)
    best_metrics = None
    results      = []

    for be, trail, rr in product(GRID_BE, GRID_TRAIL, GRID_RR):
        trades = run_backtest(df_m15.copy(), df_h1, symbol, signal_fn, be, trail, rr)
        m = calc_metrics(trades, symbol)
        if m is None or m["total"] < 5:   # Need at least 5 trades to be meaningful
            continue
        # Score = Profit Factor weighted by trade count and Sharpe
        score = m["pf"] * np.log(m["total"] + 1) * max(0.1, m["sharpe"])
        results.append({"be": be, "trail": trail, "rr": rr, "score": score, **m})
        if score > best_score:
            best_score   = score
            best_params  = (be, trail, rr)
            best_metrics = m

    return best_params, best_metrics, results

# ─── Main Orchestrator ────────────────────────────────────────────────────────
def run_1year_optimized_backtest():
    log("=" * 72)
    log(f"🚀 1-YEAR LIVE MT5 BACKTEST + ATR OPTIMIZATION")
    log(f"   Period: {START_DT.strftime('%Y-%m-%d')} to {END_DT.strftime('%Y-%m-%d')}")
    log(f"   Symbols: {', '.join(SYMBOLS)}")
    log(f"   Grid: {len(GRID_BE)} BE x {len(GRID_TRAIL)} TRAIL x {len(GRID_RR)} RR = {len(GRID_BE)*len(GRID_TRAIL)*len(GRID_RR)} combos per (strategy, symbol)")
    log("=" * 72)

    if not mt5.initialize():
        log("❌ MT5 init failed!"); return

    strategies = get_all_strategies()
    log(f"Loaded {len(strategies)} strategy plugins.")

    # ── Fetch & Cache All Symbol Data ────────────────────────────────────────
    data_cache = {}
    for sym in SYMBOLS:
        data_cache[sym] = {}
        log(f"Fetching 1-year MT5 data for {sym}...")
        for tf in ["M15", "M30", "H1", "H4"]:
            df = fetch_mt5(sym, tf, days=DAYS_BACK)
            if df is not None:
                df = compute_indicators(df)
                data_cache[sym][tf] = df

    # ── Run Baseline + Optimized Backtest ────────────────────────────────────
    report_rows_by_symbol  = {}  # symbol -> list of result dicts
    report_rows_by_strat   = {}  # strategy -> list of result dicts
    optimized_params_log   = []  # for the parameters table
    all_baseline_trades    = []
    all_optimized_trades   = []

    for strategy in strategies:
        log(f"\n{'─'*60}")
        log(f"Strategy: {strategy.name}")
        for sym in SYMBOLS:
            df_m15 = data_cache.get(sym, {}).get("M15")
            df_h1  = data_cache.get(sym, {}).get("H1")
            if df_m15 is None or len(df_m15) < 200:
                continue

            contract, spread = get_symbol_info(sym)
            sig_fn = make_signal_fn(strategy, sym, data_cache, contract)

            # ── Baseline (fixed params) ──────────────────────────────────────
            baseline_trades = run_backtest(df_m15.copy(), df_h1, sym, sig_fn,
                                           BASELINE_BE, BASELINE_TRAIL, 2.0)
            bm = calc_metrics(baseline_trades, sym)

            # ── Optimization ────────────────────────────────────────────────
            log(f"  Optimizing {sym}... ({len(GRID_BE)*len(GRID_TRAIL)*len(GRID_RR)} combos)")
            (opt_be, opt_trail, opt_rr), om, _ = optimize_params(sig_fn, df_m15, df_h1, sym)
            
            # Tag trades for portfolio aggregation
            for t in baseline_trades:
                t["strategy"] = strategy.name; t["symbol"] = sym
            all_baseline_trades.extend(baseline_trades)

            if om:
                # Run optimized trades for portfolio curve
                opt_trades = run_backtest(df_m15.copy(), df_h1, sym, sig_fn, opt_be, opt_trail, opt_rr)
                for t in opt_trades:
                    t["strategy"] = strategy.name; t["symbol"] = sym
                all_optimized_trades.extend(opt_trades)

            row = {
                "strategy": strategy.name, "symbol": sym,
                "b_trades": bm["total"] if bm else 0,
                "b_wr":     bm["wr"]    if bm else 0,
                "b_pnl":    bm["pnl"]   if bm else 0,
                "b_pf":     bm["pf"]    if bm else 0,
                "b_dd":     bm["max_dd"] if bm else 0,
                "o_trades": om["total"] if om else 0,
                "o_wr":     om["wr"]    if om else 0,
                "o_pnl":    om["pnl"]   if om else 0,
                "o_pf":     om["pf"]    if om else 0,
                "o_dd":     om["max_dd"] if om else 0,
                "opt_be":   opt_be, "opt_trail": opt_trail, "opt_rr": opt_rr,
            }
            report_rows_by_symbol.setdefault(sym, []).append(row)
            report_rows_by_strat.setdefault(strategy.name, []).append(row)
            optimized_params_log.append(row)

            log(f"  {sym}: Baseline PnL=${bm['pnl']:+.2f} PF={bm['pf']:.2f} | Best (BE={opt_be} TRAIL={opt_trail} RR={opt_rr}) Opt PnL=${om['pnl']:+.2f} PF={om['pf']:.2f}" if bm and om else f"  {sym}: insufficient data")

    mt5.shutdown()

    # ── Build Portfolio Summary ───────────────────────────────────────────────
    def portfolio_summary(trades):
        if not trades: return {}
        df = pd.DataFrame(trades).sort_values("exit_time")
        equity = INITIAL_BAL
        peak   = INITIAL_BAL
        max_dd = 0.0
        for _, r in df.iterrows():
            equity += r["pnl"]
            peak    = max(peak, equity)
            dd      = (peak - equity) / peak * 100
            max_dd  = max(max_dd, dd)
        tot_wins  = len(df[df["pnl"] > 0])
        tot_loss  = len(df[df["pnl"] <= 0])
        tot_pnl   = df["pnl"].sum()
        return {
            "equity": equity, "pnl": tot_pnl,
            "trades": len(df), "wins": tot_wins, "losses": tot_loss,
            "wr": tot_wins / len(df) * 100,
            "ret_pct": (equity - INITIAL_BAL) / INITIAL_BAL * 100,
            "max_dd": max_dd
        }

    bp = portfolio_summary(all_baseline_trades)
    op = portfolio_summary(all_optimized_trades)

    # ── Build Markdown Report ─────────────────────────────────────────────────
    lines = [
        "# 📊 1-Year Live MT5 Backtest + ATR Optimization Report",
        f"*Period: {START_DT.strftime('%Y-%m-%d')} → {END_DT.strftime('%Y-%m-%d')} (365 Days | Live MT5 Tick Data)*",
        f"*Assets: EURUSD · USDJPY · GBPUSD · USDCHF · AUDUSD · USDCAD · NZDUSD · XAUUSD · BTCUSD*",
        f"*Strategies: {len(strategies)} deployed production plugins*",
        "",
        "> **Optimization Grid**: ATR_BE ∈ {0.5…2.0} × ATR_TRAIL ∈ {1.0…3.0} × RR ∈ {1.5…3.0} | Scored by: PF × log(Trades) × Sharpe",
        "",
        "---",
        "",
        "## 🏦 Portfolio Comparison: Baseline vs Optimized",
        "",
        "| Metric | Baseline (Fixed 1.2 BE / 2.0 TRAIL) | Optimized (Best ATR per pair) |",
        "|--------|--------------------------------------|-------------------------------|",
        f"| **Final Balance** | ${bp.get('equity', 0):,.2f} | **${op.get('equity', 0):,.2f}** |",
        f"| **Net Profit** | ${bp.get('pnl', 0):+,.2f} | **${op.get('pnl', 0):+,.2f}** |",
        f"| **Total Return** | {bp.get('ret_pct', 0):+.2f}% | **{op.get('ret_pct', 0):+.2f}%** |",
        f"| **Total Trades** | {bp.get('trades', 0)} | {op.get('trades', 0)} |",
        f"| **Win Rate** | {bp.get('wr', 0):.1f}% | **{op.get('wr', 0):.1f}%** |",
        f"| **Max Drawdown** | {bp.get('max_dd', 0):.2f}% | **{op.get('max_dd', 0):.2f}%** |",
        "",
        "---",
        "",
        "## 📈 Per-Symbol Performance: Baseline vs Optimized",
        "",
        "| Symbol | B-Trades | B-WR | B-PnL | B-PF | O-Trades | O-WR | O-PnL | O-PF | Best ATR_BE | Best TRAIL | Best RR |",
        "|--------|----------|------|-------|------|----------|------|-------|------|-------------|------------|---------|",
    ]

    # Aggregate per symbol
    sym_agg = {}
    for row in optimized_params_log:
        s = row["symbol"]
        if s not in sym_agg:
            sym_agg[s] = {"b_pnl":0,"b_pf":[],"b_wr":[],"b_trades":0,"o_pnl":0,"o_pf":[],"o_wr":[],"o_trades":0,"params":[]}
        sym_agg[s]["b_pnl"]   += row["b_pnl"]
        sym_agg[s]["b_pf"].append(row["b_pf"])
        sym_agg[s]["b_wr"].append(row["b_wr"])
        sym_agg[s]["b_trades"]+= row["b_trades"]
        sym_agg[s]["o_pnl"]   += row["o_pnl"]
        sym_agg[s]["o_pf"].append(row["o_pf"])
        sym_agg[s]["o_wr"].append(row["o_wr"])
        sym_agg[s]["o_trades"]+= row["o_trades"]
        sym_agg[s]["params"].append((row["opt_be"], row["opt_trail"], row["opt_rr"], row["o_pnl"]))

    for sym in SYMBOLS:
        if sym not in sym_agg: continue
        a = sym_agg[sym]
        # Best params = highest o_pnl contribution
        best_p = max(a["params"], key=lambda x: x[3])
        b_pf   = np.mean(a["b_pf"]) if a["b_pf"] else 0
        b_wr   = np.mean(a["b_wr"]) if a["b_wr"] else 0
        o_pf   = np.mean(a["o_pf"]) if a["o_pf"] else 0
        o_wr   = np.mean(a["o_wr"]) if a["o_wr"] else 0
        lines.append(
            f"| **{sym}** | {a['b_trades']} | {b_wr:.1f}% | **${a['b_pnl']:+,.2f}** | {b_pf:.2f} | "
            f"{a['o_trades']} | {o_wr:.1f}% | **${a['o_pnl']:+,.2f}** | {o_pf:.2f} | "
            f"`{best_p[0]}` | `{best_p[1]}` | `{best_p[2]}` |"
        )

    # Per-strategy x symbol detail
    lines.extend([
        "",
        "---",
        "",
        "## 🧩 Optimized Parameters per Strategy × Symbol",
        "",
        "| Strategy | Symbol | Baseline PnL | Optimized PnL | Improvement | Best ATR_BE | Best TRAIL | Best RR | Opt Win Rate | Opt Profit Factor |",
        "|----------|--------|-------------|---------------|-------------|-------------|------------|---------|-------------|-------------------|",
    ])

    opt_rows_sorted = sorted(optimized_params_log, key=lambda x: x["o_pnl"], reverse=True)
    for row in opt_rows_sorted:
        if row["b_trades"] == 0 and row["o_trades"] == 0:
            continue
        improvement = row["o_pnl"] - row["b_pnl"]
        imp_str = f"+${improvement:,.2f}" if improvement >= 0 else f"-${abs(improvement):,.2f}"
        status = "🟢" if row["o_pnl"] > 50 else ("🟡" if row["o_pnl"] >= -50 else "🔴")
        lines.append(
            f"| {status} {row['strategy']} | **{row['symbol']}** | "
            f"${row['b_pnl']:+,.2f} | **${row['o_pnl']:+,.2f}** | {imp_str} | "
            f"`{row['opt_be']}` | `{row['opt_trail']}` | `{row['opt_rr']}` | "
            f"{row['o_wr']:.1f}% | {row['o_pf']:.2f} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 📐 Mathematical Optimization Notes",
        "",
        "- **ATR_BE**: ATR multiplier at which Stop Loss moves to breakeven. Lower = tighter (more BE exits). Higher = fewer choke-outs, more exposure.",
        "- **ATR_TRAIL**: ATR distance for trailing stop below price peak. Higher = more room for trends to breathe.",
        "- **RR_TARGET**: Risk:Reward ratio used to set Take Profit distance. E.g. RR=2.5 means TP is 2.5x the SL distance from entry.",
        "- **Score Function**: `Profit Factor × log(Trade Count + 1) × max(0.1, Annualized Sharpe)` — balances edge quality, statistical validity, and risk-adjusted return.",
        "",
        "---",
        f"*Report generated: {END_DT.strftime('%Y-%m-%d %H:%M')} UTC | Script: `scripts/backtest_1year_optimized.py`*"
    ])

    report_path = PROJECT_ROOT / "reports" / "backtest" / "1year_optimized_backtest_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    log("\n" + "\n".join(lines))
    log(f"\n✅ Done! Report: {report_path}")

if __name__ == "__main__":
    run_1year_optimized_backtest()
