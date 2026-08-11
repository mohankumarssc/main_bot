"""
backtest_all_majors_4months.py
==============================
Performs a 4-month backtest (last 120 days of live MT5 data) across ALL 7 Major Forex Pairs
plus XAUUSD (Gold) and BTCUSD (Bitcoin):
  1. EUR/USD (Euro / US Dollar)
  2. USD/JPY (US Dollar / Japanese Yen)
  3. GBP/USD (British Pound / US Dollar)
  4. USD/CHF (US Dollar / Swiss Franc)
  5. AUD/USD (Australian Dollar / US Dollar)
  6. USD/CAD (US Dollar / Canadian Dollar)
  7. NZD/USD (New Zealand Dollar / US Dollar)
  8. XAU/USD (Gold / US Dollar)
  9. BTC/USD (Bitcoin / US Dollar)

Evaluates all 6 deployed production strategies using optimized SL/TP parameters:
  - Breakeven trigger: 1.2x ATR
  - Breakeven SL buffer: entry price + max(1.5x spread, 0.1x ATR)
  - Trailing stop: 2.0x ATR (clamped to never drop below breakeven)

Saves summary report to reports/backtest/all_majors_4months_backtest_report.md.
"""

import os
import sys
import json
import sqlite3
import pandas as pd
import numpy as np
import datetime
from pathlib import Path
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

# Fix Windows console encoding for UTF-8
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Target Symbols
SYMBOLS = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "XAUUSD", "BTCUSD"]
INITIAL_BALANCE = 10000.0
DAYS_LOOKBACK = 120  # 4 Months

# Optimized SL Parameters
ATR_MULT_BREAK_EVEN   = 1.2
ATR_MULT_TRAIL        = 2.0
BREAKEVEN_BUFFER_MULT = 0.1

TF_MAP = {
    "M5":  mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1":  mt5.TIMEFRAME_H1,
    "H4":  mt5.TIMEFRAME_H4,
}

def log(msg):
    print(f"[MAJORS-4M] {msg}")

def fetch_mt5_history(symbol, timeframe, days=DAYS_LOOKBACK):
    """Fetch MT5 history for the last 120 days."""
    mt5_tf = TF_MAP.get(timeframe, mt5.TIMEFRAME_M15)
    mt5.symbol_select(symbol, True)
    
    bars_per_day = {"M5": 288, "M15": 96, "M30": 48, "H1": 24, "H4": 6}.get(timeframe, 96)
    count = bars_per_day * (days + 20)
    
    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
    if rates is None or len(rates) == 0:
        log(f"⚠️ Failed to fetch {symbol} {timeframe} from MT5")
        return None
        
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = df.rename(columns={'tick_volume': 'volume'})
    df = df[['time', 'open', 'high', 'low', 'close', 'volume']].sort_values('time').reset_index(drop=True)
    return df

def get_contract_scale_and_spread(symbol):
    """Returns contract size and average spread in price units for the symbol."""
    info = mt5.symbol_info(symbol)
    if info is not None:
        point = info.point
        spread_pt = info.spread if info.spread > 0 else 15
        spread_val = spread_pt * point
        contract_size = info.trade_contract_size if info.trade_contract_size > 0 else (100.0 if "XAU" in symbol else 100000.0)
        return contract_size, spread_val
    if "BTC" in symbol:
        return 1.0, 20.0
    elif "XAU" in symbol:
        return 100.0, 0.35
    elif "JPY" in symbol:
        return 100000.0, 0.02
    else:
        return 100000.0, 0.00015

