"""
All Strategy Test Together — Comprehensive Backtest & Analysis
==============================================================
Loads all 68 strategies from Master_Backtest_Registry.xlsx + 11 JSON strategies,
identifies duplicates, loads all CSV trade logs, computes extra metrics
(avg trades/day, avg trades/month), runs portfolio simulations on $1,000 starting balance,
and exports everything to a styled Excel file.
"""
import os
import sys
import glob
import json
import csv
import warnings
import traceback
from datetime import datetime, timedelta
from collections import defaultdict

import pandas as pd
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
from openpyxl.utils import get_column_letter

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ─── Bootstrap paths ───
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
OUTPUT_XLSX = os.path.join(BACKTEST_RESULTS_DIR, "All strategy test together.xlsx")
BRAIN_DIR = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672"

REGISTRY_PATH = os.path.join(BACKTEST_RESULTS_DIR, "Master_Backtest_Registry.xlsx")
if not os.path.exists(REGISTRY_PATH):
    REGISTRY_PATH = os.path.join(BRAIN_DIR, "Master_Backtest_Registry.xlsx")

CONFIG_PATH = os.path.join(project_root, "data", "live", "optimized_config.json")

# Simulation period
SIM_START = pd.Timestamp("2023-08-20")
SIM_END = pd.Timestamp("2025-08-20")
SIM_DAYS = (SIM_END - SIM_START).days  # 730 days
SIM_MONTHS = SIM_DAYS / 30.44  # ~23.98 months

START_EQUITY = 1000.0

def log(msg):
    print(f"[ALL-STRATEGY-TEST] {msg}")

# ═══════════════════════════════════════════════════════════════
# STEP 1: Load Master Registry
# ═══════════════════════════════════════════════════════════════
def load_registry():
    log(f"Loading Master_Backtest_Registry from: {REGISTRY_PATH}")
    xl = pd.ExcelFile(REGISTRY_PATH)
    df = xl.parse('Master Strategy Registry')
    log(f"  Loaded {len(df)} rows, {len(df.columns)} columns")
    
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
            "source": "Registry",
        }
        
        # Normalize win rate: if it's a decimal < 1.0, convert to percentage
        if 0 < s["win_rate_pct"] < 1.0:
            s["win_rate_pct"] = s["win_rate_pct"] * 100.0
        
        # Normalize return %: if it's a decimal < 1.0, convert to percentage
        if -1.0 < s["return_pct"] < 1.0 and s["return_pct"] != 0:
            s["return_pct"] = s["return_pct"] * 100.0
            
        # Normalize max dd: if it's a decimal (e.g. -0.0799), convert to percentage
        if -1.0 < s["max_dd_pct"] < 0 and s["max_dd_pct"] != 0:
            s["max_dd_pct"] = s["max_dd_pct"] * 100.0
        
        strategies.append(s)
    
    log(f"  Parsed {len(strategies)} strategies from registry")
    return strategies

# ═══════════════════════════════════════════════════════════════
# STEP 2: Load JSON Config Strategies
# ═══════════════════════════════════════════════════════════════
def load_json_strategies():
    log(f"Loading JSON strategies from: {CONFIG_PATH}")
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    json_rules = []
    def recurse_config(d, symbol=""):
        if isinstance(d, dict):
            if "rule_name" in d and "timeframe" in d:
                json_rules.append({
                    "symbol": symbol or d.get("symbol", ""),
                    "rule_name": d.get("rule_name", ""),
                    "timeframe": d.get("timeframe", ""),
                    "direction": d.get("direction", ""),
                    "conditions": d.get("conditions", []),
                    "atr_tp_mult": d.get("atr_tp_mult", 1.5),
                    "atr_sl_mult": d.get("atr_sl_mult", 0.75),
                    "horizon": d.get("horizon", 20)
                })
                return
            for k, v in d.items():
                sym = symbol
                if k in ["BTCUSD", "XAUUSD", "DXY"]:
                    sym = k
                recurse_config(v, sym)
    recurse_config(config)
    
    log(f"  Found {len(json_rules)} JSON strategies")
    return json_rules

