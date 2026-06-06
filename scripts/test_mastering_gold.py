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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "Mastering_Gold_Backtest.xlsx")

def log(msg):
    print(f"[GOLD-STRAT] {msg}")

def calculate_atr(df, period=14):
    df = df.copy()
    close = df["close"]
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/period, min_periods=period).mean().bfill()
    return df

def run_gold_strategy_backtest(symbol, timeframe):
    log(f"Running Mastering Gold strategy for {symbol} on {timeframe}...")
    
    sym_lower = symbol.lower()
    tf_lower = timeframe.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-{tf_lower}-*.csv"))
    if not files:
        log(f"ERROR: Missing CSV file for {symbol} on {timeframe}!")
        return None
        
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.sort_values("timestamp").reset_index(drop=True)
    df = calculate_atr(df)
    
    n = len(df)
    times = pd.to_datetime(df["timestamp"], unit='ms')
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    opens = df["open"].values
    atrs = df["atr"].values
    
    # Swing parameter
    w = 5 if timeframe == "H1" else 12 # 5 hours on H1; 1 hour on M5
    
    candidate_highs = []
    candidate_lows = []
    
    # Setup tracking
    active_setup = None # dict
    
    # Simulation state
    balance = 1000.0
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    in_position = False
    entry_price = 0.0
    sl_price = 0.0
    tp1_price = 0.0
    tp2_price = 0.0
    entry_time = None
    lot_size = 0.0
    position_state = 0 # 1: full, 2: partial profit taken (30% closed)
    
    trades = []
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    for t in range(2 * w + 1, n):
        # Update peak equity and max drawdown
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
        atr_t = atrs[t]
        
        # 1. Manage active position exits
        if in_position:
            exited = False
            exit_price = 0.0
            pnl = 0.0
            
            if position_state == 1:
                # Check Stop Loss
                if low_t <= sl_price:
                    exit_price = sl_price
                    exited = True
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
                # Check TP1 (close 30%, move SL to breakeven)
                elif high_t >= tp1_price:
                    pnl_partial = (tp1_price - entry_price) * (0.30 * lot_size) * contract_scale
                    equity += pnl_partial
                    sl_price = entry_price # Move SL to breakeven
                    position_state = 2
                    
            elif position_state == 2:
                # Check Breakeven Stop Loss
                if low_t <= sl_price:
                    exit_price = sl_price
                    exited = True
                    # 70% position closed at breakeven
                    pnl = 0.0
                # Check TP2
                elif high_t >= tp2_price:
                    exit_price = tp2_price
                    exited = True
                    pnl = (exit_price - entry_price) * (0.70 * lot_size) * contract_scale
                    
            if exited:
                equity += pnl
                trades.append({
                    "strategy": f"Mastering Gold ({timeframe})",
                    "symbol": symbol,
                    "entry_time": entry_time,
                    "exit_time": time_t,
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl + (pnl_partial if 'pnl_partial' in locals() and position_state == 2 else 0.0), 2),
                    "equity": round(equity, 2)
                })
                in_position = False
                active_setup = None
                if 'pnl_partial' in locals():
                    del pnl_partial
                    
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
            
            # Formulate Buy Setup (Long Only strategy)
            # Find the most recent confirmed swing low
            if candidate_lows and not in_position:
                s_low = candidate_lows[-1]
                s_high = highs[swing_idx]
                
                swing_range = s_high - s_low['price']
                if swing_range > 0:
                    fib_50 = s_low['price'] + 0.50 * swing_range
                    
                    # Scan for Bullish Fair Value Gaps (FVG) formed during this impulse move
                    # Look between swing_low_index and swing_high_index
                    best_fvg = None
                    for j in range(s_low['index'] + 2, swing_idx + 1):
                        # Bullish FVG check
                        if highs[j-2] < lows[j] and closes[j-1] > opens[j-1]:
                            fvg_top = lows[j]
                            # FVG must align with "Discount" (below 50% fib level) and above swing low
                            if fvg_top <= fib_50 and fvg_top > s_low['price']:
                                # We prefer the highest discount FVG
                                if best_fvg is None or fvg_top > best_fvg['fvg_top']:
                                    best_fvg = {
                                        'fvg_top': fvg_top,
                                        'fvg_bottom': highs[j-2]
                                    }
                                    
                    if best_fvg is not None:
                        # Preceding resistance is the swing high confirmed before the current swing low
                        prev_highs = [ch for ch in candidate_highs if ch['index'] < s_low['index']]
                        tp2 = prev_highs[-1]['price'] if prev_highs else (s_high + 1.0 * swing_range)
                        
                        # In case preceding resistance is lower than TP1, make TP2 a standard expansion
                        if tp2 <= s_high:
                            tp2 = s_high + 0.50 * swing_range
                            
                        active_setup = {
                            'entry': best_fvg['fvg_top'],
                            'sl': s_low['price'] - 0.1 * atr_t,
                            'tp1': s_high,
                            'tp2': tp2,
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
            # A new swing low invalidates the old setup
            if active_setup is not None and not in_position:
                active_setup = None
                
        # 3. Trigger active setup
        if active_setup is not None and not in_position:
            # Entry condition: price drops to tap the FVG top (which is below Fib 50%)
            if low_t <= active_setup['entry'] and close_t >= active_setup['sl']:
                in_position = True
                position_state = 1
                entry_price = active_setup['entry']
                sl_price = active_setup['sl']
                tp1_price = active_setup['tp1']
                tp2_price = active_setup['tp2']
                entry_time = time_t
                
                risk = entry_price - sl_price
                risk_amount = equity * 0.025
                lot_size = risk_amount / (risk * contract_scale + 1e-9)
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
        
    return {
        "Strategy": f"Mastering Gold ({timeframe})",
        "Symbol": symbol,
        "Trades": total_trades,
        "Win Rate %": round(win_rate, 2),
        "Net Profit $": round(net_profit, 2),
        "Return %": round(return_pct, 2),
        "Profit Factor": round(profit_factor, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Max Drawdown %": round(max_drawdown, 2)
    }, trades

def run_all_tests():
    log("Initializing Mastering Gold Strategy Backtests...")
    
    summary_results = []
    
    for symbol in ["XAUUSD", "BTCUSD"]:
        for tf in ["M5", "H1"]:
            res, trades = run_gold_strategy_backtest(symbol, tf)
            if res:
                summary_results.append(res)
                
                # Save trades log csv
                df_trades = pd.DataFrame(trades)
                output_csv = os.path.join(WORKSPACE_DIR, f"{symbol}_Gold_Strategy_{tf}_Trades.csv")
                df_trades.to_csv(output_csv, index=False)
                log(f"Saved trades log -> {output_csv}")
                
    # Write summary to Excel sheet
    df_excel = pd.DataFrame(summary_results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "Mastering Gold Results"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="B8860B", end_color="B8860B", fill_type="solid") # Dark Goldenrod Theme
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
    
    row_fill = PatternFill(start_color="FFFDF0", end_color="FFFDF0", fill_type="solid") # Soft Gold-Yellow
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 24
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
