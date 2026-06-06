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

DATA_DIR = r"PATHS["historical_data"]"
WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"

def log(msg):
    print(f"[NY-RANGE-TEST] {msg}")

def calculate_atr(df, period=14):
    df = df.copy()
    close = df["close"]
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/period, min_periods=period).mean().bfill()
    return df

def run_ny_range_backtest(symbol):
    log(f"Starting Mechanical 4-Hour NY Range backtest for {symbol}...")
    
    # 1. Load M5 CSV file
    sym_lower = symbol.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-m5-*.csv"))
    if not files:
        log(f"ERROR: Missing M5 CSV file for {symbol}!")
        return None
        
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    # 2. Timezone conversion and calculations
    # Convert epoch milliseconds to datetime in New York time
    df['time'] = pd.to_datetime(df['timestamp'], unit='ms').dt.tz_localize('UTC').dt.tz_convert('America/New_York')
    df['date_str'] = df['time'].dt.strftime('%Y-%m-%d')
    df['hour'] = df['time'].dt.hour
    df['minute'] = df['time'].dt.minute
    
    # Compute ATR on M5 for capping excessive SL
    df = calculate_atr(df)
    
    n = len(df)
    times = df["time"].values
    date_strs = df["date_str"].values
    hours = df["hour"].values
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    atrs = df["atr"].values
    
    # Simulation state variables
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
    
    # Range tracking per day
    daily_ranges = {} # date_str -> {'high': H, 'low': L}
    
    # Breakout state tracking
    current_date = None
    r_high = None
    r_low = None
    breakout_active = False
    breakout_dir = 0 # 1: upside, -1: downside
    breakout_extreme = 0.0
    trade_taken_today = False
    
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    # First pass: calculate daily ranges (8:00 AM to 12:00 PM NY time)
    # The NY session 4-hour morning bracket: hour in [8, 9, 10, 11]
    log("Pre-calculating daily New York morning ranges...")
    for date_gp, group in df.groupby('date_str'):
        ny_morning = group[(group['hour'] >= 8) & (group['hour'] < 12)]
        if len(ny_morning) >= 12: # At least 1 hour of M5 bars present
            daily_ranges[date_gp] = {
                'high': ny_morning['high'].max(),
                'low': ny_morning['low'].min()
            }
            
    log(f"Pre-calculated {len(daily_ranges)} daily ranges.")
    
    # Main simulation loop
    for i in range(1, n):
        # Update peak equity and max drawdown
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        # Blown account check
        if equity <= 50.0:
            log(f"MARGIN CALL / BLOWN ACCOUNT for {symbol} NY Range Strategy!")
            equity = 0.0
            break
            
        t_val = times[i]
        date_val = date_strs[i]
        hour_val = hours[i]
        close_val = closes[i]
        high_val = highs[i]
        low_val = lows[i]
        atr_val = atrs[i]
        
        # Check active position exits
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
                    
            elif direction == -1: # SHORT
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
                    "entry_time": entry_time,
                    "exit_time": t_val,
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2),
                    "drawdown": round((equity - peak_equity) / peak_equity * 100, 2)
                })
                in_position = False
                
        # Manage range and breakout states
        # Reset range state on a new day
        if date_val != current_date:
            current_date = date_val
            breakout_active = False
            breakout_dir = 0
            trade_taken_today = False
            r_info = daily_ranges.get(current_date)
            if r_info:
                r_high = r_info['high']
                r_low = r_info['low']
            else:
                r_high = None
                r_low = None
                
        # Only scan for breakouts after the 12:00 PM range close
        if r_high is not None and r_low is not None and hour_val >= 12 and not trade_taken_today:
            # We check the PREVIOUS close to avoid lookahead when detecting initial breakout
            prev_close = closes[i-1]
            
            if not breakout_active:
                # Breakout trigger (close completely outside range)
                if prev_close > r_high:
                    breakout_active = True
                    breakout_dir = 1
                    breakout_extreme = max(high_val, highs[i-1])
                elif prev_close < r_low:
                    breakout_active = True
                    breakout_dir = -1
                    breakout_extreme = min(low_val, lows[i-1])
            else:
                # Inside a breakout, we track the extreme high/low
                if breakout_dir == 1:
                    breakout_extreme = max(breakout_extreme, high_val)
                    # Look for rejection (close back inside range)
                    if prev_close <= r_high:
                        breakout_active = False
                        trade_taken_today = True # One trade setup per day limit
                        
                        if not in_position:
                            # Enter SHORT
                            in_position = True
                            direction = -1
                            entry_price = close_val # Enter at open of current bar
                            entry_time = t_val
                            
                            # SL is the extreme of the breakout move
                            sl_price = breakout_extreme
                            sl_dist = sl_price - entry_price
                            
                            # Safeguards: check minimum SL to avoid division by zero / extreme size
                            min_sl = 0.50 if symbol == "XAUUSD" else 50.0
                            if sl_dist < min_sl:
                                sl_dist = min_sl
                                sl_price = entry_price + sl_dist
                                
                            # If SL is excessively large, cap it at 4.0x ATR
                            max_sl = 4.0 * atr_val
                            if sl_dist > max_sl:
                                sl_dist = max_sl
                                sl_price = entry_price + sl_dist
                                
                            tp_price = entry_price - 2.0 * sl_dist
                            
                            # Position sizing: 2.5% equity risk
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                            
                            # Bound lot sizes between 0.01 and 0.10 for risk consistency
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                            
                elif breakout_dir == -1:
                    breakout_extreme = min(breakout_extreme, low_val)
                    # Look for rejection (close back inside range)
                    if prev_close >= r_low:
                        breakout_active = False
                        trade_taken_today = True
                        
                        if not in_position:
                            # Enter LONG
                            in_position = True
                            direction = 1
                            entry_price = close_val
                            entry_time = t_val
                            
                            sl_price = breakout_extreme
                            sl_dist = entry_price - sl_price
                            
                            min_sl = 0.50 if symbol == "XAUUSD" else 50.0
                            if sl_dist < min_sl:
                                sl_dist = min_sl
                                sl_price = entry_price - sl_dist
                                
                            max_sl = 4.0 * atr_val
                            if sl_dist > max_sl:
                                sl_dist = max_sl
                                sl_price = entry_price - sl_dist
                                
                            tp_price = entry_price + 2.0 * sl_dist
                            
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                            
    # Finalize stats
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
        df_trades = pd.DataFrame()
        
    stats = {
        "Symbol": symbol,
        "Trades": total_trades,
        "Win Rate %": round(win_rate, 2),
        "Net Profit $": round(net_profit, 2),
        "Return %": round(return_pct, 2),
        "Profit Factor": round(profit_factor, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Max Drawdown %": round(max_drawdown, 2)
    }
    
    log(f"Backtest Completed for {symbol}. Results: {stats}")
    return stats, trades

def run_both_pairs():
    results = []
    for sym in ["XAUUSD", "BTCUSD"]:
        res, trades_list = run_ny_range_backtest(sym)
        if res:
            results.append(res)
            
            # Save trades list csv
            df_trades = pd.DataFrame(trades_list)
            output_csv = os.path.join(WORKSPACE_DIR, f"{sym}_NY_Range_Backtest_Trades.csv")
            df_trades.to_csv(output_csv, index=False)
            log(f"Saved trades log -> {output_csv}")
            
    # Write summary to Excel sheet
    output_excel = os.path.join(WORKSPACE_DIR, "NY_4H_Session_Range_Backtest.xlsx")
    df_excel = pd.DataFrame(results)
    df_excel.to_excel(output_excel, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(output_excel)
    ws = wb.active
    ws.title = "NY Session 4H Range Results"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="36648B", end_color="36648B", fill_type="solid") # Slate Blue
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    border_side = Side(border_style="thin", color="D9D9D9")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    for col in range(1, 9):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        
    ws.row_dimensions[1].height = 28
    
    row_fill = PatternFill(start_color="F4F8FA", end_color="F4F8FA", fill_type="solid") # Soft Light Blue
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 24
        for c in range(1, 9):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            if c == 1:
                cell.alignment = left_align
                cell.font = bold_font
            elif c == 2:
                cell.alignment = center_align
                cell.number_format = "#,##0"
            elif c in (3, 5, 8):
                cell.alignment = right_align
                cell.number_format = "0.00"
            elif c == 4:
                cell.alignment = right_align
                cell.number_format = "$#,##0.00"
                cell.font = bold_font
            elif c in (6, 7):
                cell.alignment = right_align
                cell.number_format = "0.00"
                
    for col in ws.columns:
        max_len = 0
        for cell in col:
            val = str(cell.value or "")
            max_len = max(max_len, len(val))
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    wb.save(output_excel)
    log(f"Successfully generated styled Excel report -> {output_excel}")

if __name__ == "__main__":
    run_both_pairs()
