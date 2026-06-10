"""
run_profitable_backtest.py — Profitable-Only Backtest & ATR Multiplier Comparison
================================================================================
Loads the 68 strategies, identifies the profitable ones (using corrected CSV trade logs),
runs the 2-year simulation (Aug 20, 2023 - Aug 20, 2025) both With ATR and Without ATR,
generates individual comparative equity curve PNG charts, portfolio comparisons,
and exports all results to a styled Excel sheet named "optimazation result.xlsx".
"""
import os
import sys
import glob
import json
import warnings
import traceback
import time
from datetime import datetime
from collections import defaultdict

import pandas as pd
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# Bootstrap paths
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

BACKTEST_RESULTS_DIR = os.path.join(project_root, "strategies", "backtest_results")
HIST_DATA_DIR = os.path.join(project_root, "data", "historical")
OUTPUT_XLSX = os.path.join(BACKTEST_RESULTS_DIR, "optimazation result.xlsx")
BRAIN_DIR = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672"
CHARTS_SUBDIR = os.path.join(BACKTEST_RESULTS_DIR, "profitable_charts")
os.makedirs(CHARTS_SUBDIR, exist_ok=True)

REGISTRY_PATH = os.path.join(BACKTEST_RESULTS_DIR, "Master_Backtest_Registry.xlsx")
if not os.path.exists(REGISTRY_PATH):
    REGISTRY_PATH = os.path.join(BRAIN_DIR, "Master_Backtest_Registry.xlsx")

SIM_START = pd.Timestamp("2023-08-20")
SIM_END = pd.Timestamp("2025-08-20")
SIM_DAYS = (SIM_END - SIM_START).days  # 730 days
SIM_MONTHS = SIM_DAYS / 30.44  # ~23.98 months
START_EQUITY = 1000.0

# Pre-loaded 1-minute historical data cache to optimize speed
M1_DATA_CACHE = {}

def log(msg):
    print(f"[PROFITABLE-BT] {msg}")

# ═══════════════════════════════════════════════════════════════
# CSV MAPPINGS & HOOKS (Corrected)
# ═══════════════════════════════════════════════════════════════
CSV_MAP = {
    "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1": "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_Trades.csv",
    "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1": "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_Trades.csv",
    "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1": "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_Trades.csv",
    "BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1": "BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1_Trades.csv",
    "BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2": "BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2_Trades.csv",
    "BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1": "BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1_Trades.csv",
    "BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2": "BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2_Trades.csv",
    "XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2": "XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2_Trades.csv",
    "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2": "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2_Trades.csv",
    "XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2": "XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2_Trades.csv",
    "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2": "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2_Trades.csv",
    
    "NYRange_XAUUSD_M5_LONG/SHORT": "XAUUSD_NY_Range_Backtest_Trades.csv",
    "NYRange_BTCUSD_M5_LONG/SHORT": "BTCUSD_NY_Range_Backtest_Trades.csv",
    "PPA_XAUUSD_H1_LONG/SHORT": "XAUUSD_PPA_Backtest_Trades.csv",
    "PPA_BTCUSD_H1_LONG/SHORT": "BTCUSD_PPA_Backtest_Trades.csv",
    "Gold3P_XAUUSD_H1_LONG": "XAUUSD_Gold_Strategy_H1_Trades.csv",
    "Gold3P_BTCUSD_H1_LONG": "BTCUSD_Gold_Strategy_H1_Trades.csv",
    "MTF_BTCUSD_M15_LONG/SHORT": "BTCUSD_MTF_Trend_Backtest_Trades.csv",
    "MTF_XAUUSD_M15_LONG/SHORT": "XAUUSD_MTF_Trend_Backtest_Trades.csv",
    "AMT2_BTCUSD_M1_LONG/SHORT": "BTCUSD_AMT_Model_2_Trades.csv",
    "AMT2_XAUUSD_M1_LONG/SHORT": "XAUUSD_AMT_Model_2_Trades.csv",
}

STRATEGY_NAME_CSV_MAP = {
    "M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter": None,
    "M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter": None,
    "M30 Range Low Vol Day Trading (VOLUxATRxMACD)": None,
    "M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter": None,
    "M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter": None,
    "M30 Range High Vol Swing (Mom) - RAW": None,
    "M30 Range High Vol Swing (Mom) - Standard Safeguards": None,
    "M30 Range High Vol Swing (Mom) - Hyper Safeguards": None,
    "M30 Range High Vol Day Trading (Mom) - RAW": None,
    "M30 Range High Vol Day Trading (Mom) - Standard Safeguards": None,
    "M30 Range High Vol Day Trading (Mom) - Hyper Safeguards": None,
    "M15 Range Low Vol Day Trading (ATRxSMA) - RAW": None,
    "M15 Range Low Vol Day Trading (ATRxSMA) + H1 Filter": None,
    "M15 Trend Low Vol Day Trading (ATRxSMAxMACD) - RAW": None,
    "M15 Trend Low Vol Day Trading (ATRxSMAxMACD) + H1 Filter": None,
    "M5 Range Low Vol Scalping (MeanRev) - RAW": None,
    "M5 Range Low Vol Scalping (MeanRev) + M30 Filter": None,
    "The Mechanical 4-Hour Range Framework": "BTCUSD_NY_Range_Backtest_Trades.csv",
    "The Order Flow & AMT Framework (Fabio Valentino)": "AMT_Order_Flow_Trades.csv",
    "Fibonacci and Pullback Trading": None,
    "Session-Based Strategy (London Continuation)": None,
    "Market Structure Scalping": "MSS_Backtest_Trades.csv",
    "Mastering Gold": "Gold_Strategy_H1_Trades.csv", # fallback
    "Smart Money Concepts (SMC)": None,
    "Breakout Trading": None,
    "MA / Mean Reversion": None,
    "Support & Resistance Bounces": None,
    "Indicator Overload (BB+RSI+MACD)": None,
    "9 and 15 EMA Scalping Strategy": "9_15_EMA_Scalping_Trades.csv",
    "AMT & Order Flow: Model 1 (Trend-Following)": "AMT_Model_1_Trades.csv",
    "AMT & Order Flow: Model 2 (Mean-Reverting) - M15": None,
    "H1 Range High Vol Day Trading (ATRxMACD) + H4 Filter": None,
}

def find_csv_for_strategy(strat_name, symbol, timeframe, bot_rule_name):
    rule_name = str(bot_rule_name).strip() if pd.notna(bot_rule_name) else ""
    strat_name = str(strat_name).strip()
    symbol = str(symbol).strip().upper()
    timeframe = str(timeframe).strip().upper()
    
    # 1. Check by rule name in CSV_MAP
    if rule_name and rule_name in CSV_MAP:
        csv_file = CSV_MAP[rule_name]
        if csv_file:
            path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
            if os.path.exists(path):
                return path
            
    # 2. Specific override for Mastering Gold H1 vs M5 (Fixes the duplicate return bug!)
    if "Mastering Gold" in strat_name:
        if timeframe == "M5":
            csv_file = f"{symbol}_Gold_Strategy_M5_Trades.csv"
        else:
            csv_file = f"{symbol}_Gold_Strategy_H1_Trades.csv"
        path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
        if os.path.exists(path):
            return path
        return None

    # 3. Check by strategy name mapping (sorted by length to avoid prefix collisions)
    sorted_keys = sorted(STRATEGY_NAME_CSV_MAP.keys(), key=lambda x: len(x), reverse=True)
    for k in sorted_keys:
        if k in strat_name:
            csv_file = STRATEGY_NAME_CSV_MAP[k]
            if csv_file:
                if not csv_file.startswith("BTCUSD") and not csv_file.startswith("XAUUSD"):
                    csv_file = f"{symbol}_{csv_file}"
                path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
                if os.path.exists(path):
                    return path
            return None
            
    return None

