import os
import sys
import pandas as pd
import numpy as np
import time

project_root = r"C:\Users\sanaskri\Desktop\main_bot"
sys.path.insert(0, project_root)

BACKTEST_RESULTS_DIR = os.path.join(project_root, "strategies", "backtest_results")
DATA_DIR = os.path.join(project_root, "data", "historical")

# Load 1-minute data for BTCUSD
btc_m1_path = os.path.join(DATA_DIR, "btcusd-m1-ask-2023-08-20-2025-08-20.csv")
print("Loading BTCUSD M1 data...")
t0 = time.time()
df_m1 = pd.read_csv(btc_m1_path)
df_m1.columns = [c.strip().lower() for c in df_m1.columns]
df_m1["timestamp_dt"] = pd.to_datetime(df_m1["timestamp"], unit='ms')
df_m1 = df_m1.sort_values("timestamp_dt").reset_index(drop=True)
print(f"Loaded {len(df_m1)} rows in {time.time() - t0:.2f} seconds")

# Load a sample trade CSV
trade_csv_path = os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_PPA_Backtest_Trades.csv")
df_trades = pd.read_csv(trade_csv_path)
df_trades.columns = [c.strip().lower() for c in df_trades.columns]
df_trades["entry_time"] = pd.to_datetime(df_trades["entry_time"])
df_trades["exit_time"] = pd.to_datetime(df_trades["exit_time"])

print(f"Loaded {len(df_trades)} trades")

# Fast lookup structure
# Index by timestamp for O(1) lookup
m1_times = df_m1["timestamp_dt"].values
m1_highs = df_m1["high"].values
m1_lows = df_m1["low"].values
m1_closes = df_m1["close"].values

# Create a mapping from datetime to index
time_to_idx = {pd.Timestamp(t): i for i, t in enumerate(m1_times)}

print("Starting simulation...")
t0 = time.time()
simulated_trades = []
for idx, row in df_trades.iterrows():
    entry_time = row["entry_time"]
    exit_time = row["exit_time"]
    entry_price = row["entry_price"]
    direction = 1 if row["direction"] == "LONG" or row["direction"] == 1 else -1
    
    # Find entry index
    entry_idx = time_to_idx.get(entry_time)
    if entry_idx is None:
        # search closest
        entry_idx = np.searchsorted(m1_times, entry_time)
        if entry_idx >= len(m1_times):
            continue
            
    # Set fixed SL/TP (e.g. 1.0% SL, 2.0% TP)
    sl_dist = entry_price * 0.01
    tp_dist = entry_price * 0.02
    sl_price = entry_price - direction * sl_dist
    tp_price = entry_price + direction * tp_dist
    
    # Find exit time from original trade as horizon boundary
    max_idx = time_to_idx.get(exit_time)
    if max_idx is None:
        max_idx = np.searchsorted(m1_times, exit_time)
        max_idx = min(max_idx, len(m1_times) - 1)
        
    exited = False
    exit_price = entry_price
    exit_time_sim = exit_time
    
    for i in range(entry_idx, max_idx + 1):
        high_i = m1_highs[i]
        low_i = m1_lows[i]
        close_i = m1_closes[i]
        
        if direction == 1:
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
        else:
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
        # exit at horizon (exit of original trade)
        exit_price = m1_closes[max_idx]
        exit_time_sim = m1_times[max_idx]
        
    pnl = direction * (exit_price - entry_price)
    simulated_trades.append({
        "entry_time": entry_time,
        "exit_time": exit_time_sim,
        "pnl": pnl,
        "entry_price": entry_price,
        "exit_price": exit_price
    })

print(f"Simulated {len(simulated_trades)} trades in {time.time() - t0:.4f} seconds")
print("First 3 simulated trades:")
for t in simulated_trades[:3]:
    print(t)
