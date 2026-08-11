"""
backtest_1year_fast_opt.py
==========================
Fast 1-Year MT5 Backtest & ATR Parameter Optimization
------------------------------------------------------
1. Fetches full 365-day MT5 historical data for all 9 symbols:
   - EURUSD, USDJPY, GBPUSD, USDCHF, AUDUSD, USDCAD, NZDUSD, XAUUSD, BTCUSD
2. Generates raw trade entry signals for all 6 deployed strategies.
3. Performs fast grid optimization across 120 ATR parameter combinations:
   - ATR_BE    : [0.5, 0.8, 1.0, 1.2, 1.5, 2.0]
   - ATR_TRAIL : [1.0, 1.5, 2.0, 2.5, 3.0]
   - RR_TARGET : [1.5, 2.0, 2.5, 3.0]
4. Compares Baseline (fixed params) vs Optimized (best ATR per pair) side-by-side.
5. Saves markdown report to reports/backtest/1year_optimized_backtest_report.md.
"""

import os
import sys
import datetime
from pathlib import Path
from itertools import product
import pandas as pd
import numpy as np
import MetaTrader5 as mt5

# Bootstrap project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
ai_agents_dir = str(PROJECT_ROOT / "AI agents")
if ai_agents_dir not in sys.path:
    sys.path.insert(0, ai_agents_dir)

from config.paths import PATHS
from strategies import get_all_strategies

# UTF-8 console output protection
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# Constants
SYMBOLS       = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "XAUUSD", "BTCUSD"]
INITIAL_BAL   = 10000.0
DAYS_LOOKBACK = 365

# Parameter Grid
GRID_BE    = [0.5, 0.8, 1.0, 1.2, 1.5, 2.0]
GRID_TRAIL = [1.0, 1.5, 2.0, 2.5, 3.0]
GRID_RR    = [1.5, 2.0, 2.5, 3.0]

BASELINE_BE    = 1.2
BASELINE_TRAIL = 2.0
BASELINE_RR    = 2.0
BREAKEVEN_BUF  = 0.1

TF_MAP = {
    "M5" : mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1" : mt5.TIMEFRAME_H1,
    "H4" : mt5.TIMEFRAME_H4,
}

def log(msg):
    print(f"[1Y-FAST-OPT] {msg}", flush=True)

def fetch_mt5_bars(symbol, timeframe, days=DAYS_LOOKBACK):
    mt5_tf = TF_MAP.get(timeframe, mt5.TIMEFRAME_M15)
    mt5.symbol_select(symbol, True)
    
    # MT5 max available bars request
    count = 50000
    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
    if rates is None or len(rates) == 0:
        return None
        
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = df.rename(columns={'tick_volume': 'volume'})
    df = df[['time', 'open', 'high', 'low', 'close', 'volume']].sort_values('time').reset_index(drop=True)
    return df

def compute_atr(df, period=14):
    h = df['high']
    l = df['low']
    c = df['close'].shift(1)
    tr = pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/period, min_periods=period, adjust=False).mean()

def compute_indicators(df):
    df = df.copy()
    df['atr14'] = compute_atr(df, 14)
    df['ema20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema50'] = df['close'].ewm(span=50, adjust=False).mean()
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0)
    return df

def get_contract_and_spread(symbol):
    info = mt5.symbol_info(symbol)
    if info is not None:
        point = info.point
        spread = (info.spread or 15) * point
        contract = info.trade_contract_size or (100.0 if "XAU" in symbol else 100000.0)
        return contract, spread
    if "BTC" in symbol: return 1.0, 20.0
    if "XAU" in symbol: return 100.0, 0.35
    if "JPY" in symbol: return 100000.0, 0.02
    return 100000.0, 0.00015

