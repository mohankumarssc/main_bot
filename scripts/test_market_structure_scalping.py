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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "Market_Structure_Scalping_Backtest.xlsx")

def log(msg):
    print(f"[MSS-BACKTESTER] {msg}")

def calculate_atr(df, period=14):
    df = df.copy()
    close = df["close"]
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/period, min_periods=period).mean().bfill()
    return df

# =============================================================================
# H1 TREND CALCULATION (Copied from optimized PPA Strategy)
# =============================================================================
def calculate_h1_trend(symbol):
    sym_lower = symbol.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h1-*.csv"))
    if not files:
        return None
    df = pd.read_csv(files[0])
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    n = len(df)
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    
    w = 5
    candidate_highs = []
    candidate_lows = []
    unvalidated_lows = []
    unvalidated_highs = []
    
    trend = 1
    last_valid_low = None
    last_valid_high = None
    last_reversal_index = 2 * w + 1
    
    trend_series = np.ones(n)
    
    for t in range(2 * w + 1, n):
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        
        # Swing confirmation at t-w
        swing_idx = t - w
        
        # Check Swing High
        is_sh = True
        for k in range(1, w + 1):
            if highs[swing_idx] < highs[swing_idx - k] or highs[swing_idx] < highs[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            candidate_highs.append({'index': swing_idx, 'price': highs[swing_idx]})
            if candidate_lows:
                target_low = min([cl['price'] for cl in candidate_lows])
                unvalidated_highs.append({'index': swing_idx, 'price': highs[swing_idx], 'target_low': target_low})
                
        # Check Swing Low
        is_sl = True
        for k in range(1, w + 1):
            if lows[swing_idx] > lows[swing_idx - k] or lows[swing_idx] > lows[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            candidate_lows.append({'index': swing_idx, 'price': lows[swing_idx]})
            if candidate_highs:
                target_high = max([ch['price'] for ch in candidate_highs])
                unvalidated_lows.append({'index': swing_idx, 'price': lows[swing_idx], 'target_high': target_high})
                
        # Validate candidate structures
        still_ul = []
        for cl in unvalidated_lows:
            if close_t > cl['target_high']:
                last_valid_low = cl
            else:
                still_ul.append(cl)
        unvalidated_lows = still_ul
        
        still_uh = []
        for ch in unvalidated_highs:
            if close_t < ch['target_low']:
                last_valid_high = ch
            else:
                still_uh.append(ch)
        unvalidated_highs = still_uh
        
        # Trend Reversals
        if trend == 1 and last_valid_low is not None:
            if close_t < last_valid_low['price']:
                trend = -1
                recent_highs = [ch for ch in candidate_highs if ch['index'] >= last_reversal_index]
                if recent_highs:
                    last_valid_high = max(recent_highs, key=lambda x: x['price'])
                else:
                    last_valid_high = candidate_highs[-1] if candidate_highs else None
                last_reversal_index = t
                
        elif trend == -1 and last_valid_high is not None:
            if close_t > last_valid_high['price']:
                trend = 1
                recent_lows = [cl for cl in candidate_lows if cl['index'] >= last_reversal_index]
                if recent_lows:
                    last_valid_low = min(recent_lows, key=lambda x: x['price'])
                else:
                    last_valid_low = candidate_lows[-1] if candidate_lows else None
                last_reversal_index = t
                
        trend_series[t] = trend
        
    df["h1_trend"] = trend_series
    df["h1_close_time"] = df["timestamp"] + 1 * 3600 * 1000 # H1 close time is start + 1 hour
    return df[["h1_close_time", "h1_trend"]]

# =============================================================================
# STRATEGY BACKTEST (M5)
# =============================================================================
def run_mss_backtest(symbol):
    log(f"Starting Market Structure Scalping Backtest for {symbol}...")
    
    # Load trend from H1
    h1_trend_df = calculate_h1_trend(symbol)
    if h1_trend_df is None:
        log(f"ERROR: Could not compute H1 trend for {symbol}!")
        return None
        
    # Load M5 CSV file
    sym_lower = symbol.lower()
    files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-m5-*.csv"))
    if not files:
        log(f"ERROR: Missing M5 CSV file for {symbol}!")
        return None
        
    df_m5 = pd.read_csv(files[0])
    df_m5.columns = [c.strip().lower() for c in df_m5.columns]
    df_m5 = df_m5.sort_values("timestamp").reset_index(drop=True)
    df_m5 = calculate_atr(df_m5)
    
    # Merge H1 trend onto M5 timeline
    h1_trend_df = h1_trend_df.sort_values("h1_close_time")
    df_merged = pd.merge_asof(
        df_m5,
        h1_trend_df,
        left_on="timestamp",
        right_on="h1_close_time",
        direction="backward"
    )
    
    n = len(df_merged)
    times = pd.to_datetime(df_merged["timestamp"], unit='ms')
    closes = df_merged["close"].values
    highs = df_merged["high"].values
    lows = df_merged["low"].values
    opens = df_merged["open"].values
    atrs = df_merged["atr"].values
    trends = df_merged["h1_trend"].fillna(1).values # Default to uptrend if NaN
    
    w = 3 # M5 Swing lookback window
    
    last_swing_high = None
    last_swing_low = None
    
    # Retest states
    retest_state = 0 # 1: retest buy, -1: retest sell
    retest_level = 0.0
    retest_bars_count = 0
    max_retest_bars = 20
    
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
        open_t = opens[t]
        atr_t = atrs[t]
        time_t = times[t]
        trend_t = trends[t]
        
        # 1. Manage active position exits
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
            else: # SHORT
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
                
        # 2. Swing High/Low confirmation on M5 at t-w
        swing_idx = t - w
        
        # Swing High
        is_sh = True
        for k in range(1, w + 1):
            if highs[swing_idx] < highs[swing_idx - k] or highs[swing_idx] < highs[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            last_swing_high = highs[swing_idx]
            
        # Swing Low
        is_sl = True
        for k in range(1, w + 1):
            if lows[swing_idx] > lows[swing_idx - k] or lows[swing_idx] > lows[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            last_swing_low = lows[swing_idx]
            
        # 3. Retest setup invalidation check
        if retest_state != 0:
            retest_bars_count += 1
            if retest_bars_count > max_retest_bars:
                retest_state = 0 # Timeout
                
            # If price moves too far against the setup, invalidate it
            if retest_state == 1 and last_swing_low is not None and close_t < last_swing_low:
                retest_state = 0
            elif retest_state == -1 and last_swing_high is not None and close_t > last_swing_high:
                retest_state = 0
                
        # 4. Break of Structure (BOS) Trigger
        prev_close = closes[t-1]
        
        # Bullish BOS (in Uptrend): close breaks above previous swing high
        if trend_t == 1 and last_swing_high is not None and retest_state == 0 and not in_position:
            if prev_close > last_swing_high:
                retest_state = 1
                retest_level = last_swing_high
                retest_bars_count = 0
                
        # Bearish BOS (in Downtrend): close breaks below previous swing low
        elif trend_t == -1 and last_swing_low is not None and retest_state == 0 and not in_position:
            if prev_close < last_swing_low:
                retest_state = -1
                retest_level = last_swing_low
                retest_bars_count = 0
                
        # 5. Retest and Candlestick Confirmation
        if retest_state != 0 and not in_position:
            if retest_state == 1: # Buying pullback
                # Retest check: price touches the broken swing high level
                if low_t <= retest_level:
                    # Candlestick Confirmation:
                    # A: Long lower wick candle (wick is >= 50% of the entire bar range)
                    wick_size = min(open_t, close_t) - low_t
                    bar_range = high_t - low_t
                    is_long_wick = (wick_size / (bar_range + 1e-9)) >= 0.50
                    
                    # B: Bullish Engulfing
                    is_bullish_engulfing = (close_t > open_t) and (closes[t-1] < opens[t-1]) and ((close_t - open_t) > (opens[t-1] - closes[t-1]))
                    
                    if is_long_wick or is_bullish_engulfing:
                        # Enter LONG
                        in_position = True
                        direction = 1
                        entry_price = close_t # Enter on close
                        entry_time = time_t
                        retest_state = 0 # reset
                        
                        sl_price = low_t
                        sl_dist = entry_price - sl_price
                        
                        # Minimum SL buffer
                        min_sl = 0.50 if symbol == "XAUUSD" else 50.0
                        if sl_dist < min_sl:
                            sl_dist = min_sl
                            sl_price = entry_price - sl_dist
                            
                        tp_price = entry_price + 2.0 * sl_dist # Strict 1:2 Target
                        
                        risk_amount = equity * 0.025
                        lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                        lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                        
            elif retest_state == -1: # Selling pullback
                if high_t >= retest_level:
                    # Bearish candlestick confirmation:
                    # A: Long upper wick candle
                    wick_size = high_t - max(open_t, close_t)
                    bar_range = high_t - low_t
                    is_long_wick = (wick_size / (bar_range + 1e-9)) >= 0.50
                    
                    # B: Bearish Engulfing
                    is_bearish_engulfing = (close_t < open_t) and (closes[t-1] > opens[t-1]) and ((open_t - close_t) > (closes[t-1] - opens[t-1]))
                    
                    if is_long_wick or is_bearish_engulfing:
                        # Enter SHORT
                        in_position = True
                        direction = -1
                        entry_price = close_t
                        entry_time = time_t
                        retest_state = 0
                        
                        sl_price = high_t
                        sl_dist = sl_price - entry_price
                        
                        min_sl = 0.50 if symbol == "XAUUSD" else 50.0
                        if sl_dist < min_sl:
                            sl_dist = min_sl
                            sl_price = entry_price + sl_dist
                            
                        tp_price = entry_price - 2.0 * sl_dist
                        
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
        res, trades_list = run_mss_backtest(sym)
        if res:
            results.append(res)
            
            # Save trades list csv
            df_trades = pd.DataFrame(trades_list)
            output_csv = os.path.join(WORKSPACE_DIR, f"{sym}_MSS_Backtest_Trades.csv")
            df_trades.to_csv(output_csv, index=False)
            log(f"Saved trades log -> {output_csv}")
            
    # Write summary to Excel sheet
    df_excel = pd.DataFrame(results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "Market Structure Scalping"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="196F3D", end_color="196F3D", fill_type="solid") # Forest Green Theme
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
    
    row_fill = PatternFill(start_color="EAF2F8", end_color="EAF2F8", fill_type="solid") # Soft Light Green-Gray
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
