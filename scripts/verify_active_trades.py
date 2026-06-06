import sys
import os
# Bootstrap import system to find the project root
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')) or os.path.exists(os.path.join(parent_path, 'config', 'paths.py')):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from config.paths import PATHS

import os
import json
import pandas as pd
import numpy as np

DATA_DIR = r"PATHS["historical_data"]"
path = r"c:\Users\sanaskri\Desktop\main_bot\AI agents\trading_agents\results\mined_rules.json"

with open(path, "r") as f:
    rules = json.load(f)

# Group rules by symbol and timeframe
m15_m5_rules = [r for r in rules if r.get("timeframe") in ["M5", "M15"]]
print(f"Loaded {len(m15_m5_rules)} rules for M5/M15.")

def calculate_indicators(df):
    df = df.copy()
    close = df["close"]
    volume = df["volume"] if "volume" in df.columns else pd.Series(np.ones(len(df)), index=df.index)
    
    # RSI 21 and RSI 7
    def calculate_rsi(series, period=21):
        delta = series.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
        avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
        rs = avg_gain / (avg_loss + 1e-9)
        return (100 - (100 / (1 + rs))).fillna(50)
        
    df["rsi_21"] = calculate_rsi(close, 21)
    df["rsi_7"] = calculate_rsi(close, 7)
    df["sma50"] = close.rolling(50).mean().bfill()
    df["sma200"] = close.rolling(200).mean().bfill()
    df["close_to_sma50"] = close / df["sma50"]
    df["close_to_sma200"] = close / df["sma200"]
    
    # EMA21
    df["ema21"] = close.ewm(span=21, adjust=False).mean()
    df["close_to_ema21"] = close / df["ema21"]
    
    # ATR 14
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr_14"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
    df["atr_ratio"] = df["atr_14"] / (close + 1e-9)
    
    # BB
    sma20 = close.rolling(20).mean().bfill()
    std20 = close.rolling(20).std().fillna(0)
    df["bb_low"] = sma20 - 2.0 * std20
    df["bb_high"] = sma20 + 2.0 * std20
    df["bb_pct"] = (close - df["bb_low"]) / (df["bb_high"] - df["bb_low"] + 1e-9)
    
    # MACD (standard parameters: 12, 26, 9)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd_line"] = ema12 - ema26
    df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd_line"] - df["macd_signal"]
    
    # Volume ratios
    vol_sma = volume.rolling(20).mean().bfill()
    df["volume_ratio"] = volume / (vol_sma + 1e-9)
    df["volume_spread"] = (df["high"] - df["low"]) / (volume + 1e-9)
    
    return df

# Load data files
data_cache = {}
for sym in ["XAUUSD", "BTCUSD"]:
    for tf in ["m5", "m15"]:
        sym_lower = sym.lower()
        import glob
        pattern = os.path.join(DATA_DIR, f"{sym_lower}-{tf}-*.csv")
        files = glob.glob(pattern)
        if files:
            df = pd.read_csv(files[0])
            df.columns = [c.strip().lower() for c in df.columns]
            df = df.sort_values("timestamp")
            df = calculate_indicators(df)
            data_cache[(sym, tf.upper())] = df
            print(f"Loaded {sym} {tf.upper()} file with {len(df)} rows.")

# Scan rules
results = []
for rule in m15_m5_rules:
    sym = rule["symbol"]
    tf = rule["timeframe"]
    if (sym, tf) not in data_cache:
        continue
    df = data_cache[(sym, tf)]
    
    # Count triggers
    cond_parsed = []
    for cond in rule["conditions"]:
        cond_parsed.append((cond["feature"], cond["op"], cond["value"]))
    
    triggers = 0
    # Apply conditions to each bar
    mask = pd.Series(True, index=df.index)
    for feat, op, val in cond_parsed:
        if feat not in df.columns:
            mask = pd.Series(False, index=df.index)
            break
        actual = df[feat]
        if op == "<=":
            mask = mask & (actual <= val)
        elif op == "<":
            mask = mask & (actual < val)
        elif op == ">=":
            mask = mask & (actual >= val)
        elif op == ">":
            mask = mask & (actual > val)
            
    triggers = mask.sum()
    results.append({
        "rule_name": rule["rule_name"],
        "symbol": sym,
        "timeframe": tf,
        "direction": rule["direction"],
        "triggers": triggers,
        "conditions": rule["conditions"]
    })

# Print top 5 for each symbol and timeframe
df_res = pd.DataFrame(results)
for sym in ["XAUUSD", "BTCUSD"]:
    for tf in ["M5", "M15"]:
        print(f"\n--- Top 5 Active Rules for {sym} {tf} ---")
        sub = df_res[(df_res["symbol"] == sym) & (df_res["timeframe"] == tf)]
        if sub.empty:
            print("No rules found.")
            continue
        sub_sorted = sub.sort_values("triggers", ascending=False)
        for _, row in sub_sorted.head(5).iterrows():
            print(f"Name: {row['rule_name']}")
            print(f"  Triggers: {row['triggers']} | Direction: {row['direction']}")
            print(f"  Conditions: {row['conditions']}")