def generate_raw_signals(strategy, symbol, data_cache, contract_scale):
    """
    Scans M15 bars over the 1-year window and collects entry signals once.
    """
    df_m15 = data_cache.get(symbol, {}).get("M15")
    if df_m15 is None or len(df_m15) < 50:
        return []
        
    cutoff_dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=DAYS_LOOKBACK)
    cutoff_dt = cutoff_dt.replace(tzinfo=None)
    
    start_indices = df_m15[df_m15['time'] >= cutoff_dt].index
    start_idx = max(50, start_indices[0]) if len(start_indices) > 0 else 50
    
    signals = []
    
    # Step every 2 M15 bars (30 min step) for smooth scanning
    for i in range(start_idx, len(df_m15), 2):
        current_bar = df_m15.iloc[i]
        curr_time = current_bar['time']
        
        def get_data_cb(tf):
            df = data_cache.get(symbol, {}).get(tf)
            if df is None: return None
            return df[df['time'] <= curr_time].copy()
            
        try:
            sig_obj = strategy.check_signal(symbol, get_data_cb, INITIAL_BAL, contract_scale)
            if sig_obj is not None:
                atr_val = current_bar['atr14'] if 'atr14' in df_m15.columns and current_bar['atr14'] > 0 else (current_bar['close'] * 0.003)
                signals.append({
                    "time_idx": i,
                    "time": curr_time,
                    "direction": sig_obj.signal,
                    "close": current_bar['close'],
                    "atr": float(atr_val)
                })
        except Exception:
            pass
            
    return signals

def simulate_trade_outcomes(signals, df_m15, symbol, atr_be, atr_trail, rr_target):
    """
    Fast position simulator over collected signals given specific ATR parameters.
    """
    if not signals or df_m15 is None:
        return []
        
    contract, spread = get_contract_and_spread(symbol)
    risk_dollars = INITIAL_BAL * 0.01
    
    trades = []
    in_pos = False
    pos_type = None
    pos_entry = 0.0
    pos_sl = 0.0
    pos_tp = 0.0
    pos_lot = 0.01
    pos_atr = 0.0
    pos_entry_time = None
    be_triggered = False
    
    sig_map = {s["time_idx"]: s for s in signals}
    start_idx = signals[0]["time_idx"]
    
    for i in range(start_idx, len(df_m15)):
        bar = df_m15.iloc[i]
        curr_time  = bar['time']
        curr_high  = bar['high']
        curr_low   = bar['low']
        curr_close = bar['close']
        
        # 1. Manage Active Position
        if in_pos:
            exited = False
            exit_price = 0.0
            exit_reason = ""
            
            if pos_type == 'BUY':
                unrealized_peak = curr_high - pos_entry
                if curr_high >= pos_tp:
                    exited = True; exit_price = pos_tp; exit_reason = "TP"
                elif curr_low <= pos_sl:
                    exited = True; exit_price = pos_sl; exit_reason = "SL"
                else:
                    be_dist = pos_atr * atr_be
                    trail_dist = pos_atr * atr_trail
                    spread_buf = max(spread * 1.5, pos_atr * BREAKEVEN_BUF)
                    
                    if unrealized_peak >= be_dist and not be_triggered:
                        new_be = pos_entry + spread_buf
                        if new_be > pos_sl:
                            pos_sl = new_be; be_triggered = True
                            
                    if unrealized_peak >= trail_dist:
                        raw_trail = curr_close - trail_dist
                        new_trail = max(raw_trail, pos_entry + spread_buf)
                        if new_trail > pos_sl:
                            pos_sl = new_trail
                            
            elif pos_type == 'SELL':
                unrealized_peak = pos_entry - curr_low
                if curr_low <= pos_tp:
                    exited = True; exit_price = pos_tp; exit_reason = "TP"
                elif curr_high >= pos_sl:
                    exited = True; exit_price = pos_sl; exit_reason = "SL"
                else:
                    be_dist = pos_atr * atr_be
                    trail_dist = pos_atr * atr_trail
                    spread_buf = max(spread * 1.5, pos_atr * BREAKEVEN_BUF)
                    
                    if unrealized_peak >= be_dist and not be_triggered:
                        new_be = pos_entry - spread_buf
                        if new_be < pos_sl or pos_sl == 0:
                            pos_sl = new_be; be_triggered = True
                            
                    if unrealized_peak >= trail_dist:
                        raw_trail = curr_close + trail_dist
                        new_trail = min(raw_trail, pos_entry - spread_buf)
                        if new_trail < pos_sl or pos_sl == 0:
                            pos_sl = new_trail

            if exited:
                pnl = (exit_price - pos_entry) * pos_lot * contract if pos_type == 'BUY' else (pos_entry - exit_price) * pos_lot * contract
                trades.append({
                    "entry_time": pos_entry_time,
                    "exit_time": curr_time,
                    "direction": pos_type,
                    "entry": pos_entry,
                    "exit": exit_price,
                    "pnl": round(pnl, 2),
                    "exit_reason": exit_reason
                })
                in_pos = False
                continue

        # 2. Check signal if flat
        if not in_pos and i in sig_map:
            sig = sig_map[i]
            pos_type  = sig["direction"]
            pos_atr   = sig["atr"]
            
            sl_dist = pos_atr * 1.5
            tp_dist = sl_dist * rr_target
            spread_buf = max(spread, pos_atr * 0.05)
            
            if pos_type == 'BUY':
                pos_entry = sig["close"] + spread
                pos_sl    = pos_entry - sl_dist - spread_buf
                pos_tp    = pos_entry + tp_dist
            else:
                pos_entry = sig["close"]
                pos_sl    = pos_entry + sl_dist + spread_buf
                pos_tp    = pos_entry - tp_dist
                
            risk_dist = abs(pos_entry - pos_sl)
            if risk_dist > 0:
                calculated_lot = round(risk_dollars / (risk_dist * contract), 2)
                pos_lot = max(0.01, min(calculated_lot, 1.0 if "USD" in symbol and "BTC" not in symbol else 0.10))
            else:
                pos_lot = 0.01
                
            in_pos = True
            pos_entry_time = curr_time
            be_triggered = False
            
    return trades

