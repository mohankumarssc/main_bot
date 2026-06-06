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
import glob
import pandas as pd
import numpy as np
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

# --- Paths ---
DATA_DIR = r"PATHS["historical_data"]"
WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "AMT_Order_Flow_Backtest.xlsx")

def log(msg):
    print(f"[AMT-ORDER-FLOW] {msg}")

def get_lvn_price(highs, lows, volumes, bins=5):
    if len(highs) == 0:
        return 0.0
    min_p = min(lows)
    max_p = max(highs)
    if max_p == min_p:
        return min_p
    bin_width = (max_p - min_p) / bins
    bin_vols = np.zeros(bins)
    for i in range(bins):
        b_low = min_p + i * bin_width
        b_high = b_low + bin_width
        for h, l, v in zip(highs, lows, volumes):
            if h >= b_low and l <= b_high:
                bin_vols[i] += v
    min_idx = np.argmin(bin_vols)
    return min_p + min_idx * bin_width + bin_width / 2

def calculate_m5_indicators(df, symbol):
    df = df.copy()
    
    # 120-period rolling high/low for Balance boundaries
    df["rolling_high_120"] = df["high"].rolling(120).max()
    df["rolling_low_120"] = df["low"].rolling(120).min()
    df["rolling_range_pct"] = (df["rolling_high_120"] - df["rolling_low_120"]) / (df["rolling_low_120"] + 1e-9) * 100
    
    # VWAP-based rolling POC (Point of Control) for Balance target
    df["pv"] = df["close"] * df["volume"]
    df["poc_est"] = df["pv"].rolling(120).sum() / (df["volume"].rolling(120).sum() + 1e-9)
    
    # Pre-compute rolling LVN of the last 12 candles (1 hour impulse)
    highs = df["high"].values
    lows = df["low"].values
    vols = df["volume"].values
    lvn_arr = np.zeros(len(df))
    for t in range(12, len(df)):
        lvn_arr[t] = get_lvn_price(highs[t-12:t], lows[t-12:t], vols[t-12:t])
    df["lvn_est"] = lvn_arr
    
    # M5 ATR for volatility normalization
    close = df["close"]
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr_m5"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
    
    return df