def load_trade_csv(csv_path, label):
    try:
        df = pd.read_csv(csv_path)
        if len(df) == 0:
            return None
        df.columns = [c.lower().strip() for c in df.columns]
        
        entry_col = None
        for c in ["entry_time", "time", "entry_date"]:
            if c in df.columns:
                entry_col = c
                break
        if entry_col is None:
            entry_col = df.columns[0]
            
        exit_col = None
        for c in ["exit_time", "exit_date", "close_time"]:
            if c in df.columns:
                exit_col = c
                break
        if exit_col is None:
            exit_col = df.columns[1]
            
        res = pd.DataFrame()
        res["entry_time"] = pd.to_datetime(df[entry_col], errors='coerce')
        res["exit_time"] = pd.to_datetime(df[exit_col], errors='coerce')
        res["pnl"] = df["pnl"].astype(float) if "pnl" in df.columns else 0.0
        res["strategy"] = label
        res["win"] = (res["pnl"] > 0).astype(int)
        
        # Sizing and direction if present in original CSV (to reconstruct original sizing curve)
        res["entry_price"] = df["entry_price"].astype(float) if "entry_price" in df.columns else 0.0
        res["exit_price"] = df["exit_price"].astype(float) if "exit_price" in df.columns else 0.0
        res["direction"] = df["direction"].astype(str) if "direction" in df.columns else "LONG"
        res["lot_size"] = df["lot_size"].astype(float) if "lot_size" in df.columns else 0.05
        
        res = res[(res["exit_time"] >= SIM_START) & (res["exit_time"] <= SIM_END)]
        res = res.dropna(subset=["entry_time", "exit_time"])
        return res
    except Exception as e:
        log(f"  Warning: Failed to load {csv_path}: {e}")
        return None

# ═══════════════════════════════════════════════════════════════
# 1-MINUTE CANDLE DATA LOADER & CACHING
# ═══════════════════════════════════════════════════════════════
def get_m1_data(symbol):
    symbol = symbol.upper()
    if symbol in M1_DATA_CACHE:
        return M1_DATA_CACHE[symbol]
    
    log(f"Loading 1-minute data for {symbol} to cache...")
    pattern = os.path.join(HIST_DATA_DIR, f"{symbol.lower()}-m1-*.csv")
    files = glob.glob(pattern)
    if not files:
        raise FileNotFoundError(f"Missing M1 CSV for {symbol} in {HIST_DATA_DIR}")
        
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df["timestamp_dt"] = pd.to_datetime(df["timestamp"], unit='ms')
    df = df.sort_values("timestamp_dt").reset_index(drop=True)
    
    m1_times = df["timestamp_dt"].values
    m1_highs = df["high"].values
    m1_lows = df["low"].values
    m1_closes = df["close"].values
    
    # Hash table lookup for O(1) timestamp index resolution
    time_to_idx = {pd.Timestamp(t): i for i, t in enumerate(m1_times)}
    
    M1_DATA_CACHE[symbol] = (m1_times, m1_highs, m1_lows, m1_closes, time_to_idx)
    log(f"  Cached {len(df):,} M1 candles for {symbol}")
    return M1_DATA_CACHE[symbol]

# ═══════════════════════════════════════════════════════════════
# HISTORICAL EXIT SIMULATION (No-ATR)
# ═══════════════════════════════════════════════════════════════
def simulate_no_atr_trades(trades_df, symbol):
    """Re-simulates trades without ATR:
       - Stop Loss: Fixed 0.5% (Gold) / 1.0% (BTC) of entry price
       - Take Profit: Fixed 1.0% (Gold) / 2.0% (BTC) of entry price
       - Position Sizing: Flat constant lot size of 0.05 lots
    """
    if trades_df is None or len(trades_df) == 0:
        return pd.DataFrame()
        
    symbol = symbol.upper()
    m1_times, m1_highs, m1_lows, m1_closes, time_to_idx = get_m1_data(symbol)
    
    sim_trades = []
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    # Exit configuration
    sl_pct = 0.005 if symbol == "XAUUSD" else 0.01
    tp_pct = 0.010 if symbol == "XAUUSD" else 0.02
    
    for _, row in trades_df.iterrows():
        entry_time = row["entry_time"]
        exit_time = row["exit_time"]
        entry_price = row["entry_price"]
        direction_str = str(row["direction"]).strip().upper()
        direction = 1 if "LONG" in direction_str or "BUY" in direction_str or direction_str == "1" else -1
        
        # Fallback entry price if missing
        if entry_price <= 0:
            entry_price = row["exit_price"]  # approximate
            if entry_price <= 0:
                continue
                
        # Resolve entry/exit indices in 1-minute data
        entry_idx = time_to_idx.get(entry_time)
        if entry_idx is None:
            entry_idx = np.searchsorted(m1_times, entry_time)
            if entry_idx >= len(m1_times):
                entry_idx = len(m1_times) - 1
                
        max_idx = time_to_idx.get(exit_time)
        if max_idx is None:
            max_idx = np.searchsorted(m1_times, exit_time)
            max_idx = min(max_idx, len(m1_times) - 1)
            
        sl_price = entry_price - direction * (entry_price * sl_pct)
        tp_price = entry_price + direction * (entry_price * tp_pct)
        
        exited = False
        exit_price = entry_price
        exit_time_sim = exit_time
        
        # Scan 1-minute bars chronologically
        for i in range(entry_idx, max_idx + 1):
            high_i = m1_highs[i]
            low_i = m1_lows[i]
            close_i = m1_closes[i]
            
            if direction == 1: # LONG
                if low_i <= sl_price:
                    exit_price = sl_price
                    exit_time_sim = m1_times[i]
                    exited = True
                    break
                elif high_i >= tp_price:
                    exit_price = tp_price
                    exit_time_sim = m1_times[i]
                    exited = True
                    break
            else: # SHORT
                if high_i >= sl_price:
                    exit_price = sl_price
                    exit_time_sim = m1_times[i]
                    exited = True
                    break
                elif low_i <= tp_price:
                    exit_price = tp_price
                    exit_time_sim = m1_times[i]
                    exited = True
                    break
                    
        if not exited:
            # Exited by original exit time limit (horizon/rules)
            exit_price = m1_closes[max_idx]
            exit_time_sim = m1_times[max_idx]
            
        # P&L with flat sizing: 0.05 lots
        pnl = direction * (exit_price - entry_price) * 0.05 * contract_scale
        
        sim_trades.append({
            "entry_time": entry_time,
            "exit_time": pd.Timestamp(exit_time_sim),
            "pnl": round(pnl, 2),
            "entry_price": round(entry_price, 4),
            "exit_price": round(exit_price, 4),
            "direction": direction_str,
            "strategy": row["strategy"],
            "win": 1 if pnl > 0 else 0
        })
        
    return pd.DataFrame(sim_trades)