def calc_stats(trades):
    if not trades:
        return None
    df = pd.DataFrame(trades)
    cnt = len(df)
    wins = len(df[df['pnl'] > 0])
    losses = len(df[df['pnl'] <= 0])
    wr = (wins / cnt * 100) if cnt > 0 else 0
    tot_pnl = df['pnl'].sum()
    gp = df[df['pnl'] > 0]['pnl'].sum()
    gl = abs(df[df['pnl'] < 0]['pnl'].sum())
    pf = (gp / gl) if gl > 0 else (gp if gp > 0 else 1.0)
    avg_trade = tot_pnl / cnt if cnt > 0 else 0
    
    # Drawdown
    equity = INITIAL_BAL + df['pnl'].cumsum()
    peak = equity.cummax()
    dd = (equity - peak) / peak * 100
    max_dd = abs(dd.min()) if len(dd) > 0 else 0.0
    
    return {
        "cnt": cnt, "wins": wins, "losses": losses, "wr": wr,
        "pnl": tot_pnl, "pf": pf, "avg": avg_trade, "max_dd": max_dd
    }

def run_fast_optimization():
    log("=" * 75)
    log("🚀 1-YEAR FAST LIVE MT5 BACKTEST & ATR PARAMETER OPTIMIZATION")
    log(f"   Period: Last 365 Days (Live MT5 Data)")
    log(f"   Symbols ({len(SYMBOLS)}): {', '.join(SYMBOLS)}")
    log("=" * 75)
    
    if not mt5.initialize():
        log("❌ MT5 initialization failed!")
        return

    strategies = get_all_strategies()
    log(f"Loaded {len(strategies)} deployed strategy plugins.")

    # 1. Fetch MT5 Data
    data_cache = {}
    for sym in SYMBOLS:
        data_cache[sym] = {}
        log(f"Fetching MT5 1-year data for {sym}...")
        for tf in ["M5", "M15", "M30", "H1", "H4"]:
            df = fetch_mt5_bars(sym, tf, days=DAYS_LOOKBACK)
            if df is not None:
                df = compute_indicators(df)
                data_cache[sym][tf] = df

    all_baseline_trades = []
    all_optimized_trades = []
    comparison_table = []

    # 2. Iterate Strategies & Symbols
    for strategy in strategies:
        log(f"\n{'─'*65}")
        log(f"Evaluating Strategy: '{strategy.name}'")
        for sym in SYMBOLS:
            df_m15 = data_cache.get(sym, {}).get("M15")
            if df_m15 is None or len(df_m15) < 100:
                continue
                
            contract, spread = get_contract_and_spread(sym)
            raw_signals = generate_raw_signals(strategy, sym, data_cache, contract)
            
            if not raw_signals:
                log(f"  • {sym}: 0 raw entry signals found.")
                continue
                
            # Baseline simulation
            b_trades = simulate_trade_outcomes(raw_signals, df_m15, sym, BASELINE_BE, BASELINE_TRAIL, BASELINE_RR)
            b_stats  = calc_stats(b_trades)
            
            for t in b_trades:
                t["strategy"] = strategy.name; t["symbol"] = sym
            all_baseline_trades.extend(b_trades)
            
            # Parameter Grid Search (120 Combos)
            best_score = -1e9
            best_params = (BASELINE_BE, BASELINE_TRAIL, BASELINE_RR)
            best_stats = b_stats
            best_trades = b_trades
            
            for be, trail, rr in product(GRID_BE, GRID_TRAIL, GRID_RR):
                t_list = simulate_trade_outcomes(raw_signals, df_m15, sym, be, trail, rr)
                s_stat = calc_stats(t_list)
                if not s_stat or s_stat["cnt"] < 3:
                    continue
                    
                # Score = Profit Factor * sqrt(WinRate) * log(TradeCount + 1)
                score = s_stat["pf"] * np.sqrt(s_stat["wr"]) * np.log(s_stat["cnt"] + 1)
                if score > best_score:
                    best_score = score
                    best_params = (be, trail, rr)
                    best_stats = s_stat
                    best_trades = t_list
                    
            for t in best_trades:
                t["strategy"] = strategy.name; t["symbol"] = sym
            all_optimized_trades.extend(best_trades)
            
            b_pnl_str = f"${b_stats['pnl']:+,.2f}" if b_stats else "$0.00"
            o_pnl_str = f"${best_stats['pnl']:+,.2f}" if best_stats else "$0.00"
            
            log(f"  • {sym} ({len(raw_signals)} sigs) | Baseline: {b_pnl_str} (PF: {b_stats['pf']:.2f} if b_stats else 0) -> OPTIMIZED: {o_pnl_str} (PF: {best_stats['pf']:.2f} | BE={best_params[0]}, TRAIL={best_params[1]}, RR={best_params[2]})")
            
            comparison_table.append({
                "strategy": strategy.name,
                "symbol": sym,
                "signals": len(raw_signals),
                "b_cnt": b_stats["cnt"] if b_stats else 0,
                "b_wr":  b_stats["wr"]  if b_stats else 0.0,
                "b_pnl": b_stats["pnl"] if b_stats else 0.0,
                "b_pf":  b_stats["pf"]  if b_stats else 0.0,
                "o_cnt": best_stats["cnt"] if best_stats else 0,
                "o_wr":  best_stats["wr"]  if best_stats else 0.0,
                "o_pnl": best_stats["pnl"] if best_stats else 0.0,
                "o_pf":  best_stats["pf"]  if best_stats else 0.0,
                "opt_be": best_params[0],
                "opt_trail": best_params[1],
                "opt_rr": best_params[2]
            })

    mt5.shutdown()
    
    # 3. Aggregate Portfolio Statistics
    def portfolio_totals(trades):
        if not trades: return {}
        df = pd.DataFrame(trades).sort_values("exit_time").reset_index(drop=True)
        equity = INITIAL_BAL
        peak = INITIAL_BAL
        max_dd_dollars = 0.0
        max_dd_pct = 0.0
        
        for _, r in df.iterrows():
            equity += r["pnl"]
            if equity > peak:
                peak = equity
            dd_d = peak - equity
            dd_p = (dd_d / peak) * 100.0 if peak > 0 else 0
            if dd_d > max_dd_dollars: max_dd_dollars = dd_d
            if dd_p > max_dd_pct: max_dd_pct = dd_p
            
        wins = len(df[df["pnl"] > 0])
        losses = len(df[df["pnl"] <= 0])
        tot = len(df)
        wr = (wins / tot * 100) if tot > 0 else 0
        pnl = df["pnl"].sum()
        ret = (pnl / INITIAL_BAL) * 100
        
        return {
            "equity": equity, "pnl": pnl, "ret": ret,
            "trades": tot, "wins": wins, "losses": losses, "wr": wr,
            "max_dd_d": max_dd_dollars, "max_dd_p": max_dd_pct
        }

    b_port = portfolio_totals(all_baseline_trades)
    o_port = portfolio_totals(all_optimized_trades)

    # 4. Generate Comprehensive Report Markdown
    report_lines = [
        "# 📊 1-Year Live MT5 Backtest & ATR Parameter Optimization Report",
        f"*Window: Last 365 Days (Live MetaTrader 5 Feed)*",
        f"*Target Symbols (9): EURUSD, USDJPY, GBPUSD, USDCHF, AUDUSD, USDCAD, NZDUSD, XAUUSD, BTCUSD*",
        f"*Optimization Grid: ATR_BE (0.5 to 2.0) × ATR_TRAIL (1.0 to 3.0) × RR (1.5 to 3.0)*",
        "",
        "## 🏦 Overall Portfolio Performance: Baseline vs Optimized",
        "",
        "| Metric | Baseline (Fixed BE=1.2 / TRAIL=2.0 / RR=2.0) | Optimized (Best ATR Params per Pair) |",
        "|--------|----------------------------------------------|--------------------------------------|",
        f"| **Initial Capital** | ${INITIAL_BAL:,.2f} | ${INITIAL_BAL:,.2f} |",
        f"| **Final Capital** | ${b_port.get('equity', 0):,.2f} | **${o_port.get('equity', 0):,.2f}** |",
        f"| **Total Net Profit** | ${b_port.get('pnl', 0):+,.2f} ({b_port.get('ret', 0):+.2f}%) | **${o_port.get('pnl', 0):+,.2f} ({o_port.get('ret', 0):+.2f}%)** |",
        f"| **Total Trades** | {b_port.get('trades', 0)} | **{o_port.get('trades', 0)}** |",
        f"| **Win Rate** | {b_port.get('wr', 0):.1f}% ({b_port.get('wins', 0)}W / {b_port.get('losses', 0)}L) | **{o_port.get('wr', 0):.1f}% ({o_port.get('wins', 0)}W / {o_port.get('losses', 0)}L)** |",
        f"| **Max Drawdown** | ${b_port.get('max_dd_d', 0):,.2f} ({b_port.get('max_dd_p', 0):.2f}%) | **${o_port.get('max_dd_d', 0):,.2f} ({o_port.get('max_dd_p', 0):.2f}%)** |",
        "",
        "---",
        "",
        "## 📈 Performance Summary by Asset Pair (Optimized Results)",
        "",
        "| Symbol | Total Trades | Win Rate | Net PnL | Profit Factor | Best ATR_BE | Best ATR_TRAIL | Best RR | Status |",
        "|--------|--------------|----------|---------|---------------|-------------|----------------|---------|--------|",
    ]

    df_comp = pd.DataFrame(comparison_table)
    if not df_comp.empty:
        # Group by symbol
        for sym, group in df_comp.groupby("symbol"):
            tot_o_cnt = group["o_cnt"].sum()
            tot_o_pnl = group["o_pnl"].sum()
            avg_o_wr = group["o_wr"].mean()
            avg_o_pf = group["o_pf"].mean()
            
            # Select best row for symbol params
            top_row = group.sort_values("o_pnl", ascending=False).iloc[0]
            status = "🟢 Profitable" if tot_o_pnl > 100 else ("🟡 Neutral" if tot_o_pnl >= -100 else "🔴 Underperforming")
            
            report_lines.append(
                f"| **{sym}** | {tot_o_cnt} | {avg_o_wr:.1f}% | **${tot_o_pnl:+,.2f}** | {avg_o_pf:.2f} | `{top_row['opt_be']}` | `{top_row['opt_trail']}` | `{top_row['opt_rr']}` | {status} |"
            )

        report_lines.extend([
            "",
            "---",
            "",
            "## 🧩 Complete Strategy × Symbol Parameter Optimization Matrix",
            "",
            "| Strategy | Symbol | Raw Signals | Baseline PnL | Optimized PnL | Best ATR_BE | Best TRAIL | Best RR | Opt Win Rate | Opt Profit Factor |",
            "|----------|--------|-------------|--------------|---------------|-------------|------------|---------|--------------|-------------------|",
        ])

        sorted_table = df_comp.sort_values("o_pnl", ascending=False)
        for _, r in sorted_table.iterrows():
            status_icon = "🟢" if r["o_pnl"] > 100 else ("🟡" if r["o_pnl"] >= -100 else "🔴")
            report_lines.append(
                f"| {status_icon} {r['strategy']} | **{r['symbol']}** | {r['signals']} | ${r['b_pnl']:+,.2f} | **${r['o_pnl']:+,.2f}** | `{r['opt_be']}` | `{r['opt_trail']}` | `{r['opt_rr']}` | {r['o_wr']:.1f}% | {r['o_pf']:.2f} |"
            )

    report_lines.extend([
        "",
        "---",
        "*Report auto-generated by `scripts/backtest_1year_fast_opt.py`*",
    ])

    report_path = PROJECT_ROOT / "reports" / "backtest" / "1year_optimized_backtest_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    log(f"\n✅ 1-Year Optimization Completed Successfully!")
    log(f"📊 Optimized Portfolio PnL: ${o_port.get('pnl', 0):+,.2f} | Return: {o_port.get('ret', 0):+.2f}%")
    log(f"📄 Full report written to: {report_path}")
    print("\n" + "\n".join(report_lines))

if __name__ == "__main__":
    run_fast_optimization()