def simulate_strategy_on_symbol(strategy, symbol, data_cache):
    """Evaluates a strategy on a specific symbol using bar-by-bar walk."""
    df_exec = data_cache.get(symbol, {}).get("M15")
    if df_exec is None or len(df_exec) < 50:
        return []
        
    contract_scale, spread = get_contract_scale_and_spread(symbol)
    
    cutoff_date = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=DAYS_LOOKBACK)
    cutoff_date = cutoff_date.replace(tzinfo=None)
    
    start_indices = df_exec[df_exec['time'] >= cutoff_date].index
    start_idx = max(50, start_indices[0]) if len(start_indices) > 0 else 50
    
    trades = []
    in_position = False
    pos_type = None
    pos_entry = 0.0
    pos_sl = 0.0
    pos_tp = 0.0
    pos_lot = 0.01
    pos_entry_time = None
    pos_be_triggered = False
    
    risk_dollars = INITIAL_BALANCE * 0.01
    
    for i in range(start_idx, len(df_exec)):
        current_bar = df_exec.iloc[i]
        curr_time  = current_bar['time']
        curr_close = current_bar['close']
        curr_high  = current_bar['high']
        curr_low   = current_bar['low']
        
        # 1. Manage active trade
        if in_position:
            exited = False
            exit_price = 0.0
            exit_reason = ""
            
            if pos_type == 'BUY':
                unrealized_peak = curr_high - pos_entry
                
                if curr_high >= pos_tp:
                    exited = True
                    exit_price = pos_tp
                    exit_reason = "TP"
                elif curr_low <= pos_sl:
                    exited = True
                    exit_price = pos_sl
                    exit_reason = "SL"
                else:
                    atr_est = abs(pos_tp - pos_entry) / 1.5 if pos_tp != pos_entry else (pos_entry * 0.005)
                    be_dist = ATR_MULT_BREAK_EVEN * atr_est
                    trail_dist = ATR_MULT_TRAIL * atr_est
                    spread_buf = max(spread * 1.5, atr_est * BREAKEVEN_BUFFER_MULT)
                    
                    if unrealized_peak >= be_dist:
                        new_be = pos_entry + spread_buf
                        if new_be > pos_sl:
                            pos_sl = new_be
                            pos_be_triggered = True
                            
                    if unrealized_peak >= trail_dist:
                        raw_trail = curr_close - trail_dist
                        new_trail = max(raw_trail, pos_entry + spread_buf)
                        if new_trail > pos_sl:
                            pos_sl = new_trail
                            
            elif pos_type == 'SELL':
                unrealized_peak = pos_entry - curr_low
                
                if curr_low <= pos_tp:
                    exited = True
                    exit_price = pos_tp
                    exit_reason = "TP"
                elif curr_high >= pos_sl:
                    exited = True
                    exit_price = pos_sl
                    exit_reason = "SL"
                else:
                    atr_est = abs(pos_entry - pos_tp) / 1.5 if pos_tp != pos_entry else (pos_entry * 0.005)
                    be_dist = ATR_MULT_BREAK_EVEN * atr_est
                    trail_dist = ATR_MULT_TRAIL * atr_est
                    spread_buf = max(spread * 1.5, atr_est * BREAKEVEN_BUFFER_MULT)
                    
                    if unrealized_peak >= be_dist:
                        new_be = pos_entry - spread_buf
                        if new_be < pos_sl or pos_sl == 0:
                            pos_sl = new_be
                            pos_be_triggered = True
                            
                    if unrealized_peak >= trail_dist:
                        raw_trail = curr_close + trail_dist
                        new_trail = min(raw_trail, pos_entry - spread_buf)
                        if new_trail < pos_sl or pos_sl == 0:
                            pos_sl = new_trail

            if exited:
                pnl = (exit_price - pos_entry) * pos_lot * contract_scale if pos_type == 'BUY' else (pos_entry - exit_price) * pos_lot * contract_scale
                trades.append({
                    "strategy": strategy.name,
                    "symbol": symbol,
                    "direction": pos_type,
                    "entry_time": pos_entry_time,
                    "exit_time": curr_time,
                    "entry_price": pos_entry,
                    "exit_price": exit_price,
                    "sl": pos_sl,
                    "tp": pos_tp,
                    "lot": pos_lot,
                    "pnl": round(pnl, 2),
                    "exit_reason": exit_reason,
                    "be_triggered": pos_be_triggered
                })
                in_position = False
                continue

        # 2. Check signal if flat
        if not in_position:
            def get_data_cb(tf):
                df_tf = data_cache.get(symbol, {}).get(tf)
                if df_tf is None:
                    return None
                return df_tf[df_tf['time'] <= curr_time].copy()
                
            try:
                signal_obj = strategy.check_signal(symbol, get_data_cb, INITIAL_BALANCE, contract_scale)
                if signal_obj is not None:
                    in_position = True
                    pos_type = signal_obj.signal
                    pos_entry = signal_obj.entry_price
                    pos_sl = signal_obj.stop_loss
                    pos_tp = signal_obj.take_profit
                    
                    risk_dist = abs(pos_entry - pos_sl)
                    if risk_dist > 0:
                        calculated_lot = round(risk_dollars / (risk_dist * contract_scale), 2)
                        pos_lot = max(0.01, min(calculated_lot, 1.0 if "USD" in symbol and "BTC" not in symbol else 0.1))
                    else:
                        pos_lot = 0.01
                        
                    pos_entry_time = curr_time
                    pos_be_triggered = False
            except Exception:
                pass
                
    return trades

