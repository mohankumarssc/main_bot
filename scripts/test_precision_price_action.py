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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "Precision_Price_Action_Backtest.xlsx")

def log(msg):
    print(f"[PPA-BACKTESTER] {msg}")

def calculate_atr(df, period=14):
    df = df.copy()
    close = df["close"]
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/period, min_periods=period).mean().bfill()
    return df

def run_ppa_backtest(symbol):
    log(f"Starting Precision Price Action Backtest for {symbol} on H1...")
    
    # 1. Load H1 CSV file
    sym_lower = symbol.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h1-*.csv"))
    if not files:
        log(f"ERROR: Missing H1 CSV file for {symbol}!")
        return None
        
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.sort_values("timestamp").reset_index(drop=True)
    df = calculate_atr(df)
    
    n = len(df)
    times = pd.to_datetime(df["timestamp"], unit='ms', errors='coerce')
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    opens = df["open"].values
    atrs = df["atr"].values
    
    # Swing parameter
    w = 5
    
    # Structure tracking
    candidate_highs = [] # All confirmed swing highs
    candidate_lows = []  # All confirmed swing lows
    
    unvalidated_lows = []  # Active lows waiting for a high to break
    unvalidated_highs = [] # Active highs waiting for a low to break
    
    trend = 1 # 1: Uptrend, -1: Downtrend (start in Uptrend as default)
    last_valid_low = None
    last_valid_high = None
    last_reversal_index = 2 * w + 1
    
    # Zone tracking
    demand_zones = [] # list of dicts: {'zone_high', 'zone_low', 'origin_high', 'atr'}
    supply_zones = []  # list of dicts: {'zone_high', 'zone_low', 'origin_low', 'atr'}
    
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
    
    # Core loop
    for t in range(2 * w + 1, n):
        # Update peak equity and max drawdown
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        if equity <= 50.0:
            log(f"MARGIN CALL / BLOWN ACCOUNT for {symbol} PPA Strategy!")
            equity = 0.0
            break
            
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        open_t = opens[t]
        atr_t = atrs[t]
        time_t = times[t]
        
        # --- POSITION MONITORING ---
        if in_position:
            exited = False
            exit_price = 0.0
            pnl = 0.0
            
            if direction == 1: # LONG
                if low_t <= sl_price and high_t >= tp_price:
                    exit_price = sl_price
                    exited = True
                elif low_t <= sl_price:
                    exit_price = sl_price
                    exited = True
                elif high_t >= tp_price:
                    exit_price = tp_price
                    exited = True
                    
                if exited:
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
                    
            elif direction == -1: # SHORT
                if high_t >= sl_price and low_t <= tp_price:
                    exit_price = sl_price
                    exited = True
                elif high_t >= sl_price:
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
                    "entry_time": entry_time,
                    "exit_time": time_t,
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2),
                    "drawdown": round((equity - peak_equity) / peak_equity * 100, 2)
                })
                in_position = False
                
        # --- SWING DETECTION (at t-w) ---
        swing_idx = t - w
        
        # Check Swing High
        is_sh = True
        for k in range(1, w + 1):
            if highs[swing_idx] < highs[swing_idx - k] or highs[swing_idx] < highs[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            ch_item = {
                'index': swing_idx,
                'price': highs[swing_idx]
            }
            candidate_highs.append(ch_item)
            # Find the minimum swing low that occurred before swing_idx to validate against
            if candidate_lows:
                target_low = min([cl['price'] for cl in candidate_lows])
                unvalidated_highs.append({
                    'index': swing_idx,
                    'price': highs[swing_idx],
                    'target_low': target_low
                })
            
        # Check Swing Low
        is_sl = True
        for k in range(1, w + 1):
            if lows[swing_idx] > lows[swing_idx - k] or lows[swing_idx] > lows[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            cl_item = {
                'index': swing_idx,
                'price': lows[swing_idx]
            }
            candidate_lows.append(cl_item)
            # Find the maximum swing high that occurred before swing_idx to validate against
            if candidate_highs:
                target_high = max([ch['price'] for ch in candidate_highs])
                unvalidated_lows.append({
                    'index': swing_idx,
                    'price': lows[swing_idx],
                    'target_high': target_high
                })
            
        # --- VALIDATE SWINGS O(1) ---
        # Validate candidate lows (price broke target_high)
        still_unvalidated_lows = []
        for cl in unvalidated_lows:
            if close_t > cl['target_high']:
                last_valid_low = cl
            else:
                still_unvalidated_lows.append(cl)
        unvalidated_lows = still_unvalidated_lows
        
        # Validate candidate highs (price broke target_low)
        still_unvalidated_highs = []
        for ch in unvalidated_highs:
            if close_t < ch['target_low']:
                last_valid_high = ch
            else:
                still_unvalidated_highs.append(ch)
        unvalidated_highs = still_unvalidated_highs
                        
        # --- TREND REVERSALS ---
        # Uptrend reverses to Downtrend when a valid low is broken (close_t < last_valid_low['price'])
        if trend == 1 and last_valid_low is not None:
            if close_t < last_valid_low['price']:
                trend = -1
                log(f"[{time_t}] Trend reversed to DOWNTREND (Broken Valid Low: {last_valid_low['price']:.2f})")
                # Structural Reset: Find the highest swing high formed during the preceding uptrend cycle
                recent_highs = [ch for ch in candidate_highs if ch['index'] >= last_reversal_index]
                if recent_highs:
                    last_valid_high = max(recent_highs, key=lambda x: x['price'])
                else:
                    last_valid_high = candidate_highs[-1] if candidate_highs else None
                last_reversal_index = t
                
        # Downtrend reverses to Uptrend when a valid high is broken (close_t > last_valid_high['price'])
        elif trend == -1 and last_valid_high is not None:
            if close_t > last_valid_high['price']:
                trend = 1
                log(f"[{time_t}] Trend reversed to UPTREND (Broken Valid High: {last_valid_high['price']:.2f})")
                # Structural Reset: Find the lowest swing low formed during the preceding downtrend cycle
                recent_lows = [cl for cl in candidate_lows if cl['index'] >= last_reversal_index]
                if recent_lows:
                    last_valid_low = min(recent_lows, key=lambda x: x['price'])
                else:
                    last_valid_low = candidate_lows[-1] if candidate_lows else None
                last_reversal_index = t
                
        # --- SUPPLY & DEMAND ZONE DETECTIONS ---
        # Sharp impulse check: close difference over last 2 bars > 2.0x ATR
        body_change = close_t - closes[t-1]
        
        if body_change > 2.0 * atr_t and closes[t-1] > opens[t-1] and close_t > open_t:
            # Bullish Impulse -> Demand Zone formed at base candle (t-2)
            base_idx = t - 2
            demand_zones.append({
                'zone_high': highs[base_idx],
                'zone_low': lows[base_idx],
                'origin_high': max(highs[t], highs[t-1]),
                'atr': atr_t,
                'active': True
            })
            
        elif -body_change > 2.0 * atr_t and closes[t-1] < opens[t-1] and close_t < open_t:
            # Bearish Impulse -> Supply Zone formed at base candle (t-2)
            base_idx = t - 2
            supply_zones.append({
                'zone_high': highs[base_idx],
                'zone_low': lows[base_idx],
                'origin_low': min(lows[t], lows[t-1]),
                'atr': atr_t,
                'active': True
            })
            
        # Invalidate zones if price breaks them completely
        for dz in demand_zones:
            if dz['active'] and close_t < dz['zone_low']:
                dz['active'] = False
        for sz in supply_zones:
            if sz['active'] and close_t > sz['zone_high']:
                sz['active'] = False
                
        # --- TRADE EXECUTION CHECKS ---
        if not in_position:
            if trend == 1: # UPTREND: buy from Demand Zones
                # Check active demand zones
                for dz in demand_zones:
                    if dz['active']:
                        # Price re-enters/retests demand zone
                        if low_t <= dz['zone_high'] and close_t >= dz['zone_low']:
                            entry = dz['zone_high']
                            sl = dz['zone_low'] - 0.1 * dz['atr']
                            tp = dz['origin_high']
                            
                            risk = entry - sl
                            reward = tp - entry
                            
                            if risk > 0:
                                rr = reward / risk
                                if rr >= 2.5: # Strict R:R Filter
                                    # Enter Long
                                    in_position = True
                                    direction = 1
                                    entry_price = entry
                                    sl_price = sl
                                    tp_price = tp
                                    entry_time = time_t
                                    dz['active'] = False # Consume zone
                                    
                                    # Position sizing: 2.5% equity risk
                                    risk_amount = equity * 0.025
                                    lot_size = risk_amount / (risk * contract_scale + 1e-9)
                                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                                    break
                                    
            elif trend == -1: # DOWNTREND: sell from Supply Zones
                # Check active supply zones
                for sz in supply_zones:
                    if sz['active']:
                        # Price re-enters/retests supply zone
                        if high_t >= sz['zone_low'] and close_t <= sz['zone_high']:
                            entry = sz['zone_low']
                            sl = sz['zone_high'] + 0.1 * sz['atr']
                            tp = sz['origin_low']
                            
                            risk = sl - entry
                            reward = entry - tp
                            
                            if risk > 0:
                                rr = reward / risk
                                if rr >= 2.5: # Strict R:R Filter
                                    # Enter Short
                                    in_position = True
                                    direction = -1
                                    entry_price = entry
                                    sl_price = sl
                                    tp_price = tp
                                    entry_time = time_t
                                    sz['active'] = False # Consume zone
                                    
                                    # Position sizing
                                    risk_amount = equity * 0.025
                                    lot_size = risk_amount / (risk * contract_scale + 1e-9)
                                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                                    break
                                    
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
        res, trades_list = run_ppa_backtest(sym)
        if res:
            results.append(res)
            
            # Save trades list csv
            df_trades = pd.DataFrame(trades_list)
            output_csv = os.path.join(WORKSPACE_DIR, f"{sym}_PPA_Backtest_Trades.csv")
            df_trades.to_csv(output_csv, index=False)
            log(f"Saved trades log -> {output_csv}")
            
    # Write summary to Excel sheet
    df_excel = pd.DataFrame(results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "Precision Price Action Results"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4A2E80", end_color="4A2E80", fill_type="solid") # Dark Purple Theme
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
    
    row_fill = PatternFill(start_color="F5F3FA", end_color="F5F3FA", fill_type="solid") # Soft Purple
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
        
    wb.save(OUTPUT_EXCEL)
    log(f"Successfully generated styled Excel report -> {OUTPUT_EXCEL}")

if __name__ == "__main__":
    run_both_pairs()