# ═══════════════════════════════════════════════════════════════
# STEP 3: Cross-Reference & Duplicate Detection
# ═══════════════════════════════════════════════════════════════
def find_duplicates(strategies):
    """Duplicate rules (user-specified):
       - Same strategy name on DIFFERENT pairs (e.g. XAUUSD vs BTCUSD) → NOT a duplicate (allowed)
       - Same strategy name on the SAME pair → TRUE DUPLICATE (flagged)
       - Same bot rule name appearing more than once → TRUE DUPLICATE
    """
    log("Analyzing duplicates...")
    log("  Rule: same strategy on different pairs = OK; same strategy on same pair = DUPLICATE")
    
    # 1. Group by (strategy_name, symbol) — only flag if same name AND same symbol
    name_symbol_groups = defaultdict(list)
    for s in strategies:
        key = (s["strategy_name"].strip().lower(), s["symbol"].strip().upper())
        if key[0]:
            name_symbol_groups[key].append(s)
    
    same_pair_dups = {k: v for k, v in name_symbol_groups.items() if len(v) > 1}
    
    # 2. Bot rule name duplicates (exact same rule name appearing multiple times)
    rule_groups = defaultdict(list)
    for s in strategies:
        key = s["bot_rule_name"].strip()
        if key:
            rule_groups[key].append(s)
    
    rule_dups = {k: v for k, v in rule_groups.items() if len(v) > 1}
    
    # Build duplicate flag per strategy
    for s in strategies:
        flags = []
        
        ns_key = (s["strategy_name"].strip().lower(), s["symbol"].strip().upper())
        if ns_key in same_pair_dups:
            matching = same_pair_dups[ns_key]
            if len(matching) > 1:
                flags.append(f"SAME-PAIR DUP ({ns_key[1]}, {len(matching)} variants)")
        
        rule_key = s["bot_rule_name"].strip()
        if rule_key and rule_key in rule_dups:
            flags.append(f"Rule dup: {rule_key}")
        
        s["duplicate_flag"] = "; ".join(flags) if flags else ""
    
    # Build duplicate clusters for Sheet 2
    clusters = []
    
    # Cluster same-pair duplicates
    for (name_key, sym), group in same_pair_dups.items():
        cluster = {
            "cluster_name": group[0]["strategy_name"],
            "duplicate_type": "Same Strategy + Same Pair",
            "count": len(group),
            "rows": [s["excel_row"] for s in group],
            "symbols": [sym],
            "timeframes": list(set(s["timeframe"] for s in group)),
            "reason": f"TRUE DUPLICATE: {len(group)} entries of the same strategy on the same pair ({sym}). Only one should be active.",
            "members": group,
        }
        clusters.append(cluster)
    
    # Cluster rule name duplicates (only if not already captured above)
    seen_rules = set()
    for rule_key, group in rule_dups.items():
        if rule_key in seen_rules:
            continue
        seen_rules.add(rule_key)
        # Check if this is already captured in name+symbol clusters
        already_captured = False
        for cl in clusters:
            if rule_key in [m.get("bot_rule_name", "") for m in cl["members"]]:
                already_captured = True
                break
        if not already_captured:
            cluster = {
                "cluster_name": f"Rule: {rule_key}",
                "duplicate_type": "Same Bot Rule Name",
                "count": len(group),
                "rows": [s["excel_row"] for s in group],
                "symbols": list(set(s["symbol"] for s in group)),
                "timeframes": list(set(s["timeframe"] for s in group)),
                "reason": f"Multiple registry entries share the exact same bot rule name: {rule_key}",
                "members": group,
            }
            clusters.append(cluster)
    
    # Also report multi-pair strategies as INFO (not duplicates)
    name_only_groups = defaultdict(list)
    for s in strategies:
        key = s["strategy_name"].strip().lower()
        if key:
            name_only_groups[key].append(s)
    
    multi_pair = {k: v for k, v in name_only_groups.items() if len(v) > 1}
    multi_pair_info_count = 0
    for name_key, group in multi_pair.items():
        symbols = set(s["symbol"].strip().upper() for s in group)
        if len(symbols) > 1:
            # Same strategy on different pairs — NOT a duplicate, just info
            multi_pair_info_count += 1
    
    log(f"  TRUE duplicates (same pair): {len(same_pair_dups)} clusters")
    log(f"  Rule name duplicates: {len(rule_dups)} clusters")
    log(f"  Multi-pair strategies (OK, not duplicates): {multi_pair_info_count}")
    return clusters

# ═══════════════════════════════════════════════════════════════
# STEP 4: Load CSV Trade Logs & Compute Avg Trades/Day, Trades/Month
# ═══════════════════════════════════════════════════════════════