def run_all_majors_backtest():
    log("=" * 70)
    log("🚀 STARTING 4-MONTH BACKTEST FOR ALL 7 MAJOR FOREX PAIRS + XAUUSD + BTCUSD")
    log("=" * 70)
    
    if not mt5.initialize():
        log("❌ MetaTrader 5 initialization failed!")
        return

    strategies = get_all_strategies()
    log(f"Loaded {len(strategies)} deployed strategy plugins.")
    log(f"Target Symbols ({len(SYMBOLS)}): {', '.join(SYMBOLS)}")

    data_cache = {}
    for sym in SYMBOLS:
        data_cache[sym] = {}
        log(f"Fetching MT5 120-day historical bars for {sym}...")
        for tf in ["M5", "M15", "M30", "H1", "H4"]:
            df = fetch_mt5_history(sym, tf, days=DAYS_LOOKBACK)
            if df is not None:
                data_cache[sym][tf] = df
                
    all_trades = []
    
    for strategy in strategies:
        log(f"Evaluating strategy: '{strategy.name}' across all pairs...")
        for sym in SYMBOLS:
            strat_trades = simulate_strategy_on_symbol(strategy, sym, data_cache)
            if strat_trades:
                all_trades.extend(strat_trades)
                
    mt5.shutdown()
    
    df_trades = pd.DataFrame(all_trades)
    if len(df_trades) == 0:
        log("⚠️ No trades were executed across the evaluation period.")
        return
        
    report_lines = [
        "# 📊 Comprehensive 4-Month Backtest Performance Report",
        f"*Evaluation Window: Last 120 Days (April 2025 – August 2025 / Live MT5 Data)*",
        f"*Target Assets: All 7 Forex Majors (EURUSD, USDJPY, GBPUSD, USDCHF, AUDUSD, USDCAD, NZDUSD) + XAUUSD + BTCUSD*",
        f"*Parameters: Breakeven 1.2x ATR | Trailing Stop 2.0x ATR | Spread Buffer Active*",
        "",
        "## 📈 Performance Summary by Currency Pair & Asset Class",
        "",
        "| Symbol | Asset Class | Total Trades | Wins | Losses | Win Rate | Net PnL | Profit Factor | Avg Trade PnL |",
        "|--------|-------------|--------------|------|--------|----------|---------|---------------|---------------|",
    ]

    def asset_class(s):
        if s == "BTCUSD": return "Crypto"
        if s == "XAUUSD": return "Commodity"
        return "Forex Major"

    symbol_stats = []
    for sym, group in df_trades.groupby("symbol"):
        cnt = len(group)
        wins = len(group[group["pnl"] > 0])
        losses = len(group[group["pnl"] <= 0])
        wr = (wins / cnt * 100) if cnt > 0 else 0
        pnl = group["pnl"].sum()
        
        gross_profit = group[group["pnl"] > 0]["pnl"].sum()
        gross_loss = abs(group[group["pnl"] < 0]["pnl"].sum())
        pf = (gross_profit / gross_loss) if gross_loss > 0 else (gross_profit if gross_profit > 0 else 1.0)
        avg_trade = pnl / cnt if cnt > 0 else 0
        
        symbol_stats.append({
            "symbol": sym, "class": asset_class(sym), "cnt": cnt,
            "wins": wins, "losses": losses, "wr": wr, "pnl": pnl,
            "pf": pf, "avg": avg_trade
        })

    symbol_stats.sort(key=lambda x: x["pnl"], reverse=True)

    for s in symbol_stats:
        pnl_str = f"${s['pnl']:+,.2f}"
        report_lines.append(
            f"| **{s['symbol']}** | {s['class']} | {s['cnt']} | {s['wins']} | {s['losses']} | {s['wr']:.1f}% | **{pnl_str}** | {s['pf']:.2f} | ${s['avg']:+.2f} |"
        )

    report_lines.extend([
        "",
        "## 🧩 Complete Strategy Breakdown Matrix",
        "",
        "| Strategy | Symbol | Trades | Win Rate | Net PnL | Profit Factor | Status |",
        "|----------|--------|--------|----------|---------|---------------|--------|",
    ])

    strategy_stats = []
    for (strat_name, sym), group in df_trades.groupby(["strategy", "symbol"]):
        cnt = len(group)
        wins = len(group[group["pnl"] > 0])
        wr = (wins / cnt * 100) if cnt > 0 else 0
        pnl = group["pnl"].sum()
        gross_profit = group[group["pnl"] > 0]["pnl"].sum()
        gross_loss = abs(group[group["pnl"] < 0]["pnl"].sum())
        pf = (gross_profit / gross_loss) if gross_loss > 0 else (gross_profit if gross_profit > 0 else 1.0)
        
        status = "🟢 Profitable" if pnl > 50 else ("🟡 Neutral" if pnl >= -50 else "🔴 Underperforming")
        strategy_stats.append({
            "strategy": strat_name, "symbol": sym, "cnt": cnt,
            "wr": wr, "pnl": pnl, "pf": pf, "status": status
        })

    strategy_stats.sort(key=lambda x: x["pnl"], reverse=True)

    for st in strategy_stats:
        pnl_str = f"${st['pnl']:+,.2f}"
        report_lines.append(
            f"| {st['strategy']} | **{st['symbol']}** | {st['cnt']} | {st['wr']:.1f}% | **{pnl_str}** | {st['pf']:.2f} | {st['status']} |"
        )

    df_trades = df_trades.sort_values("exit_time").reset_index(drop=True)
    equity = INITIAL_BALANCE
    peak = INITIAL_BALANCE
    max_dd_dollars = 0.0
    max_dd_pct = 0.0
    
    for _, row in df_trades.iterrows():
        equity += row["pnl"]
        if equity > peak:
            peak = equity
        dd_d = peak - equity
        dd_p = (dd_d / peak) * 100.0 if peak > 0 else 0
        if dd_d > max_dd_dollars:
            max_dd_dollars = dd_d
        if dd_p > max_dd_pct:
            max_dd_pct = dd_p

    tot_wins = len(df_trades[df_trades["pnl"] > 0])
    tot_losses = len(df_trades[df_trades["pnl"] <= 0])
    tot_trades = len(df_trades)
    tot_pnl = df_trades["pnl"].sum()
    tot_wr = (tot_wins / tot_trades * 100) if tot_trades > 0 else 0
    ret_pct = ((equity - INITIAL_BALANCE) / INITIAL_BALANCE) * 100

    report_lines.extend([
        "",
        "## 🏦 Combined Multi-Asset Portfolio Summary",
        "",
        f"- **Initial Balance:** ${INITIAL_BALANCE:,.2f}",
        f"- **Final Balance:** ${equity:,.2f}",
        f"- **Total Portfolio Profit:** **${tot_pnl:+,.2f}** ({ret_pct:+.2f}% Return)",
        f"- **Total Executed Trades:** {tot_trades}",
        f"- **Overall Win Rate:** **{tot_wr:.1f}%** ({tot_wins} Wins / {tot_losses} Losses)",
        f"- **Max Portfolio Drawdown:** **${max_dd_dollars:,.2f}** ({max_dd_pct:.2f}%)",
        "",
        "---",
        "*Report auto-generated by `scripts/backtest_all_majors_4months.py`*",
    ])

    report_path = PROJECT_ROOT / "reports" / "backtest" / "all_majors_4months_backtest_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    log(f"✅ Multi-Asset Backtest completed successfully!")
    log(f"📊 Portfolio PnL: ${tot_pnl:+,.2f} | Win Rate: {tot_wr:.1f}% | Trades: {tot_trades}")
    log(f"📄 Report written to: {report_path}")
    print("\n" + "\n".join(report_lines))

if __name__ == "__main__":
    run_all_majors_backtest()