def run_amt_backtest(symbol, model_type):
    log(f"Starting AMT & Order Flow Backtest for {symbol} ({model_type})...")
    
    # 1. Load M5 data
    m5_files = glob.glob(os.path.join(DATA_DIR, f"{symbol.lower()}-m5-*.csv"))
    if not m5_files:
        log(f"ERROR: Missing M5 CSV for {symbol}!")
        return None
    df_m5_raw = pd.read_csv(m5_files[0])
    df_m5_raw.columns = [c.strip().lower() for c in df_m5_raw.columns]
    df_m5 = df_m5_raw.sort_values("timestamp").reset_index(drop=True)
    df_m5 = calculate_m5_indicators(df_m5, symbol)
    
    # 2. Load M1 data
    m1_files = glob.glob(os.path.join(DATA_DIR, f"{symbol.lower()}-m1-*.csv"))
    if not m1_files:
        log(f"ERROR: Missing M1 CSV for {symbol}!")
        return None
    df_m1_raw = pd.read_csv(m1_files[0])
    df_m1_raw.columns = [c.strip().lower() for c in df_m1_raw.columns]
    df_m1 = df_m1_raw.sort_values("timestamp").reset_index(drop=True)
    
    # M1 CVD and Volume MA
    df_m1["delta"] = df_m1["volume"] * np.sign(df_m1["close"] - df_m1["open"])
    df_m1["cvd"] = df_m1["delta"].cumsum()
    df_m1["vol_ma"] = df_m1["volume"].rolling(20).mean()
    
    # M1 ATR for SL wicking
    close = df_m1["close"]
    hl = df_m1["high"] - df_m1["low"]
    hc = np.abs(df_m1["high"] - close.shift())
    lc = np.abs(df_m1["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df_m1["atr_m1"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
    
    # 3. Chronologically align M5 indicators to M1
    df_m5["m5_close_time"] = df_m5["timestamp"] + 5 * 60 * 1000
    df_m5_sorted = df_m5.sort_values("m5_close_time")
    df_m1_sorted = df_m1.sort_values("timestamp")
    
    df_merged = pd.merge_asof(
        df_m1_sorted,
        df_m5_sorted[["m5_close_time", "rolling_high_120", "rolling_low_120", "rolling_range_pct", "poc_est", "lvn_est", "atr_m5"]],
        left_on="timestamp",
        right_on="m5_close_time",
        direction="backward"
    ).sort_values("timestamp").reset_index(drop=True)
    
    n = len(df_merged)
    log(f"Merged M1/M5 dataset length: {n} rows.")
    
    times = pd.to_datetime(df_merged["timestamp"], unit='ms')
    closes = df_merged["close"].values
    highs = df_merged["high"].values
    lows = df_merged["low"].values
    opens = df_merged["open"].values
    volumes = df_merged["volume"].values
    cvds = df_merged["cvd"].values
    vol_mas = df_merged["vol_ma"].values
    atrs_m1 = df_merged["atr_m1"].values
    
    r_highs = df_merged["rolling_high_120"].values
    r_lows = df_merged["rolling_low_120"].values
    r_ranges = df_merged["rolling_range_pct"].values
    pocs = df_merged["poc_est"].values
    lvns = df_merged["lvn_est"].values
    atrs_m5 = df_merged["atr_m5"].values
    
    # Strategy settings
    range_threshold = 2.0 if symbol == "BTCUSD" else 1.2
    tick_size = 10.0 if symbol == "BTCUSD" else 0.1
    contract_scale = 1.0 if symbol == "BTCUSD" else 100.0
    
    # Simulation state
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    # Daily halt parameters
    current_day = None
    day_start_equity = 1000.0
    day_pnl = 0.0
    day_halt = False
    
    # Position state
    in_position = False
    direction = 0  # 1: LONG, -1: SHORT
    entry_price = 0.0
    sl_price = 0.0
    tp_price = 0.0
    entry_time = None
    lot_size = 0.0
    entry_cvd = 0.0
    is_breakeven = False
    
    # Fake breakout extremes tracker
    fake_high = 0.0
    fake_low = 0.0
    
    trades = []
    
    for t in range(120, n):
        # Peak equity and drawdown tracking
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        if equity <= 10.0:
            equity = 0.0
            break
            
        time_t = times[t]
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        open_t = opens[t]
        vol_t = volumes[t]
        cvd_t = cvds[t]
        v_ma = vol_mas[t]
        atr_t = atrs_m1[t]
        
        r_high = r_highs[t]
        r_low = r_lows[t]
        r_range = r_ranges[t]
        poc_t = pocs[t]
        lvn_t = lvns[t]
        
        # 1. Manage Daily Rollover & Loss Limits
        t_date = time_t.date()
        if t_date != current_day:
            current_day = t_date
            day_start_equity = equity
            day_pnl = 0.0
            day_halt = False
            
        # Hard daily loss check (2% of starting daily balance)
        if day_pnl <= -0.02 * day_start_equity:
            day_halt = True
            
        # 2. Manage Active Position Exits
        if in_position:
            exited = False
            exit_price = 0.0
            pnl = 0.0
            exit_reason = ""
            
            # Intraday SL/TP simulation
            if direction == 1:  # LONG
                if low_t <= sl_price and high_t >= tp_price:
                    exit_price = sl_price
                    exited = True
                    exit_reason = "SL (Conservative)"
                elif low_t <= sl_price:
                    exit_price = sl_price
                    exited = True
                    exit_reason = "SL"
                elif high_t >= tp_price:
                    exit_price = tp_price
                    exited = True
                    exit_reason = "TP"
                # CVD Divergence Check: If price makes a new high but CVD is lower than entry
                elif close_t > entry_price and cvd_t < entry_cvd - 100.0:
                    exit_price = close_t
                    exited = True
                    exit_reason = "CVD Divergence Exit"
                # CVD Re-entry Breakeven: Pulling back but CVD surging in direction
                elif not is_breakeven and close_t <= entry_price + 0.5 * atr_t and cvd_t > entry_cvd + 500.0:
                    sl_price = entry_price
                    is_breakeven = True
                    
                if exited:
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
            else:  # SHORT
                if high_t >= sl_price and low_t <= tp_price:
                    exit_price = sl_price
                    exited = True
                    exit_reason = "SL (Conservative)"
                elif high_t >= sl_price:
                    exit_price = sl_price
                    exited = True
                    exit_reason = "SL"
                elif low_t <= tp_price:
                    exit_price = tp_price
                    exited = True
                    exit_reason = "TP"
                # CVD Divergence Check
                elif close_t < entry_price and cvd_t > entry_cvd + 100.0:
                    exit_price = close_t
                    exited = True
                    exit_reason = "CVD Divergence Exit"
                # CVD Re-entry Breakeven
                elif not is_breakeven and close_t >= entry_price - 0.5 * atr_t and cvd_t < entry_cvd - 500.0:
                    sl_price = entry_price
                    is_breakeven = True
                    
                if exited:
                    pnl = (entry_price - exit_price) * lot_size * contract_scale
                    
            # Breakeven management on local structural breakouts
            if in_position and not is_breakeven:
                # LONG: price clears recent high
                if direction == 1 and close_t > max(highs[max(0, t-5):t]):
                    sl_price = entry_price
                    is_breakeven = True
                # SHORT: price clears recent low
                elif direction == -1 and close_t < min(lows[max(0, t-5):t]):
                    sl_price = entry_price
                    is_breakeven = True
                    
            if exited:
                equity += pnl
                day_pnl += pnl
                trades.append({
                    "entry_time": entry_time,
                    "exit_time": time_t,
                    "model": f"{model_type}",
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 4),
                    "exit_price": round(exit_price, 4),
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2),
                    "exit_reason": exit_reason,
                    "drawdown": round((equity - peak_equity) / peak_equity * 100, 2)
                })
                in_position = False
                
        # 3. Check for New Entries
        if not in_position and not day_halt:
            # No Session Time Filter
            if True:
                # Broader Market State classification
                is_balanced = r_range <= range_threshold
                
                # Volume Aggression filter (2x Vol MA)
                is_aggressive = vol_t > 2.0 * v_ma
                
                # Pre-calculate fake breakout extremes
                fake_high = max(highs[max(0, t-15):t])
                fake_low = min(lows[max(0, t-15):t])
                
                # --- Model 1: Trend-Following (Imbalance) ---
                if model_type == "Model 1" and not is_balanced:
                    # Bullish Breakout
                    if close_t > r_high:
                        # Pullback to Low Volume Node
                        if low_t <= lvn_t and is_aggressive and close_t > open_t:
                            # Enter LONG
                            in_position = True
                            direction = 1
                            entry_price = close_t
                            entry_time = time_t
                            entry_cvd = cvd_t
                            is_breakeven = False
                            
                            # SL tightly below candle low
                            sl_dist = max(entry_price - low_t, 1.0 * atr_t)
                            sl_price = entry_price - sl_dist
                            tp_price = entry_price + 2.0 * sl_dist  # 1:2 Target
                            
                            # Sizing (0.5% risk)
                            risk_amt = equity * 0.005
                            lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                            
                            # Leverage limits (max 10x leverage)
                            max_units = (equity * 10.0) / (entry_price * contract_scale)
                            lot_size = min(lot_size, max_units)
                            lot_size = round(max(0.0001, lot_size), 4)
                            
                    # Bearish Breakout
                    elif close_t < r_low:
                        # Pullback to Low Volume Node
                        if high_t >= lvn_t and is_aggressive and close_t < open_t:
                            # Enter SHORT
                            in_position = True
                            direction = -1
                            entry_price = close_t
                            entry_time = time_t
                            entry_cvd = cvd_t
                            is_breakeven = False
                            
                            # SL tightly above candle high
                            sl_dist = max(high_t - entry_price, 1.0 * atr_t)
                            sl_price = entry_price + sl_dist
                            tp_price = entry_price - 2.0 * sl_dist
                            
                            # Sizing (0.5% risk)
                            risk_amt = equity * 0.005
                            lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                            
                            max_units = (equity * 10.0) / (entry_price * contract_scale)
                            lot_size = min(lot_size, max_units)
                            lot_size = round(max(0.0001, lot_size), 4)
                            
                # --- Model 2: Mean-Reverting (Failed Breakout) ---
                elif model_type == "Model 2" and is_balanced:
                    # Bullish Fake Breakout (Price swept high, but snapped back)
                    if df_merged["high"].iloc[max(0, t-5):t].max() > r_high and close_t < r_high:
                        # Retrace to LVN
                        if high_t >= lvn_t and is_aggressive and close_t < open_t:
                            # Enter SHORT
                            in_position = True
                            direction = -1
                            entry_price = close_t
                            entry_time = time_t
                            entry_cvd = cvd_t
                            is_breakeven = False
                            
                            # SL 1-2 ticks inside fake breakout high (avoid slippage zone)
                            sl_price = fake_high - 2 * tick_size
                            sl_dist = sl_price - entry_price
                            if sl_dist < 1.0 * atr_t:
                                sl_dist = 1.0 * atr_t
                                sl_price = entry_price + sl_dist
                                
                            tp_price = poc_t  # Target Range POC
                            if tp_price >= entry_price:
                                tp_price = entry_price - 1.5 * sl_dist  # Fallback
                                
                            # Sizing (0.5% risk)
                            risk_amt = equity * 0.005
                            lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                            
                            max_units = (equity * 10.0) / (entry_price * contract_scale)
                            lot_size = min(lot_size, max_units)
                            lot_size = round(max(0.0001, lot_size), 4)
                            
                    # Bearish Fake Breakout (Price swept low, but snapped back)
                    elif df_merged["low"].iloc[max(0, t-5):t].min() < r_low and close_t > r_low:
                        # Retrace to LVN
                        if low_t <= lvn_t and is_aggressive and close_t > open_t:
                            # Enter LONG
                            in_position = True
                            direction = 1
                            entry_price = close_t
                            entry_time = time_t
                            entry_cvd = cvd_t
                            is_breakeven = False
                            
                            # SL 1-2 ticks inside fake breakout low
                            sl_price = fake_low + 2 * tick_size
                            sl_dist = entry_price - sl_price
                            if sl_dist < 1.0 * atr_t:
                                sl_dist = 1.0 * atr_t
                                sl_price = entry_price - sl_dist
                                
                            tp_price = poc_t  # Target POC
                            if tp_price <= entry_price:
                                tp_price = entry_price + 1.5 * sl_dist
                                
                            # Sizing (0.5% risk)
                            risk_amt = equity * 0.005
                            lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                            
                            max_units = (equity * 10.0) / (entry_price * contract_scale)
                            lot_size = min(lot_size, max_units)
                            lot_size = round(max(0.0001, lot_size), 4)

    # Compile results
    total_trades = len(trades)
    if total_trades > 0:
        df_trades = pd.DataFrame(trades)
        wins = df_trades[df_trades["pnl"] > 0]
        losses = df_trades[df_trades["pnl"] <= 0]
        win_rate = len(wins) / total_trades * 100
        net_profit = equity - 1000.0
        return_pct = net_profit / 1000.0 * 100
        sum_wins = wins["pnl"].sum()
        sum_losses = abs(losses["pnl"].sum())
        profit_factor = sum_wins / (sum_losses + 1e-9) if sum_losses > 0 else 999.0
        pnl_series = df_trades["pnl"]
        sharpe = (pnl_series.mean() / (pnl_series.std() + 1e-9)) * np.sqrt(252) if len(pnl_series) > 1 else 0.0
    else:
        win_rate = 0.0
        net_profit = 0.0
        return_pct = 0.0
        profit_factor = 0.0
        sharpe = 0.0
        
    stats = {
        "Strategy Name": f"AMT & Order Flow: {model_type}",
        "Symbol": symbol,
        "Timeframe": "M5/M1",
        "Trades": total_trades,
        "Win Rate %": round(win_rate, 2),
        "Net Profit $": round(net_profit, 2),
        "Return %": round(return_pct, 2),
        "Profit Factor": round(profit_factor, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Max Drawdown %": round(max_drawdown, 2)
    }
    
    log(f"Completed backtest for {symbol} ({model_type}). Results: {stats}")
    return stats, trades

def run_and_save_all():
    log("Running Auction Market Theory (AMT) & Order Flow backtests separately...")
    
    results = []
    
    # 1. Run BTCUSD Model 1
    btc_m1_stats, btc_m1_trades = run_amt_backtest("BTCUSD", "Model 1")
    if btc_m1_stats:
        results.append(btc_m1_stats)
        pd.DataFrame(btc_m1_trades).to_csv(os.path.join(WORKSPACE_DIR, "BTCUSD_AMT_Model_1_Trades.csv"), index=False)
        
    # 2. Run XAUUSD Model 1
    xau_m1_stats, xau_m1_trades = run_amt_backtest("XAUUSD", "Model 1")
    if xau_m1_stats:
        results.append(xau_m1_stats)
        pd.DataFrame(xau_m1_trades).to_csv(os.path.join(WORKSPACE_DIR, "XAUUSD_AMT_Model_1_Trades.csv"), index=False)
        
    # 3. Run BTCUSD Model 2
    btc_m2_stats, btc_m2_trades = run_amt_backtest("BTCUSD", "Model 2")
    if btc_m2_stats:
        results.append(btc_m2_stats)
        pd.DataFrame(btc_m2_trades).to_csv(os.path.join(WORKSPACE_DIR, "BTCUSD_AMT_Model_2_Trades.csv"), index=False)
        
    # 4. Run XAUUSD Model 2
    xau_m2_stats, xau_m2_trades = run_amt_backtest("XAUUSD", "Model 2")
    if xau_m2_stats:
        results.append(xau_m2_stats)
        pd.DataFrame(xau_m2_trades).to_csv(os.path.join(WORKSPACE_DIR, "XAUUSD_AMT_Model_2_Trades.csv"), index=False)
        
    # Export to summary spreadsheet
    df_results = pd.DataFrame(results)
    df_results.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled Excel Worksheet creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "AMT Summary"
    
    # Style configuration
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F618D", end_color="1F618D", fill_type="solid") # Dark Blue Theme
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    border_side = Side(border_style="thin", color="D9D9D9")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    for col in range(1, 11):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        
    ws.row_dimensions[1].height = 28
    
    row_fill = PatternFill(start_color="EBF5FB", end_color="EBF5FB", fill_type="solid") # Soft Light Blue
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 24
        for c in range(1, 11):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            if c in (1, 2, 3):
                cell.alignment = left_align if c == 1 else center_align
                if c == 1:
                    cell.font = bold_font
            elif c == 4:
                cell.alignment = center_align
                cell.number_format = "#,##0"
            elif c in (5, 7, 10):
                cell.alignment = right_align
                cell.number_format = "0.00"
            elif c == 6:
                cell.alignment = right_align
                cell.number_format = "$#,##0.00"
                cell.font = bold_font
            elif c in (8, 9):
                cell.alignment = right_align
                cell.number_format = "0.00"
                
    for col in ws.columns:
        max_len = 0
        for cell in col:
            val = str(cell.value or "")
            max_len = max(max_len, len(val))
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    wb.save(OUTPUT_EXCEL)
    log(f"Successfully generated styled Excel report -> {OUTPUT_EXCEL}")
    
    # 3. Append results to Master_Backtest_Registry.xlsx
    master_path = os.path.join(WORKSPACE_DIR, "Master_Backtest_Registry.xlsx")
    if os.path.exists(master_path):
        log("Appending/Overwriting results in Master_Backtest_Registry.xlsx...")
        wb_master = openpyxl.load_workbook(master_path)
        ws_master = wb_master.active
        
        last_row = ws_master.max_row
        
        # We will clean up any existing rows for "AMT & Order Flow:" to prevent duplicates
        rows_to_delete = []
        for r in range(2, last_row + 1):
            val = ws_master.cell(row=r, column=1).value
            if val and (val.startswith("AMT & Order Flow:") or val == "Auction Market Theory (AMT) & Order Flow Strategy"):
                rows_to_delete.append(r)
                
        # Delete rows in reverse order to keep indices correct
        for r in sorted(rows_to_delete, reverse=True):
            ws_master.delete_rows(r)
            
        last_row = ws_master.max_row
        
        core_logic_m1 = (
            "Auction Market Theory (AMT) Model 1 (Trend-Following/Imbalance). "
            "Ranging balance classified over M5 120-period range width. "
            "Enter on breakout pullback to M5 impulse Low Volume Node (LVN) on M1 volume aggression (>2.0x SMA) "
            "with M1 trend-aligned close. SL below candle low, TP at strict 1:2 R:R. "
            "Session timing: 24/7 (No session filter). "
            "Risk sizing: 0.5% per trade with hard 2.0% daily loss limit. CVD divergence monitoring for exits."
        )
        
        core_logic_m2 = (
            "Auction Market Theory (AMT) Model 2 (Mean-Reverting/Failed Breakout). "
            "Ranging balance classified over M5 120-period range width. "
            "Enter on range fake breakout snapback pullback to LVN on M1 opposite-direction volume aggression. "
            "SL placed 1-2 ticks inside fake-out extreme (tick = 10 pts BTCUSD, 0.1 pts XAUUSD). TP at range POC. "
            "Session timing: 24/7 (No session filter). "
            "Risk sizing: 0.5% per trade with hard 2.0% daily loss limit. CVD divergence monitoring for exits."
        )
        
        append_data = [
            {
                "Strategy Name": "AMT & Order Flow: Model 1 (Trend-Following)",
                "Symbol": "BTCUSD",
                "Timeframe": "M5/M1",
                "Core Logic": core_logic_m1,
                "Period": "2-Year (Aug 2023 - Aug 2025)",
                "Trades": btc_m1_stats["Trades"],
                "Win Rate %": btc_m1_stats["Win Rate %"],
                "Net Profit": btc_m1_stats["Net Profit $"],
                "Return %": btc_m1_stats["Return %"],
                "Profit Factor": btc_m1_stats["Profit Factor"],
                "Sharpe": btc_m1_stats["Sharpe Ratio"],
                "Max DD": btc_m1_stats["Max Drawdown %"],
                "Status": "NON-DEPLOYED (Unprofitable)" if btc_m1_stats["Return %"] < 0 else "ACTIVE (Deployed/Deployable)" if btc_m1_stats["Max Drawdown %"] > -30 else "NON-DEPLOYED (High Drawdown)"
            },
            {
                "Strategy Name": "AMT & Order Flow: Model 1 (Trend-Following)",
                "Symbol": "XAUUSD",
                "Timeframe": "M5/M1",
                "Core Logic": core_logic_m1,
                "Period": "2-Year (Aug 2023 - Aug 2025)",
                "Trades": xau_m1_stats["Trades"],
                "Win Rate %": xau_m1_stats["Win Rate %"],
                "Net Profit": xau_m1_stats["Net Profit $"],
                "Return %": xau_m1_stats["Return %"],
                "Profit Factor": xau_m1_stats["Profit Factor"],
                "Sharpe": xau_m1_stats["Sharpe Ratio"],
                "Max DD": xau_m1_stats["Max Drawdown %"],
                "Status": "NON-DEPLOYED (Unprofitable)" if xau_m1_stats["Return %"] < 0 else "ACTIVE (Deployed/Deployable)" if xau_m1_stats["Max Drawdown %"] > -30 else "NON-DEPLOYED (High Drawdown)"
            },
            {
                "Strategy Name": "AMT & Order Flow: Model 2 (Mean-Reverting)",
                "Symbol": "BTCUSD",
                "Timeframe": "M5/M1",
                "Core Logic": core_logic_m2,
                "Period": "2-Year (Aug 2023 - Aug 2025)",
                "Trades": btc_m2_stats["Trades"],
                "Win Rate %": btc_m2_stats["Win Rate %"],
                "Net Profit": btc_m2_stats["Net Profit $"],
                "Return %": btc_m2_stats["Return %"],
                "Profit Factor": btc_m2_stats["Profit Factor"],
                "Sharpe": btc_m2_stats["Sharpe Ratio"],
                "Max DD": btc_m2_stats["Max Drawdown %"],
                "Status": "NON-DEPLOYED (Unprofitable)" if btc_m2_stats["Return %"] < 0 else "ACTIVE (Deployed/Deployable)" if btc_m2_stats["Max Drawdown %"] > -30 else "NON-DEPLOYED (High Drawdown)"
            },
            {
                "Strategy Name": "AMT & Order Flow: Model 2 (Mean-Reverting)",
                "Symbol": "XAUUSD",
                "Timeframe": "M5/M1",
                "Core Logic": core_logic_m2,
                "Period": "2-Year (Aug 2023 - Aug 2025)",
                "Trades": xau_m2_stats["Trades"],
                "Win Rate %": xau_m2_stats["Win Rate %"],
                "Net Profit": xau_m2_stats["Net Profit $"],
                "Return %": xau_m2_stats["Return %"],
                "Profit Factor": xau_m2_stats["Profit Factor"],
                "Sharpe": xau_m2_stats["Sharpe Ratio"],
                "Max DD": xau_m2_stats["Max Drawdown %"],
                "Status": "NON-DEPLOYED (Unprofitable)" if xau_m2_stats["Return %"] < 0 else "ACTIVE (Deployed/Deployable)" if xau_m2_stats["Max Drawdown %"] > -30 else "NON-DEPLOYED (High Drawdown)"
            }
        ]
        
        src_non_active = 38
        src_active = 40
        
        start_row = last_row + 1
        for idx, item in enumerate(append_data):
            curr_row = start_row + idx
            ws_master.row_dimensions[curr_row].height = 50.0
            
            ws_master.cell(row=curr_row, column=1, value=item["Strategy Name"])
            ws_master.cell(row=curr_row, column=2, value=item["Symbol"])
            ws_master.cell(row=curr_row, column=3, value=item["Timeframe"])
            ws_master.cell(row=curr_row, column=4, value=item["Core Logic"])
            ws_master.cell(row=curr_row, column=5, value=item["Period"])
            ws_master.cell(row=curr_row, column=6, value=item["Trades"])
            ws_master.cell(row=curr_row, column=7, value=item["Win Rate %"])
            ws_master.cell(row=curr_row, column=8, value=item["Net Profit"])
            ws_master.cell(row=curr_row, column=9, value=item["Return %"])
            ws_master.cell(row=curr_row, column=10, value=item["Profit Factor"])
            ws_master.cell(row=curr_row, column=11, value=item["Sharpe"])
            ws_master.cell(row=curr_row, column=12, value=item["Max DD"])
            ws_master.cell(row=curr_row, column=13, value=item["Status"])
            
            is_profitable = item["Return %"] >= 0 and item["Max DD"] > -30
            src_row = src_active if is_profitable else src_non_active
            
            for col in range(1, 14):
                src_cell = ws_master.cell(row=src_row, column=col)
                target_cell = ws_master.cell(row=curr_row, column=col)
                
                if src_cell.font:
                    target_cell.font = Font(
                        name=src_cell.font.name,
                        size=src_cell.font.size,
                        bold=src_cell.font.bold,
                        italic=src_cell.font.italic,
                        color=src_cell.font.color,
                        underline=src_cell.font.underline
                    )
                if src_cell.fill:
                    target_cell.fill = PatternFill(
                        fill_type=src_cell.fill.fill_type,
                        start_color=src_cell.fill.start_color,
                        end_color=src_cell.fill.end_color
                    )
                if src_cell.border:
                    target_cell.border = Border(
                        left=Side(border_style=src_cell.border.left.style, color=src_cell.border.left.color),
                        right=Side(border_style=src_cell.border.right.style, color=src_cell.border.right.color),
                        top=Side(border_style=src_cell.border.top.style, color=src_cell.border.top.color),
                        bottom=Side(border_style=src_cell.border.bottom.style, color=src_cell.border.bottom.color)
                    )
                if src_cell.alignment:
                    target_cell.alignment = Alignment(
                        horizontal=src_cell.alignment.horizontal,
                        vertical=src_cell.alignment.vertical,
                        wrap_text=True if col in [1, 4] else src_cell.alignment.wrap_text
                    )
                target_cell.number_format = src_cell.number_format
                
        wb_master.save(master_path)
        log(f"Successfully updated Master_Backtest_Registry.xlsx. Final max row: {ws_master.max_row}")

if __name__ == "__main__":
    run_and_save_all()
