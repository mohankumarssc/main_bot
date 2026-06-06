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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "New_Notebook_Strategies_Backtest.xlsx")

def log(msg):
    print(f"[NEW-STRATS] {msg}")

# =============================================================================
# STRATEGY 1: FIBONACCI RETRACEMENT (H4)
# =============================================================================
def run_fibonacci_backtest(symbol):
    log(f"Running Fibonacci Pullback strategy for {symbol} on H4...")
    
    sym_lower = symbol.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h4-*.csv"))
    if not files:
        log(f"ERROR: Missing H4 CSV file for {symbol}!")
        return None
        
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    n = len(df)
    times = pd.to_datetime(df["timestamp"], unit='ms')
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    
    # Swing lookback
    w = 3
    
    candidate_highs = []
    candidate_lows = []
    
    active_setup = None # dict: {'type', 'fib_level', 'sl', 'tp', 'setup_idx'}
    
    # Simulation state
    balance = 1000.0
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    in_position = False
    direction = 0 # 1: LONG, -1: SHORT
    entry_price = 0.0
    sl_price = 0.0
    tp_price = 0.0
    entry_time = None
    lot_size = 0.0
    
    trades = []
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    for t in range(2 * w + 1, n):
        # Update peak equity and drawdown
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        if equity <= 50.0:
            equity = 0.0
            break
            
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        time_t = times[t]
        
        # 1. Manage active position exits
        if in_position:
            exited = False
            exit_price = 0.0
            pnl = 0.0
            
            if direction == 1: # LONG
                if low_t <= sl_price:
                    exit_price = sl_price
                    exited = True
                elif high_t >= tp_price:
                    exit_price = tp_price
                    exited = True
                if exited:
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
            else: # SHORT
                if high_t >= sl_price:
                    exit_price = sl_price
                    exited = True
                elif low_t <= tp_price:
                    exit_price = tp_price
                    exited = True
                if exited:
                    pnl = (entry_price - exit_price) * lot_size * contract_scale
                    
            if exited:
                equity += pnl
                trades.append({
                    "strategy": "Fibonacci Pullback",
                    "symbol": symbol,
                    "entry_time": entry_time,
                    "exit_time": time_t,
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2)
                })
                in_position = False
                active_setup = None
                
        # 2. Swing High/Low confirmation at t-w
        swing_idx = t - w
        
        # Check Swing High
        is_sh = True
        for k in range(1, w + 1):
            if highs[swing_idx] < highs[swing_idx - k] or highs[swing_idx] < highs[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            candidate_highs.append({'index': swing_idx, 'price': highs[swing_idx]})
            # Define new downtrend pullback setup
            if candidate_lows:
                prev_low = candidate_lows[-1]
                # Swing range from high to low
                swing_range = highs[swing_idx] - prev_low['price']
                if swing_range > 0 and not in_position:
                    active_setup = {
                        'type': 'SHORT',
                        'fib_level': prev_low['price'] + 0.618 * swing_range,
                        'sl': highs[swing_idx] + 0.1 * swing_range,
                        'tp': prev_low['price'],
                        'setup_idx': t
                    }
                    
        # Check Swing Low
        is_sl = True
        for k in range(1, w + 1):
            if lows[swing_idx] > lows[swing_idx - k] or lows[swing_idx] > lows[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            candidate_lows.append({'index': swing_idx, 'price': lows[swing_idx]})
            # Define new uptrend pullback setup
            if candidate_highs:
                prev_high = candidate_highs[-1]
                # Swing range from low to high
                swing_range = prev_high['price'] - lows[swing_idx]
                if swing_range > 0 and not in_position:
                    active_setup = {
                        'type': 'LONG',
                        'fib_level': prev_high['price'] - 0.618 * swing_range,
                        'sl': lows[swing_idx] - 0.1 * swing_range,
                        'tp': prev_high['price'],
                        'setup_idx': t
                    }
                    
        # 3. Trigger setups
        if active_setup is not None and not in_position:
            if active_setup['type'] == 'LONG':
                # Price pulls back to touch Fib_level (0.618 retracement)
                if low_t <= active_setup['fib_level']:
                    in_position = True
                    direction = 1
                    entry_price = active_setup['fib_level']
                    sl_price = active_setup['sl']
                    tp_price = active_setup['tp']
                    entry_time = time_t
                    
                    risk = entry_price - sl_price
                    risk_amount = equity * 0.025
                    lot_size = risk_amount / (risk * contract_scale + 1e-9)
                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                    
            elif active_setup['type'] == 'SHORT':
                if high_t >= active_setup['fib_level']:
                    in_position = True
                    direction = -1
                    entry_price = active_setup['fib_level']
                    sl_price = active_setup['sl']
                    tp_price = active_setup['tp']
                    entry_time = time_t
                    
                    risk = sl_price - entry_price
                    risk_amount = equity * 0.025
                    lot_size = risk_amount / (risk * contract_scale + 1e-9)
                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                    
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
        
    return {
        "Strategy": "Fibonacci Pullback (H4)",
        "Symbol": symbol,
        "Trades": total_trades,
        "Win Rate %": round(win_rate, 2),
        "Net Profit $": round(net_profit, 2),
        "Return %": round(return_pct, 2),
        "Profit Factor": round(profit_factor, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Max Drawdown %": round(max_drawdown, 2)
    }, trades

# =============================================================================
# STRATEGY 2: LONDON CONTINUATION SESSION-BASED (M5)
# =============================================================================
def run_london_continuation_backtest(symbol):
    log(f"Running London Continuation strategy for {symbol} on M5...")
    
    sym_lower = symbol.lower()
    files_m5 = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-m5-*.csv"))
    files_h4 = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h4-*.csv"))
    if not files_m5 or not files_h4:
        log(f"ERROR: Missing CSV files for {symbol}!")
        return None
        
    df_m5 = pd.read_csv(files_m5[0])
    df_h4 = pd.read_csv(files_h4[0])
    
    # 1. Calculate Daily Trend Bias on H4 using EMA50 vs EMA200
    df_h4.columns = [c.strip().lower() for c in df_h4.columns]
    df_h4 = df_h4.sort_values("timestamp")
    df_h4["ema50"] = df_h4["close"].ewm(span=50, adjust=False).mean()
    df_h4["ema200"] = df_h4["close"].ewm(span=200, adjust=False).mean()
    df_h4["close_time"] = df_h4["timestamp"] + 4 * 3600 * 1000 # 4 hours close
    
    df_m5.columns = [c.strip().lower() for c in df_m5.columns]
    df_m5 = df_m5.sort_values("timestamp")
    
    # Chronologically align bias
    df_h4_merge = df_h4[["close_time", "ema50", "ema200"]].sort_values("close_time")
    df_merged = pd.merge_asof(
        df_m5,
        df_h4_merge,
        left_on="timestamp",
        right_on="close_time",
        direction="backward"
    )
    
    # Convert timestamps to London Time zone
    df_merged["time"] = pd.to_datetime(df_merged["timestamp"], unit='ms').dt.tz_localize('UTC').dt.tz_convert('Europe/London')
    df_merged["date_str"] = df_merged["time"].dt.strftime('%Y-%m-%d')
    df_merged["hour"] = df_merged["time"].dt.hour
    df_merged["minute"] = df_merged["time"].dt.minute
    
    n = len(df_merged)
    times = df_merged["time"].values
    date_strs = df_merged["date_str"].values
    hours = df_merged["hour"].values
    minutes = df_merged["minute"].values
    closes = df_merged["close"].values
    highs = df_merged["high"].values
    lows = df_merged["low"].values
    ema50s = df_merged["ema50"].values
    ema200s = df_merged["ema200"].values
    
    # Simulation state
    balance = 1000.0
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    in_position = False
    direction = 0
    entry_price = 0.0
    sl_price = 0.0
    tp_price = 0.0
    entry_time = None
    lot_size = 0.0
    
    trades = []
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    # Track daily structures
    pre_london_highs = {}
    pre_london_lows = {}
    
    # Group by date to pre-calculate the pre-London consolidation range (07:00 AM - 08:00 AM London Time)
    log("Pre-calculating London session structure ranges...")
    for date_gp, group in df_merged.groupby('date_str'):
        pre_lon = group[(group['hour'] == 7)] # 07:00 to 07:55
        if len(pre_lon) >= 5:
            pre_london_highs[date_gp] = pre_lon['high'].max()
            pre_london_lows[date_gp] = pre_lon['low'].min()
            
    log(f"Pre-calculated {len(pre_london_highs)} London session structures.")
    
    current_date = None
    trade_taken_today = False
    
    for i in range(1, n):
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        if equity <= 50.0:
            equity = 0.0
            break
            
        t_val = times[i]
        date_val = date_strs[i]
        hour_val = hours[i]
        min_val = minutes[i]
        close_val = closes[i]
        high_val = highs[i]
        low_val = lows[i]
        
        # Position monitoring
        if in_position:
            exited = False
            exit_price = 0.0
            pnl = 0.0
            
            if direction == 1: # LONG
                if low_val <= sl_price and high_val >= tp_price:
                    exit_price = sl_price
                    exited = True
                elif low_val <= sl_price:
                    exit_price = sl_price
                    exited = True
                elif high_val >= tp_price:
                    exit_price = tp_price
                    exited = True
                if exited:
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
            else: # SHORT
                if high_val >= sl_price and low_val <= tp_price:
                    exit_price = sl_price
                    exited = True
                elif high_val >= sl_price:
                    exit_price = sl_price
                    exited = True
                elif low_val <= tp_price:
                    exit_price = tp_price
                    exited = True
                if exited:
                    pnl = (entry_price - exit_price) * lot_size * contract_scale
                    
            if exited:
                equity += pnl
                trades.append({
                    "strategy": "London Continuation",
                    "symbol": symbol,
                    "entry_time": entry_time,
                    "exit_time": t_val,
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2)
                })
                in_position = False
                
        # Manage day rollover
        if date_val != current_date:
            current_date = date_val
            trade_taken_today = False
            
        # London Session Window Check (08:00 AM to 09:30 AM London time)
        # Look for breakout triggers inside this session open window
        is_london_open_window = (hour_val == 8) or (hour_val == 9 and min_val <= 30)
        
        if is_london_open_window and not trade_taken_today and not in_position:
            p_high = pre_london_highs.get(date_val)
            p_low = pre_london_lows.get(date_val)
            
            if p_high is not None and p_low is not None:
                ema_f = ema50s[i-1]
                ema_s = ema200s[i-1]
                prev_close = closes[i-1]
                
                # Check Daily Trend Bias
                if not np.isnan(ema_f) and not np.isnan(ema_s):
                    bias = 1 if ema_f > ema_s else -1
                    
                    if bias == 1: # Bullish Daily Bias -> Look for Bullish Break of Structure
                        if prev_close > p_high:
                            # Enter LONG
                            in_position = True
                            direction = 1
                            entry_price = close_val
                            entry_time = t_val
                            trade_taken_today = True
                            
                            sl_price = p_low
                            sl_dist = entry_price - sl_price
                            
                            # Buffer minimum risk to avoid extreme sizing
                            min_risk = entry_price * 0.001
                            if sl_dist < min_risk:
                                sl_dist = min_risk
                                sl_price = entry_price - sl_dist
                                
                            tp_price = entry_price + 2.0 * sl_dist # 1:2 R:R Ratio
                            
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                            
                    elif bias == -1: # Bearish Daily Bias -> Look for Bearish Break of Structure
                        if prev_close < p_low:
                            # Enter SHORT
                            in_position = True
                            direction = -1
                            entry_price = close_val
                            entry_time = t_val
                            trade_taken_today = True
                            
                            sl_price = p_high
                            sl_dist = sl_price - entry_price
                            
                            min_risk = entry_price * 0.001
                            if sl_dist < min_risk:
                                sl_dist = min_risk
                                sl_price = entry_price + sl_dist
                                
                            tp_price = entry_price - 2.0 * sl_dist
                            
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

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
        
    return {
        "Strategy": "London Continuation (M5)",
        "Symbol": symbol,
        "Trades": total_trades,
        "Win Rate %": round(win_rate, 2),
        "Net Profit $": round(net_profit, 2),
        "Return %": round(return_pct, 2),
        "Profit Factor": round(profit_factor, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Max Drawdown %": round(max_drawdown, 2)
    }, trades

# =============================================================================
# MAIN ORCHESTRATION
# =============================================================================
def run_all_tests():
    log("Starting backtesting for both new popular trading strategies...")
    
    summary_results = []
    all_trades = []
    
    for symbol in ["XAUUSD", "BTCUSD"]:
        # Run Strategy 1
        res_fib, trades_fib = run_fibonacci_backtest(symbol)
        if res_fib:
            summary_results.append(res_fib)
            all_trades.extend(trades_fib)
            
        # Run Strategy 2
        res_lon, trades_lon = run_london_continuation_backtest(symbol)
        if res_lon:
            summary_results.append(res_lon)
            all_trades.extend(trades_lon)
            
    # Write summary to Excel sheet
    df_excel = pd.DataFrame(summary_results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "Strategy Comparison Results"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1B4F72", end_color="1B4F72", fill_type="solid") # Ocean Dark Blue Theme
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    border_side = Side(border_style="thin", color="D9D9D9")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    for col in range(1, 10):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        
    ws.row_dimensions[1].height = 28
    
    # Alternating fills based on strategy to distinguish them
    fib_fill = PatternFill(start_color="EAF2F8", end_color="EAF2F8", fill_type="solid") # Soft blue-gray
    lon_fill = PatternFill(start_color="F5EEF8", end_color="F5EEF8", fill_type="solid") # Soft purple-gray
    
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 24
        strat_val = str(ws.cell(row=r, column=1).value)
        row_fill = fib_fill if "Fibonacci" in strat_val else lon_fill
        
        for c in range(1, 10):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            if c in (1, 2):
                cell.alignment = left_align
                if c == 1:
                    cell.font = bold_font
            elif c == 3:
                cell.alignment = center_align
                cell.number_format = "#,##0"
            elif c in (4, 6, 9):
                cell.alignment = right_align
                cell.number_format = "0.00"
            elif c == 5:
                cell.alignment = right_align
                cell.number_format = "$#,##0.00"
                cell.font = bold_font
            elif c in (7, 8):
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

if __name__ == "__main__":
    run_all_tests()