# ═══════════════════════════════════════════════════════════════
# EXTRA STATS COMPUTATIONS (Sharpe, MaxDD, WinRate, Trade Freq)
# ═══════════════════════════════════════════════════════════════
def compute_trade_frequency(trades_df):
    if trades_df is None or len(trades_df) == 0:
        return 0.0, 0.0
    avg_per_day = len(trades_df) / SIM_DAYS
    avg_per_month = avg_per_day * 30.44
    return round(avg_per_day, 4), round(avg_per_month, 2)

def calculate_detailed_stats(trades_df, start_equity=1000.0):
    if trades_df is None or len(trades_df) == 0:
        return {
            "trades": 0, "win_rate": 0.0, "net_profit": 0.0, "return_pct": 0.0,
            "profit_factor": 0.0, "sharpe": 0.0, "max_dd": 0.0, "curve": [start_equity]
        }
    
    trades_df = trades_df.sort_values("exit_time").reset_index(drop=True)
    equity = start_equity
    equity_curve = [equity]
    peak = start_equity
    max_dd = 0.0
    
    wins = 0
    gross_profit = 0.0
    gross_loss = 0.0
    
    for pnl in trades_df["pnl"].values:
        equity += pnl
        equity_curve.append(equity)
        
        if pnl > 0:
            wins += 1
            gross_profit += pnl
        else:
            gross_loss += abs(pnl)
            
        peak = max(peak, equity)
        dd = (equity - peak) / peak * 100.0 if peak > 0 else 0.0
        max_dd = min(max_dd, dd)
        
    total = len(trades_df)
    win_rate = (wins / total * 100.0) if total > 0 else 0.0
    pf = gross_profit / (gross_loss + 1e-9)
    
    # Daily Sharpe
    trades_df["date"] = trades_df["exit_time"].dt.date
    daily_pnl = trades_df.groupby("date")["pnl"].sum()
    if len(daily_pnl) > 1:
        sharpe = (daily_pnl.mean() / (daily_pnl.std() + 1e-9)) * np.sqrt(252)
    else:
        sharpe = 0.0
        
    return {
        "trades": total,
        "win_rate": round(win_rate, 2),
        "net_profit": round(equity - start_equity, 2),
        "final_balance": round(equity, 2),
        "return_pct": round((equity - start_equity) / start_equity * 100.0, 2),
        "profit_factor": round(pf, 2),
        "sharpe": round(sharpe, 3),
        "max_dd": round(max_dd, 2),
        "curve": equity_curve
    }