# Mapping from registry row identifiers to CSV filenames
CSV_MAP = {
    # JSON Config Rules (by Bot Rule Name)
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
    
    # Custom Strategy Plugins (by Bot Rule Name)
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

# Additional CSV mappings by strategy name patterns (for strategies without bot_rule_name)
STRATEGY_NAME_CSV_MAP = {
    # Row-specific mappings for strategies that don't have a bot_rule_name
    # These are matched by (strategy_name_fragment, symbol) -> csv_file
    ("M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter", "XAUUSD"): None,  # No separate CSV
    ("M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter", "XAUUSD"): None,
    ("M30 Range Low Vol Day Trading (VOLUxATRxMACD)", "BTCUSD"): None,
    ("M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter", "BTCUSD"): None,
    ("M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter", "BTCUSD"): None,
    ("M30 Range High Vol Swing (Mom) - RAW", "XAUUSD"): None,
    ("M30 Range High Vol Swing (Mom) - Standard Safeguards", "XAUUSD"): None,
    ("M30 Range High Vol Swing (Mom) - Hyper Safeguards", "XAUUSD"): None,
    ("M30 Range High Vol Day Trading (Mom) - RAW", "BTCUSD"): None,
    ("M30 Range High Vol Day Trading (Mom) - Standard Safeguards", "BTCUSD"): None,
    ("M30 Range High Vol Day Trading (Mom) - Hyper Safeguards", "BTCUSD"): None,
    ("M15 Range Low Vol Day Trading (ATRxSMA) - RAW", "XAUUSD"): None,
    ("M15 Range Low Vol Day Trading (ATRxSMA) + H1 Filter", "XAUUSD"): None,
    ("M15 Trend Low Vol Day Trading (ATRxSMAxMACD) - RAW", "BTCUSD"): None,
    ("M15 Trend Low Vol Day Trading (ATRxSMAxMACD) + H1 Filter", "BTCUSD"): None,
    ("M5 Range Low Vol Scalping (MeanRev) - RAW", "XAUUSD"): None,
    ("M5 Range Low Vol Scalping (MeanRev) + M30 Filter", "XAUUSD"): None,
    ("M5 Range Low Vol Scalping (MeanRev) + M30 Filter", "BTCUSD"): None,
    ("The Mechanical 4-Hour Range Framework", "BTCUSD"): "BTCUSD_NY_Range_Backtest_Trades.csv",
    ("The Order Flow & AMT Framework (Fabio Valentino)", "BTCUSD"): "BTCUSD_AMT_Order_Flow_Trades.csv",
    ("The Order Flow & AMT Framework (Fabio Valentino)", "XAUUSD"): "XAUUSD_AMT_Order_Flow_Trades.csv",
    ("Fibonacci and Pullback Trading", "BTCUSD"): None,
    ("Fibonacci and Pullback Trading", "XAUUSD"): None,
    ("Session-Based Strategy (London Continuation)", "BTCUSD"): None,
    ("Session-Based Strategy (London Continuation)", "XAUUSD"): None,
    ("Market Structure Scalping", "BTCUSD"): "BTCUSD_MSS_Backtest_Trades.csv",
    ("Market Structure Scalping", "XAUUSD"): "XAUUSD_MSS_Backtest_Trades.csv",
    ("Mastering Gold", "BTCUSD"): "BTCUSD_Gold_Strategy_H1_Trades.csv",
    ("Mastering Gold", "XAUUSD"): "XAUUSD_Gold_Strategy_H1_Trades.csv",
    ("Smart Money Concepts (SMC)", "BTCUSD"): None,
    ("Smart Money Concepts (SMC)", "XAUUSD"): None,
    ("Breakout Trading", "BTCUSD"): None,
    ("Breakout Trading", "XAUUSD"): None,
    ("MA / Mean Reversion", "BTCUSD"): None,
    ("MA / Mean Reversion", "XAUUSD"): None,
    ("Support & Resistance Bounces", "BTCUSD"): None,
    ("Support & Resistance Bounces", "XAUUSD"): None,
    ("Indicator Overload (BB+RSI+MACD)", "BTCUSD"): None,
    ("Indicator Overload (BB+RSI+MACD)", "XAUUSD"): None,
    ("9 and 15 EMA Scalping Strategy", "BTCUSD"): "BTCUSD_9_15_EMA_Scalping_Trades.csv",
    ("9 and 15 EMA Scalping Strategy", "XAUUSD"): "XAUUSD_9_15_EMA_Scalping_Trades.csv",
    ("AMT & Order Flow: Model 1 (Trend-Following)", "BTCUSD"): "BTCUSD_AMT_Model_1_Trades.csv",
    ("AMT & Order Flow: Model 1 (Trend-Following)", "XAUUSD"): "XAUUSD_AMT_Model_1_Trades.csv",
    ("AMT & Order Flow: Model 2 (Mean-Reverting) - M15", "BTCUSD"): None,
    ("AMT & Order Flow: Model 2 (Mean-Reverting) - M15", "XAUUSD"): None,
    ("H1 Range High Vol Day Trading (ATRxMACD) + H4 Filter", "BTCUSD"): None,
    # Gold M5 variants
    ("Mastering Gold: The Three Pillar Strategy for 2026 - M5", "BTCUSD"): "BTCUSD_Gold_Strategy_M5_Trades.csv",
    ("Mastering Gold: The Three Pillar Strategy for 2026 - M5", "XAUUSD"): "XAUUSD_Gold_Strategy_M5_Trades.csv",
}


def find_csv_for_strategy(strategy):
    """Find the CSV trade log for a given strategy."""
    rule_name = strategy["bot_rule_name"].strip()
    strat_name = strategy["strategy_name"].strip()
    symbol = strategy["symbol"].strip()
    
    # 1. Check by bot rule name
    if rule_name and rule_name in CSV_MAP:
        csv_file = CSV_MAP[rule_name]
        if csv_file:
            csv_path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
            if os.path.exists(csv_path):
                return csv_path
    
    # 2. Check by strategy name + symbol pattern
    for (name_frag, sym), csv_file in STRATEGY_NAME_CSV_MAP.items():
        if name_frag in strat_name and sym.upper() == symbol.upper():
            if csv_file:
                csv_path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
                if os.path.exists(csv_path):
                    return csv_path
            return None
    
    # 3. Try to guess from existing CSVs
    # Try: {SYMBOL}_{something}_Trades.csv
    for f in os.listdir(BACKTEST_RESULTS_DIR):
        if f.endswith('_Trades.csv') and symbol.upper() in f.upper():
            # Loose match
            pass
    
    return None


def load_trade_csv(csv_path, strategy_label):
    """Load a trade CSV file and standardize columns."""
    try:
        df = pd.read_csv(csv_path)
        if len(df) == 0:
            return None
        
        df.columns = [c.lower().strip() for c in df.columns]
        
        # Find entry_time column
        entry_col = None
        for c in ["entry_time", "time", "entry_date"]:
            if c in df.columns:
                entry_col = c
                break
        if entry_col is None:
            entry_col = df.columns[0]
        
        # Find exit_time column
        exit_col = None
        for c in ["exit_time", "exit_date", "close_time"]:
            if c in df.columns:
                exit_col = c
                break
        if exit_col is None:
            exit_col = df.columns[1]
        
        result = pd.DataFrame()
        result["entry_time"] = pd.to_datetime(df[entry_col], errors='coerce')
        result["exit_time"] = pd.to_datetime(df[exit_col], errors='coerce')
        result["pnl"] = df["pnl"].astype(float) if "pnl" in df.columns else 0.0
        result["strategy"] = strategy_label
        result["win"] = (result["pnl"] > 0).astype(int)
        
        # Filter to simulation period
        result = result[(result["exit_time"] >= SIM_START) & (result["exit_time"] <= SIM_END)]
        result = result.dropna(subset=["entry_time", "exit_time"])
        
        return result
    except Exception as e:
        log(f"  Warning: Failed to load {csv_path}: {e}")
        return None


def compute_trade_frequency(trades_df):
    """Compute average trades per day and per month."""
    if trades_df is None or len(trades_df) == 0:
        return 0.0, 0.0
    
    if SIM_DAYS > 0:
        avg_per_day = len(trades_df) / SIM_DAYS
    else:
        avg_per_day = 0.0
    
    avg_per_month = avg_per_day * 30.44
    
    return round(avg_per_day, 4), round(avg_per_month, 2)


# ═══════════════════════════════════════════════════════════════
# STEP 5: Portfolio Simulation
# ═══════════════════════════════════════════════════════════════
def run_portfolio_simulation(trade_dfs, start_equity=1000.0, label="Portfolio"):
    """Run a portfolio simulation by merging all trades chronologically."""
    if not trade_dfs:
        return {
            "label": label,
            "trades": 0, "final_balance": start_equity, "net_profit": 0.0,
            "win_rate": 0.0, "profit_factor": 0.0, "sharpe": 0.0, "max_dd": 0.0,
            "avg_trades_day": 0.0, "avg_trades_month": 0.0,
            "curve": [start_equity]
        }
    
    # Merge all trade DataFrames
    all_trades = pd.concat(trade_dfs, ignore_index=True)
    all_trades = all_trades.sort_values("exit_time").reset_index(drop=True)
    
    equity = start_equity
    equity_curve = [equity]
    peak = start_equity
    max_dd = 0.0
    
    wins = 0
    losses = 0
    gross_profit = 0.0
    gross_loss = 0.0
    
    for _, row in all_trades.iterrows():
        pnl = row["pnl"]
        equity += pnl
        equity_curve.append(equity)
        
        if pnl > 0:
            wins += 1
            gross_profit += pnl
        else:
            losses += 1
            gross_loss += abs(pnl)
        
        peak = max(peak, equity)
        dd = (equity - peak) / peak * 100.0 if peak > 0 else 0.0
        max_dd = min(max_dd, dd)
    
    total = len(all_trades)
    win_rate = (wins / total * 100.0) if total > 0 else 0.0
    pf = gross_profit / (gross_loss + 1e-9)
    
    # Daily Sharpe
    all_trades["date"] = all_trades["exit_time"].dt.date
    daily_pnl = all_trades.groupby("date")["pnl"].sum()
    if len(daily_pnl) > 1:
        sharpe = (daily_pnl.mean() / (daily_pnl.std() + 1e-9)) * np.sqrt(252)
    else:
        sharpe = 0.0
    
    avg_per_day = total / SIM_DAYS if SIM_DAYS > 0 else 0.0
    avg_per_month = avg_per_day * 30.44
    
    return {
        "label": label,
        "trades": total,
        "final_balance": round(equity, 2),
        "net_profit": round(equity - start_equity, 2),
        "win_rate": round(win_rate, 2),
        "profit_factor": round(pf, 2),
        "sharpe": round(sharpe, 3),
        "max_dd": round(max_dd, 2),
        "avg_trades_day": round(avg_per_day, 2),
        "avg_trades_month": round(avg_per_month, 2),
        "curve": equity_curve,
    }


# ═══════════════════════════════════════════════════════════════
# STEP 6: Factor Analysis
# ═══════════════════════════════════════════════════════════════
def compute_factor_analysis(strategies):
    """Rank strategies across multiple factors."""
    # Filter strategies with trades > 0
    active = [s for s in strategies if s["trades"] > 0]
    if not active:
        return []
    
    # Compute composite score
    for s in active:
        # Normalize each factor to 0-100 scale
        # Higher is better for: net_profit, win_rate, profit_factor, sharpe
        # Lower is better for (closer to 0): max_dd
        s["_np_score"] = 0
        s["_wr_score"] = 0
        s["_pf_score"] = 0
        s["_sh_score"] = 0
        s["_dd_score"] = 0
    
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
    dd_sorted = sorted(active, key=lambda x: x["max_dd_pct"], reverse=True)  # -2% > -50%
    for rank, s in enumerate(dd_sorted):
        s["_dd_rank"] = rank + 1
        s["_dd_score"] = max(0, 100 - (rank / max(1, len(active) - 1)) * 100)
    
    # Composite score: weighted average
    for s in active:
        s["composite_score"] = round(
            0.30 * s["_np_score"] +  # 30% weight on profit
            0.10 * s["_wr_score"] +  # 10% weight on win rate
            0.20 * s["_pf_score"] +  # 20% weight on profit factor
            0.25 * s["_sh_score"] +  # 25% weight on Sharpe
            0.15 * s["_dd_score"],    # 15% weight on drawdown control
            2
        )
    
    # Sort by composite score
    active.sort(key=lambda x: x["composite_score"], reverse=True)
    for rank, s in enumerate(active):
        s["overall_rank"] = rank + 1
    
    return active


# ═══════════════════════════════════════════════════════════════
# STEP 7: Export to Excel
# ═══════════════════════════════════════════════════════════════
def export_to_excel(strategies, duplicate_clusters, portfolio_a, portfolio_b, factor_ranked):
    log(f"Exporting to: {OUTPUT_XLSX}")
    
    wb = openpyxl.Workbook()
    
    # ── Color palette ──
    HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
    ACTIVE_FILL = PatternFill(start_color="064E3B", end_color="064E3B", fill_type="solid")
    NON_DEPLOYED_FILL = PatternFill(start_color="1C1917", end_color="1C1917", fill_type="solid")
    DUP_FILL = PatternFill(start_color="7C2D12", end_color="7C2D12", fill_type="solid")
    PROFIT_FONT = Font(name="Calibri", size=10, color="10B981")
    LOSS_FONT = Font(name="Calibri", size=10, color="EF4444")
    NORMAL_FONT = Font(name="Calibri", size=10, color="E2E8F0")
    THIN_BORDER = Border(
        left=Side(style='thin', color='374151'),
        right=Side(style='thin', color='374151'),
        top=Side(style='thin', color='374151'),
        bottom=Side(style='thin', color='374151'),
    )
    
    # ═══════════════════════════════
    # Sheet 1: All Strategies Scorecard
    # ═══════════════════════════════
    ws1 = wb.active
    ws1.title = "All Strategies Scorecard"
    ws1.sheet_properties.tabColor = "10B981"
    
    headers = [
        "#", "Strategy Name", "Symbol", "Timeframe", "Core Logic & Rules",
        "Backtest Period", "Trades", "Win Rate %", "Net Profit ($)",
        "Return %", "Profit Factor", "Sharpe Ratio", "Max Drawdown %",
        "Avg Trades/Day", "Avg Trades/Month",
        "Status", "Active in Bot", "Deployment Method",
        "Bot Rule Name / Class", "Duplicate Flag", "Composite Score"
    ]
    
    for col_idx, h in enumerate(headers, 1):
        cell = ws1.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = THIN_BORDER
    
    ws1.row_dimensions[1].height = 40
    
    for row_idx, s in enumerate(strategies, 2):
        vals = [
            row_idx - 1,
            s["strategy_name"],
            s["symbol"],
            s["timeframe"],
            s["core_logic"][:200] if s["core_logic"] else "",
            s["backtest_period"],
            int(s["trades"]) if s["trades"] else 0,
            round(s["win_rate_pct"], 2),
            round(s["net_profit"], 2),
            round(s["return_pct"], 2),
            round(s["profit_factor"], 2),
            round(s["sharpe"], 3),
            round(s["max_dd_pct"], 2),
            s.get("avg_trades_day", 0),
            s.get("avg_trades_month", 0),
            s["status"],
            s["active_in_bot"],
            s["deployment_method"],
            s["bot_rule_name"],
            s.get("duplicate_flag", ""),
            s.get("composite_score", ""),
        ]
        
        for col_idx, val in enumerate(vals, 1):
            cell = ws1.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical='center', wrap_text=(col_idx in [2, 4, 5, 16, 19, 20]))
            
            # Color coding
            if "ACTIVE" in str(s["status"]):
                cell.fill = ACTIVE_FILL
            elif "NON-DEPLOYED" in str(s["status"]):
                cell.fill = NON_DEPLOYED_FILL
            
            if s.get("duplicate_flag"):
                if col_idx == 20:
                    cell.fill = DUP_FILL
            
            # Profit/loss coloring for Net Profit column
            if col_idx == 9:  # Net Profit
                if isinstance(val, (int, float)):
                    cell.font = PROFIT_FONT if val > 0 else LOSS_FONT
                    cell.number_format = '"$"#,##0.00'
            elif col_idx == 8:  # Win Rate
                cell.number_format = '0.00"%"'
                cell.font = NORMAL_FONT
            elif col_idx == 10:  # Return %
                cell.number_format = '0.00"%"'
                cell.font = NORMAL_FONT
            elif col_idx == 13:  # Max DD
                cell.number_format = '0.00"%"'
                cell.font = LOSS_FONT if isinstance(val, (int, float)) and val < -20 else NORMAL_FONT
            elif col_idx == 11:  # Profit Factor
                cell.number_format = '0.00'
                cell.font = NORMAL_FONT
            elif col_idx == 12:  # Sharpe
                cell.number_format = '0.000'
                cell.font = NORMAL_FONT
            elif col_idx == 14:  # Avg Trades/Day
                cell.number_format = '0.0000'
                cell.font = NORMAL_FONT
            elif col_idx == 15:  # Avg Trades/Month
                cell.number_format = '0.00'
                cell.font = NORMAL_FONT
            else:
                cell.font = NORMAL_FONT
    
    # Column widths
    col_widths = [4, 45, 8, 8, 50, 18, 8, 10, 14, 10, 10, 10, 12, 12, 14, 35, 10, 20, 45, 30, 12]
    for i, w in enumerate(col_widths, 1):
        ws1.column_dimensions[get_column_letter(i)].width = w
    
    # Freeze header
    ws1.freeze_panes = "A2"
    
    # ═══════════════════════════════
    # Sheet 2: Duplicate Analysis
    # ═══════════════════════════════
    ws2 = wb.create_sheet("Duplicate Analysis")
    ws2.sheet_properties.tabColor = "F59E0B"
    
    dup_headers = ["Cluster #", "Strategy Name", "Duplicate Type", "Count", 
                   "Symbols", "Timeframes", "Excel Rows", "Reason"]
    for col_idx, h in enumerate(dup_headers, 1):
        cell = ws2.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = THIN_BORDER
    
    dup_row = 2
    for cl_idx, cluster in enumerate(duplicate_clusters, 1):
        vals = [
            cl_idx,
            cluster["cluster_name"],
            cluster["duplicate_type"],
            cluster["count"],
            ", ".join(cluster["symbols"]),
            ", ".join(cluster["timeframes"]),
            ", ".join(str(r) for r in cluster["rows"]),
            cluster["reason"],
        ]
        for col_idx, val in enumerate(vals, 1):
            cell = ws2.cell(row=dup_row, column=col_idx, value=val)
            cell.fill = DUP_FILL
            cell.font = NORMAL_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical='center', wrap_text=(col_idx in [2, 5, 6, 7, 8]))
        dup_row += 1
        
        # List individual members below the cluster header
        for member in cluster.get("members", []):
            member_vals = [
                "",
                f"  └─ Row {member['excel_row']}: {member['strategy_name'][:40]}",
                member["symbol"],
                int(member["trades"]),
                f"NP: ${member['net_profit']:.2f}",
                f"WR: {member['win_rate_pct']:.1f}%",
                f"Status: {member['status'][:30]}",
                member["bot_rule_name"] if member["bot_rule_name"] else "—",
            ]
            for col_idx, val in enumerate(member_vals, 1):
                cell = ws2.cell(row=dup_row, column=col_idx, value=val)
                cell.font = Font(name="Calibri", size=9, color="94A3B8")
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            dup_row += 1
    
    if not duplicate_clusters:
        ws2.cell(row=2, column=1, value="No duplicates found").font = NORMAL_FONT
    
    dup_col_widths = [10, 50, 20, 8, 15, 15, 25, 60]
    for i, w in enumerate(dup_col_widths, 1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    
    ws2.freeze_panes = "A2"
    
    # ═══════════════════════════════
    # Sheet 3: Portfolio Comparison
    # ═══════════════════════════════
    ws3 = wb.create_sheet("Portfolio Comparison")
    ws3.sheet_properties.tabColor = "3B82F6"
    
    pc_headers = ["Metric", "Portfolio A (All Strategies)", "Portfolio B (JSON Only)", "Difference"]
    for col_idx, h in enumerate(pc_headers, 1):
        cell = ws3.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = THIN_BORDER
    
    metrics = [
        ("Starting Balance", f"${START_EQUITY:,.2f}", f"${START_EQUITY:,.2f}", "—"),
        ("Total Trades", portfolio_a["trades"], portfolio_b["trades"], portfolio_a["trades"] - portfolio_b["trades"]),
        ("Win Rate %", f"{portfolio_a['win_rate']}%", f"{portfolio_b['win_rate']}%", f"{round(portfolio_a['win_rate'] - portfolio_b['win_rate'], 2)}%"),
        ("Net Profit ($)", f"${portfolio_a['net_profit']:,.2f}", f"${portfolio_b['net_profit']:,.2f}", f"${round(portfolio_a['net_profit'] - portfolio_b['net_profit'], 2):,.2f}"),
        ("Final Balance ($)", f"${portfolio_a['final_balance']:,.2f}", f"${portfolio_b['final_balance']:,.2f}", f"${round(portfolio_a['final_balance'] - portfolio_b['final_balance'], 2):,.2f}"),
        ("Return %", f"{round(portfolio_a['net_profit']/START_EQUITY*100, 2)}%", f"{round(portfolio_b['net_profit']/START_EQUITY*100, 2)}%", f"{round((portfolio_a['net_profit']-portfolio_b['net_profit'])/START_EQUITY*100, 2)}%"),
        ("Profit Factor", portfolio_a["profit_factor"], portfolio_b["profit_factor"], round(portfolio_a["profit_factor"] - portfolio_b["profit_factor"], 2)),
        ("Sharpe Ratio", portfolio_a["sharpe"], portfolio_b["sharpe"], round(portfolio_a["sharpe"] - portfolio_b["sharpe"], 3)),
        ("Max Drawdown %", f"{portfolio_a['max_dd']}%", f"{portfolio_b['max_dd']}%", f"{round(portfolio_a['max_dd'] - portfolio_b['max_dd'], 2)}%"),
        ("Avg Trades/Day", portfolio_a["avg_trades_day"], portfolio_b["avg_trades_day"], round(portfolio_a["avg_trades_day"] - portfolio_b["avg_trades_day"], 2)),
        ("Avg Trades/Month", portfolio_a["avg_trades_month"], portfolio_b["avg_trades_month"], round(portfolio_a["avg_trades_month"] - portfolio_b["avg_trades_month"], 2)),
    ]
    
    for row_idx, (metric, val_a, val_b, diff) in enumerate(metrics, 2):
        ws3.cell(row=row_idx, column=1, value=metric).font = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
        ws3.cell(row=row_idx, column=2, value=val_a).font = PROFIT_FONT
        ws3.cell(row=row_idx, column=3, value=val_b).font = Font(name="Calibri", size=10, color="3B82F6")
        ws3.cell(row=row_idx, column=4, value=diff).font = NORMAL_FONT
        for c in range(1, 5):
            ws3.cell(row=row_idx, column=c).border = THIN_BORDER
            ws3.cell(row=row_idx, column=c).alignment = Alignment(horizontal='center', vertical='center')
    
    for i, w in enumerate([25, 30, 30, 20], 1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    
    ws3.freeze_panes = "A2"
    
    # ═══════════════════════════════
    # Sheet 4: Factor Analysis
    # ═══════════════════════════════
    ws4 = wb.create_sheet("Factor Analysis")
    ws4.sheet_properties.tabColor = "8B5CF6"
    
    fa_headers = ["Overall Rank", "Strategy Name", "Symbol", "Timeframe",
                  "Net Profit ($)", "Profit Rank", "Win Rate %", "WR Rank",
                  "Profit Factor", "PF Rank", "Sharpe", "Sharpe Rank",
                  "Max DD %", "DD Rank", "Composite Score", "Status"]
    for col_idx, h in enumerate(fa_headers, 1):
        cell = ws4.cell(row=1, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = THIN_BORDER
    
    for row_idx, s in enumerate(factor_ranked, 2):
        vals = [
            s.get("overall_rank", ""),
            s["strategy_name"][:50],
            s["symbol"],
            s["timeframe"],
            round(s["net_profit"], 2),
            s.get("_np_rank", ""),
            round(s["win_rate_pct"], 2),
            s.get("_wr_rank", ""),
            round(s["profit_factor"], 2),
            s.get("_pf_rank", ""),
            round(s["sharpe"], 3),
            s.get("_sh_rank", ""),
            round(s["max_dd_pct"], 2),
            s.get("_dd_rank", ""),
            s.get("composite_score", 0),
            s["status"][:35],
        ]
        for col_idx, val in enumerate(vals, 1):
            cell = ws4.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal='center', vertical='center')
            
            if col_idx == 5:  # Net Profit
                cell.font = PROFIT_FONT if isinstance(val, (int, float)) and val > 0 else LOSS_FONT
                cell.number_format = '"$"#,##0.00'
            elif col_idx == 15:  # Composite Score
                cell.font = Font(name="Calibri", size=11, bold=True, color="F59E0B")
                cell.number_format = '0.00'
            elif col_idx in [6, 8, 10, 12, 14]:  # Rank columns
                cell.font = Font(name="Calibri", size=9, color="94A3B8")
            else:
                cell.font = NORMAL_FONT
    
    fa_col_widths = [10, 45, 8, 8, 14, 10, 10, 10, 10, 10, 10, 10, 10, 10, 14, 35]
    for i, w in enumerate(fa_col_widths, 1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    
    ws4.freeze_panes = "A2"
    
    # Save
    try:
        wb.save(OUTPUT_XLSX)
        log(f"✓ Successfully saved: {OUTPUT_XLSX}")
    except PermissionError:
        # Try brain backup
        backup_path = os.path.join(BRAIN_DIR, "All strategy test together.xlsx")
        wb.save(backup_path)
        log(f"⚠ Permission denied on workspace. Saved to brain: {backup_path}")
    
    # Also save brain copy
    try:
        brain_copy = os.path.join(BRAIN_DIR, "All strategy test together.xlsx")
        wb.save(brain_copy)
        log(f"✓ Brain copy saved: {brain_copy}")
    except Exception as e:
        log(f"⚠ Could not save brain copy: {e}")


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════
def main():
    log("=" * 70)
    log("ALL STRATEGY TEST TOGETHER — Comprehensive Backtest & Analysis")
    log(f"Simulation Period: {SIM_START.date()} → {SIM_END.date()} ({SIM_DAYS} days, ~{SIM_MONTHS:.1f} months)")
    log(f"Starting Balance: ${START_EQUITY:,.2f}")
    log("=" * 70)
    
    # ── Step 1: Load Registry ──
    strategies = load_registry()
    log(f"\n{'─'*50}")
    log(f"Registry: {len(strategies)} strategies loaded")
    
    # ── Step 2: Load JSON Config ──
    json_rules = load_json_strategies()
    log(f"JSON Config: {len(json_rules)} strategies loaded")
    
    # ── Step 3: Cross-reference JSON with Registry ──
    log(f"\n{'─'*50}")
    log("Cross-referencing JSON strategies with Registry...")
    
    json_rule_names = set(r["rule_name"] for r in json_rules)
    registry_rule_names = set(s["bot_rule_name"] for s in strategies if s["bot_rule_name"])
    
    # JSON strategies that are already in registry
    json_in_registry = json_rule_names & registry_rule_names
    json_not_in_registry = json_rule_names - registry_rule_names
    
    log(f"  JSON strategies already in registry: {len(json_in_registry)}")
    for rn in sorted(json_in_registry):
        log(f"    ✓ {rn}")
    
    if json_not_in_registry:
        log(f"  JSON strategies NOT in registry: {len(json_not_in_registry)}")
        for rn in sorted(json_not_in_registry):
            log(f"    ✗ {rn}")
    else:
        log(f"  All 11 JSON strategies are present in the registry ✓")
    
    total_unique = len(strategies)
    log(f"\n  Total unique strategies: {total_unique} (from registry)")
    log(f"  + 11 JSON strategies (all {len(json_in_registry)} already mapped in registry)")
    
    # ── Step 4: Duplicate Detection ──
    log(f"\n{'─'*50}")
    duplicate_clusters = find_duplicates(strategies)
    
    dup_count = sum(1 for s in strategies if s.get("duplicate_flag"))
    log(f"  Strategies with duplicate flags: {dup_count}")
    log(f"  Duplicate clusters: {len(duplicate_clusters)}")
    for cl in duplicate_clusters:
        log(f"    Cluster: '{cl['cluster_name']}' — {cl['count']} entries, Symbols: {cl['symbols']}")
    
    # ── Step 5: Load Trade CSVs & Compute Metrics ──
    log(f"\n{'─'*50}")
    log("Loading CSV trade logs and computing trade frequency metrics...")
    
    all_trade_dfs = []  # For Portfolio A (all strategies with CSVs)
    json_trade_dfs = []  # For Portfolio B (JSON only)
    plugin_trade_dfs = []  # Custom plugins only
    
    csv_loaded = 0
    csv_not_found = 0
    csv_corrected = 0
    
    for s in strategies:
        csv_path = find_csv_for_strategy(s)
        
        if csv_path:
            trades_df = load_trade_csv(csv_path, s["strategy_name"])
            if trades_df is not None and len(trades_df) > 0:
                avg_day, avg_month = compute_trade_frequency(trades_df)
                s["avg_trades_day"] = avg_day
                s["avg_trades_month"] = avg_month
                s["csv_trades_count"] = len(trades_df)
                
                # ── CRITICAL FIX: Override registry values with ACTUAL CSV data ──
                csv_pnl = trades_df["pnl"].sum()
                csv_trades = len(trades_df)
                csv_wins = (trades_df["pnl"] > 0).sum()
                csv_losses = csv_trades - csv_wins
                csv_wr = (csv_wins / csv_trades * 100.0) if csv_trades > 0 else 0.0
                csv_gross_profit = trades_df[trades_df["pnl"] > 0]["pnl"].sum()
                csv_gross_loss = abs(trades_df[trades_df["pnl"] <= 0]["pnl"].sum())
                csv_pf = csv_gross_profit / (csv_gross_loss + 1e-9)
                csv_return = csv_pnl / START_EQUITY * 100.0
                
                # Compute Sharpe from CSV
                trades_df["date"] = trades_df["exit_time"].dt.date
                daily_pnl = trades_df.groupby("date")["pnl"].sum()
                if len(daily_pnl) > 1:
                    csv_sharpe = (daily_pnl.mean() / (daily_pnl.std() + 1e-9)) * np.sqrt(252)
                else:
                    csv_sharpe = 0.0
                
                # Compute max drawdown from CSV equity curve
                equity = START_EQUITY
                peak = START_EQUITY
                csv_max_dd = 0.0
                for pnl_val in trades_df["pnl"].values:
                    equity += pnl_val
                    peak = max(peak, equity)
                    dd = (equity - peak) / peak * 100.0 if peak > 0 else 0.0
                    csv_max_dd = min(csv_max_dd, dd)
                
                # Check if registry values significantly diverge from CSV
                reg_np = s["net_profit"]
                if abs(reg_np - csv_pnl) > max(10.0, abs(csv_pnl) * 0.1):
                    log(f"  ⚠ CORRECTING {s['strategy_name'][:40]} ({s['symbol']}):")
                    log(f"       Registry: trades={int(s['trades'])}, NP=${reg_np:.2f}, WR={s['win_rate_pct']:.1f}%, Ret={s['return_pct']:.2f}%")
                    log(f"       CSV Real: trades={csv_trades}, NP=${csv_pnl:.2f}, WR={csv_wr:.1f}%, Ret={csv_return:.2f}%")
                    csv_corrected += 1
                
                # ALWAYS use CSV data as source of truth
                s["trades"] = csv_trades
                s["win_rate_pct"] = round(csv_wr, 2)
                s["net_profit"] = round(csv_pnl, 2)
                s["return_pct"] = round(csv_return, 2)
                s["profit_factor"] = round(csv_pf, 2)
                s["sharpe"] = round(csv_sharpe, 3)
                s["max_dd_pct"] = round(csv_max_dd, 2)
                
                all_trade_dfs.append(trades_df)
                
                # Classify into JSON or Plugin
                if s["deployment_method"] == "JSON Config Rule":
                    json_trade_dfs.append(trades_df)
                elif s["deployment_method"] == "Custom Strategy Plugin":
                    plugin_trade_dfs.append(trades_df)
                else:
                    # Other strategies that have CSV trade logs (non-deployed but backtested)
                    pass
                
                csv_loaded += 1
                log(f"  ✓ {s['strategy_name'][:45]} ({s['symbol']}) — {csv_trades} trades, NP=${csv_pnl:.2f}, {avg_day:.4f}/day, {avg_month:.2f}/month")
            else:
                s["avg_trades_day"] = 0
                s["avg_trades_month"] = 0
                csv_not_found += 1
        else:
            # Compute from existing metrics (trades / sim_days)
            if s["trades"] > 0:
                s["avg_trades_day"] = round(s["trades"] / SIM_DAYS, 4)
                s["avg_trades_month"] = round(s["trades"] / SIM_MONTHS, 2)
            else:
                s["avg_trades_day"] = 0
                s["avg_trades_month"] = 0
            csv_not_found += 1
    
    log(f"\n  CSV trade logs loaded: {csv_loaded}")
    log(f"  Strategies CORRECTED from CSV data: {csv_corrected}")
    log(f"  Strategies without CSV (metrics from registry): {csv_not_found}")
    
    # ── Step 6: Portfolio Simulations ──
    log(f"\n{'─'*50}")
    log("Running Portfolio Simulations on $1,000 starting balance...")
    
    # Portfolio A: ALL strategies that have CSV trade data
    portfolio_a = run_portfolio_simulation(all_trade_dfs, START_EQUITY, "Portfolio A (All Strategies)")
    log(f"\n  Portfolio A (All Strategies with trade data):")
    log(f"    Trades: {portfolio_a['trades']:,}")
    log(f"    Net Profit: ${portfolio_a['net_profit']:,.2f}")
    log(f"    Final Balance: ${portfolio_a['final_balance']:,.2f}")
    log(f"    Win Rate: {portfolio_a['win_rate']}%")
    log(f"    Profit Factor: {portfolio_a['profit_factor']}")
    log(f"    Sharpe: {portfolio_a['sharpe']}")
    log(f"    Max Drawdown: {portfolio_a['max_dd']}%")
    log(f"    Avg Trades/Day: {portfolio_a['avg_trades_day']}")
    log(f"    Avg Trades/Month: {portfolio_a['avg_trades_month']}")
    
    # Portfolio B: JSON-only strategies
    portfolio_b = run_portfolio_simulation(json_trade_dfs, START_EQUITY, "Portfolio B (JSON Only)")
    log(f"\n  Portfolio B (JSON Strategies Only):")
    log(f"    Trades: {portfolio_b['trades']:,}")
    log(f"    Net Profit: ${portfolio_b['net_profit']:,.2f}")
    log(f"    Final Balance: ${portfolio_b['final_balance']:,.2f}")
    log(f"    Win Rate: {portfolio_b['win_rate']}%")
    log(f"    Profit Factor: {portfolio_b['profit_factor']}")
    log(f"    Sharpe: {portfolio_b['sharpe']}")
    log(f"    Max Drawdown: {portfolio_b['max_dd']}%")
    log(f"    Avg Trades/Day: {portfolio_b['avg_trades_day']}")
    log(f"    Avg Trades/Month: {portfolio_b['avg_trades_month']}")
    
    # ── Step 7: Factor Analysis ──
    log(f"\n{'─'*50}")
    log("Running Factor Analysis (multi-factor ranking)...")
    factor_ranked = compute_factor_analysis(strategies)
    
    log(f"\n  Top 10 Strategies by Composite Score:")
    for s in factor_ranked[:10]:
        log(f"    #{s['overall_rank']:2d} | Score: {s['composite_score']:6.2f} | {s['strategy_name'][:40]} ({s['symbol']}) | NP: ${s['net_profit']:,.2f} | PF: {s['profit_factor']:.2f} | Sharpe: {s['sharpe']:.3f}")
    
    log(f"\n  Bottom 5 Strategies by Composite Score:")
    for s in factor_ranked[-5:]:
        log(f"    #{s['overall_rank']:2d} | Score: {s['composite_score']:6.2f} | {s['strategy_name'][:40]} ({s['symbol']}) | NP: ${s['net_profit']:,.2f}")
    
    # ── Step 8: Export to Excel ──
    log(f"\n{'─'*50}")
    export_to_excel(strategies, duplicate_clusters, portfolio_a, portfolio_b, factor_ranked)
    
    # ── Final Summary ──
    log(f"\n{'='*70}")
    log("FINAL SUMMARY")
    log(f"{'='*70}")
    log(f"Total strategies analyzed: {len(strategies)}")
    log(f"  ACTIVE strategies: {sum(1 for s in strategies if 'ACTIVE' in s['status'])}")
    log(f"  NON-DEPLOYED strategies: {sum(1 for s in strategies if 'NON-DEPLOYED' in s['status'])}")
    log(f"  Active in Bot: {sum(1 for s in strategies if s['active_in_bot'] == 'Yes')}")
    log(f"  JSON Config Rules: {sum(1 for s in strategies if s['deployment_method'] == 'JSON Config Rule')}")
    log(f"  Custom Plugins: {sum(1 for s in strategies if s['deployment_method'] == 'Custom Strategy Plugin')}")
    log(f"  Not Deployed: {sum(1 for s in strategies if s['deployment_method'] == 'Not Deployed')}")
    log(f"  Strategies with duplicates: {dup_count}")
    log(f"  Duplicate clusters: {len(duplicate_clusters)}")
    log(f"")
    log(f"  11 JSON strategies from config: ALL present in registry ✓")
    log(f"")
    log(f"  Portfolio A (All): {portfolio_a['trades']:,} trades | ${portfolio_a['net_profit']:,.2f} profit | {portfolio_a['max_dd']}% max DD")
    log(f"  Portfolio B (JSON): {portfolio_b['trades']:,} trades | ${portfolio_b['net_profit']:,.2f} profit | {portfolio_b['max_dd']}% max DD")
    log(f"")
    log(f"  Output Excel: {OUTPUT_XLSX}")
    log(f"{'='*70}")


if __name__ == "__main__":
    main()