# ═══════════════════════════════════════════════════════════════
# FACTOR ANALYSIS (Rankings)
# ═══════════════════════════════════════════════════════════════
def compute_factor_analysis(strategies):
    active = [s for s in strategies if s["trades"] > 0]
    if not active:
        return []
        
    # Reset ranks/scores
    for s in active:
        s["_np_score"] = 0; s["_wr_score"] = 0; s["_pf_score"] = 0; s["_sh_score"] = 0; s["_dd_score"] = 0
        
    # Net profit ranking
    np_sorted = sorted(active, key=lambda x: x["net_profit"], reverse=True)
    for rank, s in enumerate(np_sorted):
        s["_np_rank"] = rank + 1
        s["_np_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
        
    # Win rate ranking
    wr_sorted = sorted(active, key=lambda x: x["win_rate_pct"], reverse=True)
    for rank, s in enumerate(wr_sorted):
        s["_wr_rank"] = rank + 1
        s["_wr_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
        
    # Profit factor ranking
    pf_sorted = sorted(active, key=lambda x: x["profit_factor"], reverse=True)
    for rank, s in enumerate(pf_sorted):
        s["_pf_rank"] = rank + 1
        s["_pf_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
        
    # Sharpe ranking
    sh_sorted = sorted(active, key=lambda x: x["sharpe"], reverse=True)
    for rank, s in enumerate(sh_sorted):
        s["_sh_rank"] = rank + 1
        s["_sh_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
        
    # Drawdown ranking (less negative = better)
    dd_sorted = sorted(active, key=lambda x: x["max_dd_pct"], reverse=True)
    for rank, s in enumerate(dd_sorted):
        s["_dd_rank"] = rank + 1
        s["_dd_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
        
    # Composite score
    for s in active:
        s["composite_score"] = round(
            0.30 * s["_np_score"] +
            0.10 * s["_wr_score"] +
            0.20 * s["_pf_score"] +
            0.25 * s["_sh_score"] +
            0.15 * s["_dd_score"],
            2
        )
        
    active.sort(key=lambda x: x["composite_score"], reverse=True)
    for rank, s in enumerate(active):
        s["overall_rank"] = rank + 1
        
    return active

# ═══════════════════════════════════════════════════════════════
# DUPLICATE DETECTION (Same-Pair Only)
# ═══════════════════════════════════════════════════════════════
def find_duplicates(strategies):
    name_symbol_groups = defaultdict(list)
    for s in strategies:
        key = (s["strategy_name"].strip().lower(), s["symbol"].strip().upper())
        if key[0]:
            name_symbol_groups[key].append(s)
            
    same_pair_dups = {k: v for k, v in name_symbol_groups.items() if len(v) > 1}
    
    rule_groups = defaultdict(list)
    for s in strategies:
        key = s["bot_rule_name"].strip()
        if key:
            rule_groups[key].append(s)
    rule_dups = {k: v for k, v in rule_groups.items() if len(v) > 1}
    
    for s in strategies:
        flags = []
        ns_key = (s["strategy_name"].strip().lower(), s["symbol"].strip().upper())
        if ns_key in same_pair_dups:
            flags.append(f"SAME-PAIR DUP ({ns_key[1]}, {len(same_pair_dups[ns_key])} variants)")
        rule_key = s["bot_rule_name"].strip()
        if rule_key and rule_key in rule_dups:
            flags.append(f"Rule dup: {rule_key}")
        s["duplicate_flag"] = "; ".join(flags) if flags else ""
        
    clusters = []
    for (name_key, sym), group in same_pair_dups.items():
        clusters.append({
            "cluster_name": group[0]["strategy_name"],
            "duplicate_type": "Same Strategy + Same Pair",
            "count": len(group),
            "rows": [s["excel_row"] for s in group],
            "symbols": [sym],
            "timeframes": list(set(s["timeframe"] for s in group)),
            "reason": f"TRUE DUPLICATE: {len(group)} entries of the same strategy on the same pair ({sym}). Only one should be active.",
            "members": group,
        })
        
    seen_rules = set()
    for rule_key, group in rule_dups.items():
        if rule_key in seen_rules:
            continue
        seen_rules.add(rule_key)
        already_captured = False
        for cl in clusters:
            if rule_key in [m.get("bot_rule_name", "") for m in cl["members"]]:
                already_captured = True
                break
        if not already_captured:
            clusters.append({
                "cluster_name": f"Rule: {rule_key}",
                "duplicate_type": "Same Bot Rule Name",
                "count": len(group),
                "rows": [s["excel_row"] for s in group],
                "symbols": list(set(s["symbol"] for s in group)),
                "timeframes": list(set(s["timeframe"] for s in group)),
                "reason": f"Multiple registry entries share the exact same bot rule name: {rule_key}",
                "members": group,
            })
            
    return clusters

# ═══════════════════════════════════════════════════════════════
# PORTFOLIO SIMULATION
# ═══════════════════════════════════════════════════════════════
def run_portfolio_simulation(trade_dfs, start_equity=1000.0, label="Portfolio"):
    if not trade_dfs:
        return {
            "label": label, "trades": 0, "final_balance": start_equity, "net_profit": 0.0,
            "win_rate": 0.0, "profit_factor": 0.0, "sharpe": 0.0, "max_dd": 0.0,
            "avg_trades_day": 0.0, "avg_trades_month": 0.0, "curve": [start_equity]
        }
    all_trades = pd.concat(trade_dfs, ignore_index=True)
    return {**calculate_detailed_stats(all_trades, start_equity), "label": label, 
            "avg_trades_day": round(len(all_trades) / SIM_DAYS, 2), 
            "avg_trades_month": round((len(all_trades) / SIM_DAYS) * 30.44, 2)}

# ═══════════════════════════════════════════════════════════════
# MATPLOTLIB INDIVIDUAL & PORTFOLIO PLOTTING
# ═══════════════════════════════════════════════════════════════
def save_individual_chart(s_with, s_no_atr, strat_name, symbol, timeframe):
    """Saves a high-quality comparison PNG chart of With vs Without ATR for a strategy."""
    plt.style.use('dark_background')
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    fig.patch.set_facecolor('#0B0F19')
    ax.set_facecolor('#0F172A')
    
    y_with = np.array(s_with["curve"])
    y_no = np.array(s_no_atr["curve"])
    
    ax.plot(y_with, color='#10B981', linewidth=2.0, label='With ATR Multipliers (Dynamic)')
    ax.plot(y_no, color='#EF4444', linewidth=2.0, label='Without ATR (Fixed 0.5%/1.0% SL, 1.0%/2.0% TP, Flat 0.05 Lot)')
    
    ax.grid(True, color='#1E293B', linestyle='--', linewidth=0.5, alpha=0.5)
    ax.set_title(f"{strat_name} ({symbol} {timeframe})", fontsize=12, fontweight='bold', pad=15, color='#F8FAFC')
    ax.set_xlabel('Trades Sequence', fontsize=10, color='#94A3B8')
    ax.set_ylabel('Normalized Account Balance ($)', fontsize=10, color='#94A3B8')
    ax.tick_params(colors='#94A3B8', labelsize=9)
    
    # Info Textbox inside the chart
    info_text = (
        f"WITH ATR (DYNAMIC):\n"
        f"  Net Profit: ${s_with['net_profit']:.2f} ({s_with['return_pct']}%)\n"
        f"  Win Rate: {s_with['win_rate']}%\n"
        f"  Sharpe: {s_with['sharpe']:.3f}\n"
        f"  Max DD: {s_with['max_dd']}%\n\n"
        f"WITHOUT ATR (FIXED):\n"
        f"  Net Profit: ${s_no_atr['net_profit']:.2f} ({s_no_atr['return_pct']}%)\n"
        f"  Win Rate: {s_no_atr['win_rate']}%\n"
        f"  Sharpe: {s_no_atr['sharpe']:.3f}\n"
        f"  Max DD: {s_no_atr['max_dd']}%"
    )
    props = dict(boxstyle='round,pad=0.5', facecolor='#1E293B', alpha=0.8, edgecolor='#374151')
    ax.text(0.03, 0.95, info_text, transform=ax.transAxes, fontsize=8, verticalalignment='top', bbox=props, family='monospace')
    
    ax.legend(loc='upper right', frameon=True, facecolor='#1E293B', edgecolor='#374151')
    plt.tight_layout()
    
    clean_name = strat_name.replace(":", "").replace("/", "_").replace(" ", "_")[:50]
    filename = f"{symbol}_{clean_name}_{timeframe.replace('/', '_')}_curve.png"
    filepath = os.path.join(CHARTS_SUBDIR, filename)
    plt.savefig(filepath, facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
    plt.close()
    
    # Save a copy to the Brain folder
    brain_filepath = os.path.join(BRAIN_DIR, filename)
    try:
        fig.savefig(brain_filepath, facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
    except Exception:
        pass
        
    return filename

def save_portfolio_comparison_chart(p_a_with, p_a_no, p_b_with, p_b_no):
    plt.style.use('dark_background')
    fig, ax = plt.subplots(figsize=(12, 6), dpi=150)
    fig.patch.set_facecolor('#0B0F19')
    ax.set_facecolor('#0F172A')
    
    ax.plot(p_a_with["curve"], color='#10B981', linewidth=2.5, label='Portfolio A (All Profitable) - With ATR')
    ax.plot(p_a_no["curve"], color='#34D399', linestyle='--', linewidth=2.0, label='Portfolio A (All Profitable) - Without ATR')
    ax.plot(p_b_with["curve"], color='#3B82F6', linewidth=2.5, label='Portfolio B (JSON Profitable) - With ATR')
    ax.plot(p_b_no["curve"], color='#60A5FA', linestyle='--', linewidth=2.0, label='Portfolio B (JSON Profitable) - Without ATR')
    
    ax.grid(True, color='#1E293B', linestyle='--', linewidth=0.5, alpha=0.5)
    ax.set_title("Portfolio Equity Curves: With vs. Without ATR Multipliers ($1,000 Starting Balance)", fontsize=13, fontweight='bold', pad=15, color='#F8FAFC')
    ax.set_xlabel('Chronological Trades Sequence', fontsize=10, color='#94A3B8')
    ax.set_ylabel('Balance ($)', fontsize=10, color='#94A3B8')
    ax.tick_params(colors='#94A3B8', labelsize=9)
    
    # Info table inside chart
    info_text = (
        f"PORTFOLIO COMPARISON SUMMARY:\n"
        f"-----------------------------------------------------------------\n"
        f"A (All) With ATR:     Profit=${p_a_with['net_profit']:,.2f} | Sharpe={p_a_with['sharpe']} | MaxDD={p_a_with['max_dd']}%\n"
        f"A (All) No ATR:       Profit=${p_a_no['net_profit']:,.2f} | Sharpe={p_a_no['sharpe']} | MaxDD={p_a_no['max_dd']}%\n"
        f"B (JSON) With ATR:    Profit=${p_b_with['net_profit']:,.2f} | Sharpe={p_b_with['sharpe']} | MaxDD={p_b_with['max_dd']}%\n"
        f"B (JSON) No ATR:      Profit=${p_b_no['net_profit']:,.2f} | Sharpe={p_b_no['sharpe']} | MaxDD={p_b_no['max_dd']}%"
    )
    props = dict(boxstyle='round,pad=0.5', facecolor='#1E293B', alpha=0.8, edgecolor='#374151')
    ax.text(0.02, 0.05, info_text, transform=ax.transAxes, fontsize=8, verticalalignment='bottom', bbox=props, family='monospace')
    
    ax.legend(loc='upper left', frameon=True, facecolor='#1E293B', edgecolor='#374151')
    plt.tight_layout()
    
    filename = "combined_portfolio_equity_curve.png"
    filepath = os.path.join(BACKTEST_RESULTS_DIR, filename)
    plt.savefig(filepath, facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
    plt.close()
    
    # Copy to Brain
    try:
        plt.savefig(os.path.join(BRAIN_DIR, filename), facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
    except Exception:
        pass

# ═══════════════════════════════════════════════════════════════
# EXCEL SHEET BUILDER
# ═══════════════════════════════════════════════════════════════
def write_scorecard_sheet(ws, strategies, title, is_atr=True):
    ws.sheet_properties.tabColor = "10B981" if is_atr else "10B981"
    
    HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
    ACTIVE_FILL = PatternFill(start_color="064E3B", end_color="064E3B", fill_type="solid")
    NON_DEPLOYED_FILL = PatternFill(start_color="1C1917", end_color="1C1917", fill_type="solid")
    DUP_FILL = PatternFill(start_color="7C2D12", end_color="7C2D12", fill_type="solid")
    PROFIT_FONT = Font(name="Calibri", size=10, color="10B981")
    LOSS_FONT = Font(name="Calibri", size=10, color="EF4444")
    NORMAL_FONT = Font(name="Calibri", size=10, color="E2E8F0")
    THIN_BORDER = Border(
        left=Side(style='thin', color='374151'), right=Side(style='thin', color='374151'),
        top=Side(style='thin', color='374151'), bottom=Side(style='thin', color='374151'),
    )
    
    headers = [
        "#", "Strategy Name", "Symbol", "Timeframe", "Core Logic & Rules",
        "Backtest Period", "Trades", "Win Rate %", "Net Profit ($)",
        "Return %", "Profit Factor", "Sharpe Ratio", "Max Drawdown %",
        "Avg Trades/Day", "Avg Trades/Month",
        "Status", "Active in Bot", "Deployment Method",
        "Bot Rule Name / Class", "Duplicate Flag", "Composite Score", "PNG Chart"
    ]
    
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = THIN_BORDER
        
    ws.row_dimensions[1].height = 40
    
    for row_idx, s in enumerate(strategies, 2):
        net_prof = s["net_profit"] if is_atr else s.get("no_atr_net_profit", 0.0)
        trades = s["trades"] if is_atr else s.get("no_atr_trades", 0)
        win_r = s["win_rate_pct"] if is_atr else s.get("no_atr_win_rate_pct", 0.0)
        ret_pct = s["return_pct"] if is_atr else s.get("no_atr_return_pct", 0.0)
        pf = s["profit_factor"] if is_atr else s.get("no_atr_profit_factor", 0.0)
        sharpe = s["sharpe"] if is_atr else s.get("no_atr_sharpe", 0.0)
        max_dd = s["max_dd_pct"] if is_atr else s.get("no_atr_max_dd_pct", 0.0)
        avg_d = s.get("avg_trades_day", 0.0)
        avg_m = s.get("avg_trades_month", 0.0)
        
        vals = [
            row_idx - 1,
            s["strategy_name"],
            s["symbol"],
            s["timeframe"],
            s["core_logic"][:200] if s["core_logic"] else "",
            s["backtest_period"],
            int(trades),
            round(win_r, 2),
            round(net_prof, 2),
            round(ret_pct, 2),
            round(pf, 2),
            round(sharpe, 3),
            round(max_dd, 2),
            avg_d,
            avg_m,
            s["status"],
            s["active_in_bot"],
            s["deployment_method"],
            s["bot_rule_name"],
            s.get("duplicate_flag", ""),
            s.get("composite_score", "" if is_atr else s.get("no_atr_composite_score", "")),
            s.get("chart_link", "") if is_atr else s.get("no_atr_chart_link", "")
        ]
        
        for col_idx, val in enumerate(vals, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical='center', wrap_text=(col_idx in [2, 4, 5, 16, 19, 20]))
            
            # Status colors
            if "ACTIVE" in str(s["status"]):
                cell.fill = ACTIVE_FILL
            elif "NON-DEPLOYED" in str(s["status"]):
                cell.fill = NON_DEPLOYED_FILL
            
            if s.get("duplicate_flag") and col_idx == 20:
                cell.fill = DUP_FILL
                
            # Number formats
            if col_idx == 9: # Net Profit
                if isinstance(val, (int, float)):
                    cell.font = PROFIT_FONT if val > 0 else LOSS_FONT
                    cell.number_format = '"$"#,##0.00'
            elif col_idx in [8, 10]: # Win Rate & Return
                cell.number_format = '0.00"%"'
                cell.font = NORMAL_FONT
            elif col_idx == 13: # Max Drawdown
                cell.number_format = '0.00"%"'
                cell.font = LOSS_FONT if isinstance(val, (int, float)) and val < -20 else NORMAL_FONT
            elif col_idx == 11: # Profit Factor
                cell.number_format = '0.00'
                cell.font = NORMAL_FONT
            elif col_idx == 12: # Sharpe
                cell.number_format = '0.000'
                cell.font = NORMAL_FONT
            elif col_idx == 14: # Avg Trades/Day
                cell.number_format = '0.0000'
                cell.font = NORMAL_FONT
            elif col_idx == 15: # Avg Trades/Month
                cell.number_format = '0.00'
                cell.font = NORMAL_FONT
            elif col_idx == 22 and val: # Chart link
                cell.font = Font(name="Calibri", size=10, color="3B82F6", underline="single")
            else:
                cell.font = NORMAL_FONT
                
    col_widths = [4, 45, 8, 8, 50, 18, 8, 10, 14, 10, 10, 10, 12, 12, 14, 35, 10, 20, 45, 30, 12, 25]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

def main():
    log("=" * 70)
    log("PROFITABLE-ONLY 2-YEAR BACKTEST SIMULATION (Aug 20, 2023 - Aug 20, 2025)")
    log("=" * 70)
    
    # 1. Load Registry
    log("Loading master registry...")
    xl = pd.ExcelFile(REGISTRY_PATH)
    df = xl.parse('Master Strategy Registry')
    
    strategies = []
    for idx, row in df.iterrows():
        if not row.notna().any():
            continue
        s = {
            "excel_row": idx + 2,
            "strategy_name": str(row.iloc[0]) if pd.notna(row.iloc[0]) else "",
            "symbol": str(row.iloc[1]) if pd.notna(row.iloc[1]) else "",
            "timeframe": str(row.iloc[2]) if pd.notna(row.iloc[2]) else "",
            "core_logic": str(row.iloc[3]) if pd.notna(row.iloc[3]) else "",
            "backtest_period": str(row.iloc[4]) if pd.notna(row.iloc[4]) else "",
            "trades": float(row.iloc[5]) if pd.notna(row.iloc[5]) else 0,
            "win_rate_pct": float(row.iloc[6]) if pd.notna(row.iloc[6]) else 0.0,
            "net_profit": float(row.iloc[7]) if pd.notna(row.iloc[7]) else 0.0,
            "return_pct": float(row.iloc[8]) if pd.notna(row.iloc[8]) else 0.0,
            "profit_factor": float(row.iloc[9]) if pd.notna(row.iloc[9]) else 0.0,
            "sharpe": float(row.iloc[10]) if pd.notna(row.iloc[10]) else 0.0,
            "max_dd_pct": float(row.iloc[11]) if pd.notna(row.iloc[11]) else 0.0,
            "status": str(row.iloc[12]) if pd.notna(row.iloc[12]) else "",
            "active_in_bot": str(row.iloc[13]) if pd.notna(row.iloc[13]) else "No",
            "deployment_method": str(row.iloc[14]) if pd.notna(row.iloc[14]) else "",
            "bot_rule_name": str(row.iloc[15]) if len(row) > 15 and pd.notna(row.iloc[15]) else "",
            "deployment_notes": str(row.iloc[16]) if len(row) > 16 and pd.notna(row.iloc[16]) else "",
        }
        
        # Normalize percentages
        if 0 < s["win_rate_pct"] < 1.0:
            s["win_rate_pct"] *= 100.0
        if -1.0 < s["return_pct"] < 1.0 and s["return_pct"] != 0:
            s["return_pct"] *= 100.0
        if -1.0 < s["max_dd_pct"] < 0 and s["max_dd_pct"] != 0:
            s["max_dd_pct"] *= 100.0
            
        strategies.append(s)
        
    log(f"Parsed {len(strategies)} strategies from registry.")
    
    # 2. Correct with CSV & Filter Profitable
    log("Resolving CSV mappings, correcting metrics, and filtering profitable strategies...")
    all_profitable_with_atr_trades = []
    all_profitable_no_atr_trades = []
    json_profitable_with_atr_trades = []
    json_profitable_no_atr_trades = []
    
    profitable_strategies = []
    
    for s in strategies:
        csv_path = find_csv_for_strategy(s["strategy_name"], s["symbol"], s["timeframe"], s["bot_rule_name"])
        
        # If has CSV trade logs, override registry parameters with actual CSV data
        if csv_path:
            trades_df = load_trade_csv(csv_path, s["strategy_name"])
            if trades_df is not None and len(trades_df) > 0:
                # Standardize With ATR stats
                stats_with = calculate_detailed_stats(trades_df, START_EQUITY)
                avg_d, avg_m = compute_trade_frequency(trades_df)
                
                s["trades"] = stats_with["trades"]
                s["win_rate_pct"] = stats_with["win_rate"]
                s["net_profit"] = stats_with["net_profit"]
                s["return_pct"] = stats_with["return_pct"]
                s["profit_factor"] = stats_with["profit_factor"]
                s["sharpe"] = stats_with["sharpe"]
                s["max_dd_pct"] = stats_with["max_dd"]
                s["avg_trades_day"] = avg_d
                s["avg_trades_month"] = avg_m
                
                # Check if profitable
                if s["net_profit"] > 0:
                    log(f"  ✓ Profitable strategy found (CSV): {s['strategy_name'][:40]} ({s['symbol']}) | Profit: ${s['net_profit']:.2f}")
                    
                    # Run "Without ATR" Simulation
                    trades_no_atr = simulate_no_atr_trades(trades_df, s["symbol"])
                    stats_no_atr = calculate_detailed_stats(trades_no_atr, START_EQUITY)
                    
                    s["no_atr_trades"] = stats_no_atr["trades"]
                    s["no_atr_win_rate_pct"] = stats_no_atr["win_rate"]
                    s["no_atr_net_profit"] = stats_no_atr["net_profit"]
                    s["no_atr_return_pct"] = stats_no_atr["return_pct"]
                    s["no_atr_profit_factor"] = stats_no_atr["profit_factor"]
                    s["no_atr_sharpe"] = stats_no_atr["sharpe"]
                    s["no_atr_max_dd_pct"] = stats_no_atr["max_dd"]
                    
                    # Generate high-quality PNG chart
                    chart_filename = save_individual_chart(stats_with, stats_no_atr, s["strategy_name"], s["symbol"], s["timeframe"])
                    s["chart_link"] = f"./profitable_charts/{chart_filename}"
                    s["no_atr_chart_link"] = f"./profitable_charts/{chart_filename}"
                    
                    # Append trades to portfolio lists
                    all_profitable_with_atr_trades.append(trades_df)
                    all_profitable_no_atr_trades.append(trades_no_atr)
                    
                    if s["deployment_method"] == "JSON Config Rule":
                        json_profitable_with_atr_trades.append(trades_df)
                        json_profitable_no_atr_trades.append(trades_no_atr)
                        
                    profitable_strategies.append(s)
            else:
                s["avg_trades_day"] = 0
                s["avg_trades_month"] = 0
        else:
            # Strategies without CSV (use registry metrics if profitable)
            if s["net_profit"] > 0:
                log(f"  ✓ Profitable strategy found (No CSV): {s['strategy_name'][:40]} ({s['symbol']}) | Profit: ${s['net_profit']:.2f}")
                s["avg_trades_day"] = round(s["trades"] / SIM_DAYS, 4) if s["trades"] else 0.0
                s["avg_trades_month"] = round((s["trades"] / SIM_DAYS) * 30.44, 2) if s["trades"] else 0.0
                
                # Settle "No ATR" parameters to registry values and mark chart N/A
                s["no_atr_trades"] = s["trades"]
                s["no_atr_win_rate_pct"] = s["win_rate_pct"]
                s["no_atr_net_profit"] = s["net_profit"]
                s["no_atr_return_pct"] = s["return_pct"]
                s["no_atr_profit_factor"] = s["profit_factor"]
                s["no_atr_sharpe"] = s["sharpe"]
                s["no_atr_max_dd_pct"] = s["max_dd_pct"]
                s["chart_link"] = "No CSV Data Available"
                s["no_atr_chart_link"] = "No CSV Data Available"
                
                profitable_strategies.append(s)
                
    log(f"Total profitable strategies selected: {len(profitable_strategies)} (out of {len(strategies)} total)")
    
    # 3. Portfolio Simulations
    log("Running portfolio simulations...")
    portfolio_a_with = run_portfolio_simulation(all_profitable_with_atr_trades, start_equity=1000.0, label="Portfolio A (All Profitable) - With ATR")
    portfolio_a_no = run_portfolio_simulation(all_profitable_no_atr_trades, start_equity=1000.0, label="Portfolio A (All Profitable) - Without ATR")
    portfolio_b_with = run_portfolio_simulation(json_profitable_with_atr_trades, start_equity=1000.0, label="Portfolio B (JSON Profitable) - With ATR")
    portfolio_b_no = run_portfolio_simulation(json_profitable_no_atr_trades, start_equity=1000.0, label="Portfolio B (JSON Profitable) - Without ATR")
    
    log(f"Portfolio A With ATR: Profit=${portfolio_a_with['net_profit']:,.2f} | Sharpe={portfolio_a_with['sharpe']} | MaxDD={portfolio_a_with['max_dd']}%")
    log(f"Portfolio A No ATR:   Profit=${portfolio_a_no['net_profit']:,.2f} | Sharpe={portfolio_a_no['sharpe']} | MaxDD={portfolio_a_no['max_dd']}%")
    log(f"Portfolio B With ATR: Profit=${portfolio_b_with['net_profit']:,.2f} | Sharpe={portfolio_b_with['sharpe']} | MaxDD={portfolio_b_with['max_dd']}%")
    log(f"Portfolio B No ATR:   Profit=${portfolio_b_no['net_profit']:,.2f} | Sharpe={portfolio_b_no['sharpe']} | MaxDD={portfolio_b_no['max_dd']}%")
    
    # Save portfolio curves chart
    save_portfolio_comparison_chart(portfolio_a_with, portfolio_a_no, portfolio_b_with, portfolio_b_no)
    
    # 4. Factor Analysis & Ranks
    log("Computing factor analysis and rankings...")
    # With ATR
    fa_with = compute_factor_analysis(profitable_strategies)
    # Without ATR (temporary copy for sorting)
    strat_no_atr_copy = []
    for s in profitable_strategies:
        c = s.copy()
        # map no-atr values to primary variables for ranking calculation
        c["net_profit"] = c["no_atr_net_profit"]
        c["trades"] = c["no_atr_trades"]
        c["win_rate_pct"] = c["no_atr_win_rate_pct"]
        c["return_pct"] = c["no_atr_return_pct"]
        c["profit_factor"] = c["no_atr_profit_factor"]
        c["sharpe"] = c["no_atr_sharpe"]
        c["max_dd_pct"] = c["no_atr_max_dd_pct"]
        strat_no_atr_copy.append(c)
        
    fa_no_atr = compute_factor_analysis(strat_no_atr_copy)
    # Write back no-atr ranks/scores into profitable_strategies
    no_atr_lookup = {s["strategy_name"]+s["symbol"]+s["timeframe"]: s for s in fa_no_atr}
    for s in profitable_strategies:
        key = s["strategy_name"]+s["symbol"]+s["timeframe"]
        if key in no_atr_lookup:
            match = no_atr_lookup[key]
            s["no_atr_composite_score"] = match["composite_score"]
            s["no_atr_overall_rank"] = match["overall_rank"]
            s["no_atr_np_rank"] = match["_np_rank"]
            s["no_atr_wr_rank"] = match["_wr_rank"]
            s["no_atr_pf_rank"] = match["_pf_rank"]
            s["no_atr_sh_rank"] = match["_sh_rank"]
            s["no_atr_dd_rank"] = match["_dd_rank"]
            
    # 5. Duplicate Analysis
    log("Analyzing duplicates...")
    duplicate_clusters = find_duplicates(profitable_strategies)
    
    # 6. Export to styled Excel
    log(f"Exporting results to styled Excel: {OUTPUT_XLSX}")
    wb = openpyxl.Workbook()
    
    # Setup fonts & colors
    HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
    DUP_FILL = PatternFill(start_color="7C2D12", end_color="7C2D12", fill_type="solid")
    NORMAL_FONT = Font(name="Calibri", size=10, color="E2E8F0")
    PROFIT_FONT = Font(name="Calibri", size=10, color="10B981")
    LOSS_FONT = Font(name="Calibri", size=10, color="EF4444")
    THIN_BORDER = Border(
        left=Side(style='thin', color='374151'), right=Side(style='thin', color='374151'),
        top=Side(style='thin', color='374151'), bottom=Side(style='thin', color='374151'),
    )
    
    # Sheet 1: Scorecard (With ATR)
    ws1 = wb.active
    ws1.title = "Scorecard (With ATR)"
    write_scorecard_sheet(ws1, profitable_strategies, "Scorecard (With ATR)", is_atr=True)
    
    # Sheet 2: Scorecard (Without ATR)
    ws2 = wb.create_sheet("Scorecard (Without ATR)")
    write_scorecard_sheet(ws2, profitable_strategies, "Scorecard (Without ATR)", is_atr=False)
    
    # Sheet 3: Duplicate Analysis
    ws3 = wb.create_sheet("Duplicate Analysis")
    ws3.sheet_properties.tabColor = "F59E0B"
    dup_headers = ["Cluster #", "Strategy Name", "Duplicate Type", "Count", "Symbols", "Timeframes", "Excel Rows", "Reason"]
    for col_idx, h in enumerate(dup_headers, 1):
        cell = ws3.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = Alignment(horizontal='center', vertical='center'); cell.border = THIN_BORDER
        
    dup_row = 2
    for cl_idx, cluster in enumerate(duplicate_clusters, 1):
        vals = [
            cl_idx, cluster["cluster_name"], cluster["duplicate_type"], cluster["count"],
            ", ".join(cluster["symbols"]), ", ".join(cluster["timeframes"]),
            ", ".join(str(r) for r in cluster["rows"]), cluster["reason"]
        ]
        for col_idx, val in enumerate(vals, 1):
            cell = ws3.cell(row=dup_row, column=col_idx, value=val)
            cell.fill = DUP_FILL; cell.font = NORMAL_FONT; cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical='center', wrap_text=(col_idx in [2, 5, 6, 7, 8]))
        dup_row += 1
        for member in cluster.get("members", []):
            member_vals = [
                "", f"  └─ Row {member['excel_row']}: {member['strategy_name'][:40]}", member["symbol"],
                int(member["trades"]), f"NP: ${member['net_profit']:.2f}", f"WR: {member['win_rate_pct']:.1f}%",
                f"Status: {member['status'][:30]}", member["bot_rule_name"] if member["bot_rule_name"] else "—"
            ]
            for col_idx, val in enumerate(member_vals, 1):
                cell = ws3.cell(row=dup_row, column=col_idx, value=val)
                cell.font = Font(name="Calibri", size=9, color="94A3B8"); cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            dup_row += 1
    if not duplicate_clusters:
        ws3.cell(row=2, column=1, value="No duplicates found").font = NORMAL_FONT
        
    for i, w in enumerate([10, 50, 20, 8, 15, 15, 25, 60], 1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    ws3.freeze_panes = "A2"
    
    # Sheet 4: Portfolio Comparison
    ws4 = wb.create_sheet("Portfolio Comparison")
    ws4.sheet_properties.tabColor = "3B82F6"
    pc_headers = ["Metric", "A (All Profitable) - With ATR", "A (All Profitable) - Without ATR", "B (JSON Only) - With ATR", "B (JSON Only) - Without ATR"]
    for col_idx, h in enumerate(pc_headers, 1):
        cell = ws4.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = Alignment(horizontal='center', vertical='center'); cell.border = THIN_BORDER
        
    metrics = [
        ("Starting Balance", f"${START_EQUITY:,.2f}", f"${START_EQUITY:,.2f}", f"${START_EQUITY:,.2f}", f"${START_EQUITY:,.2f}"),
        ("Total Trades", portfolio_a_with["trades"], portfolio_a_no["trades"], portfolio_b_with["trades"], portfolio_b_no["trades"]),
        ("Win Rate %", f"{portfolio_a_with['win_rate']}%", f"{portfolio_a_no['win_rate']}%", f"{portfolio_b_with['win_rate']}%", f"{portfolio_b_no['win_rate']}%"),
        ("Net Profit ($)", f"${portfolio_a_with['net_profit']:,.2f}", f"${portfolio_a_no['net_profit']:,.2f}", f"${portfolio_b_with['net_profit']:,.2f}", f"${portfolio_b_no['net_profit']:,.2f}"),
        ("Final Balance ($)", f"${portfolio_a_with['final_balance']:,.2f}", f"${portfolio_a_no['final_balance']:,.2f}", f"${portfolio_b_with['final_balance']:,.2f}", f"${portfolio_b_no['final_balance']:,.2f}"),
        ("Return %", f"{portfolio_a_with['return_pct']}%", f"{portfolio_a_no['return_pct']}%", f"{portfolio_b_with['return_pct']}%", f"{portfolio_b_no['return_pct']}%"),
        ("Profit Factor", portfolio_a_with["profit_factor"], portfolio_a_no["profit_factor"], portfolio_b_with["profit_factor"], portfolio_b_no["profit_factor"]),
        ("Sharpe Ratio", portfolio_a_with["sharpe"], portfolio_a_no["sharpe"], portfolio_b_with["sharpe"], portfolio_b_no["sharpe"]),
        ("Max Drawdown %", f"{portfolio_a_with['max_dd']}%", f"{portfolio_a_no['max_dd']}%", f"{portfolio_b_with['max_dd']}%", f"{portfolio_b_no['max_dd']}%"),
        ("Avg Trades/Day", portfolio_a_with["avg_trades_day"], portfolio_a_no["avg_trades_day"], portfolio_b_with["avg_trades_day"], portfolio_b_no["avg_trades_day"]),
        ("Avg Trades/Month", portfolio_a_with["avg_trades_month"], portfolio_a_no["avg_trades_month"], portfolio_b_with["avg_trades_month"], portfolio_b_no["avg_trades_month"]),
    ]
    
    for row_idx, vals in enumerate(metrics, 2):
        ws4.cell(row=row_idx, column=1, value=vals[0]).font = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
        for c in range(2, 6):
            cell = ws4.cell(row=row_idx, column=c, value=vals[c-1])
            cell.border = THIN_BORDER; cell.alignment = Alignment(horizontal='center', vertical='center')
            if c in [2, 4]:
                cell.font = PROFIT_FONT
            else:
                cell.font = Font(name="Calibri", size=10, color="60A5FA")
                
    for i, w in enumerate([25, 30, 30, 30, 30], 1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    ws4.freeze_panes = "A2"
    
    # Sheet 5: Factor Analysis (With ATR)
    ws5 = wb.create_sheet("Factor Analysis (With ATR)")
    ws5.sheet_properties.tabColor = "8B5CF6"
    fa_headers = ["Overall Rank", "Strategy Name", "Symbol", "Timeframe", "Net Profit ($)", "Profit Rank", "Win Rate %", "WR Rank", "Profit Factor", "PF Rank", "Sharpe", "Sharpe Rank", "Max DD %", "DD Rank", "Composite Score", "Status"]
    for col_idx, h in enumerate(fa_headers, 1):
        cell = ws5.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = Alignment(horizontal='center', vertical='center'); cell.border = THIN_BORDER
        
    for row_idx, s in enumerate(fa_with, 2):
        vals = [
            s.get("overall_rank", ""), s["strategy_name"][:50], s["symbol"], s["timeframe"],
            round(s["net_profit"], 2), s.get("_np_rank", ""), round(s["win_rate_pct"], 2), s.get("_wr_rank", ""),
            round(s["profit_factor"], 2), s.get("_pf_rank", ""), round(s["sharpe"], 3), s.get("_sh_rank", ""),
            round(s["max_dd_pct"], 2), s.get("_dd_rank", ""), s.get("composite_score", 0), s["status"][:35]
        ]
        for col_idx, val in enumerate(vals, 1):
            cell = ws5.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER; cell.alignment = Alignment(horizontal='center', vertical='center')
            if col_idx == 5:
                cell.font = PROFIT_FONT if val > 0 else LOSS_FONT
                cell.number_format = '"$"#,##0.00'
            elif col_idx == 15:
                cell.font = Font(name="Calibri", size=11, bold=True, color="F59E0B")
                cell.number_format = '0.00'
            elif col_idx in [6, 8, 10, 12, 14]:
                cell.font = Font(name="Calibri", size=9, color="94A3B8")
            else:
                cell.font = NORMAL_FONT
                
    for i, w in enumerate([10, 45, 8, 8, 14, 10, 10, 10, 10, 10, 10, 10, 10, 10, 14, 35], 1):
        ws5.column_dimensions[get_column_letter(i)].width = w
    ws5.freeze_panes = "A2"
    
    # Sheet 6: Factor Analysis (Without ATR)
    ws6 = wb.create_sheet("Factor Analysis (Without ATR)")
    ws6.sheet_properties.tabColor = "F59E0B"
    for col_idx, h in enumerate(fa_headers, 1):
        cell = ws6.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = Alignment(horizontal='center', vertical='center'); cell.border = THIN_BORDER
        
    # Sort by no-atr composite score
    fa_no_atr_sorted = sorted(profitable_strategies, key=lambda x: x.get("no_atr_composite_score", 0.0), reverse=True)
    for rank, s in enumerate(fa_no_atr_sorted, 1):
        s["no_atr_overall_rank"] = rank
        
    for row_idx, s in enumerate(fa_no_atr_sorted, 2):
        vals = [
            s.get("no_atr_overall_rank", ""), s["strategy_name"][:50], s["symbol"], s["timeframe"],
            round(s["no_atr_net_profit"], 2), s.get("no_atr_np_rank", ""), round(s["no_atr_win_rate_pct"], 2), s.get("no_atr_wr_rank", ""),
            round(s["no_atr_profit_factor"], 2), s.get("no_atr_pf_rank", ""), round(s["no_atr_sharpe"], 3), s.get("no_atr_sh_rank", ""),
            round(s["no_atr_max_dd_pct"], 2), s.get("no_atr_dd_rank", ""), s.get("no_atr_composite_score", 0), s["status"][:35]
        ]
        for col_idx, val in enumerate(vals, 1):
            cell = ws6.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER; cell.alignment = Alignment(horizontal='center', vertical='center')
            if col_idx == 5:
                cell.font = PROFIT_FONT if val > 0 else LOSS_FONT
                cell.number_format = '"$"#,##0.00'
            elif col_idx == 15:
                cell.font = Font(name="Calibri", size=11, bold=True, color="F59E0B")
                cell.number_format = '0.00'
            elif col_idx in [6, 8, 10, 12, 14]:
                cell.font = Font(name="Calibri", size=9, color="94A3B8")
            else:
                cell.font = NORMAL_FONT
                
    for i, w in enumerate([10, 45, 8, 8, 14, 10, 10, 10, 10, 10, 10, 10, 10, 10, 14, 35], 1):
        ws6.column_dimensions[get_column_letter(i)].width = w
    ws6.freeze_panes = "A2"
    
    # Save Excel
    wb.save(OUTPUT_XLSX)
    log(f"Successfully saved to: {OUTPUT_XLSX}")
    
    # Save backup to Brain
    brain_excel_path = os.path.join(BRAIN_DIR, "optimazation_result.xlsx")
    wb.save(brain_excel_path)
    log(f"Successfully saved backup copy to: {brain_excel_path}")
    log("✓ COMPLETE!")

if __name__ == "__main__":
    main()
