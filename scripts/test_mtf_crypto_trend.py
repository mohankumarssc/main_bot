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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "MTF_Crypto_Trend_Backtest.xlsx")

def log(msg):
    print(f"[MTF-TREND] {msg}")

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
# DATA PREPARATION & MULTI-TIMEFRAME ALIGNMENT
# =============================================================================
def prepare_mtf_data(symbol):
    log(f"Preparing MTF data for {symbol}...")
    
    sym_lower = symbol.lower()
    
    # 1. Load H1 to construct Weekly and Daily trends
    files_h1 = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h1-*.csv"))
    files_h4 = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-h4-*.csv"))
    files_m15 = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-m15-*.csv"))
    
    if not files_h1 or not files_h4 or not files_m15:
        log(f"ERROR: Missing CSV files for {symbol}!")
        return None
        
    df_h1 = pd.read_csv(files_h1[0])
    df_h1.columns = [c.strip().lower() for c in df_h1.columns]
    df_h1 = df_h1.sort_values("timestamp").reset_index(drop=True)
    df_h1["time"] = pd.to_datetime(df_h1["timestamp"], unit='ms')
    
    # weekly trend: close vs EMA20
    df_h1_set = df_h1.set_index("time")
    df_1w = df_h1_set.resample("W").agg({"close": "last"}).dropna()
    df_1w["ema20"] = df_1w["close"].ewm(span=20, adjust=False).mean()
    df_1w["w_trend"] = np.where(df_1w["close"] > df_1w["ema20"], 1, -1)
    df_1w = df_1w.reset_index()
    # Weekly close time is Sunday 23:59 of that week
    df_1w["w_close_time"] = df_1w["time"] + pd.Timedelta(days=7)
    
    # daily trend: close vs EMA50
    df_1d = df_h1_set.resample("1D").agg({"close": "last"}).dropna()
    df_1d["ema50"] = df_1d["close"].ewm(span=50, adjust=False).mean()
    df_1d["d_trend"] = np.where(df_1d["close"] > df_1d["ema50"], 1, -1)
    df_1d = df_1d.reset_index()
    # Daily close time is midnight of the next day
    df_1d["d_close_time"] = df_1d["time"] + pd.Timedelta(days=1)
    
    # 2. Load H4 and calculate H4 trend (close vs EMA50)
    df_h4 = pd.read_csv(files_h4[0])
    df_h4.columns = [c.strip().lower() for c in df_h4.columns]
    df_h4 = df_h4.sort_values("timestamp").reset_index(drop=True)
    df_h4["ema50"] = df_h4["close"].ewm(span=50, adjust=False).mean()
    df_h4["h4_trend"] = np.where(df_h4["close"] > df_h4["ema50"], 1, -1)
    df_h4["h4_close_time"] = df_h4["timestamp"] + 4 * 3600 * 1000
    
    # 3. Calculate 1H swings (w=5)
    closes_h1 = df_h1["close"].values
    highs_h1 = df_h1["high"].values
    lows_h1 = df_h1["low"].values
    n_h1 = len(df_h1)
    
    w_h1 = 5
    swing_highs_h1 = np.zeros(n_h1)
    swing_lows_h1 = np.zeros(n_h1)
    
    for t in range(2 * w_h1 + 1, n_h1):
        swing_idx = t - w_h1
        # Swing High
        is_sh = True
        for k in range(1, w_h1 + 1):
            if highs_h1[swing_idx] < highs_h1[swing_idx - k] or highs_h1[swing_idx] < highs_h1[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            swing_highs_h1[t] = highs_h1[swing_idx]
            
        # Swing Low
        is_sl = True
        for k in range(1, w_h1 + 1):
            if lows_h1[swing_idx] > lows_h1[swing_idx - k] or lows_h1[swing_idx] > lows_h1[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            swing_lows_h1[t] = lows_h1[swing_idx]
            
    df_h1["h1_swing_high"] = swing_highs_h1
    df_h1["h1_swing_low"] = swing_lows_h1
    
    # Propagate last confirmed swing high/low forward
    last_sh = np.nan
    last_sl = np.nan
    sh_prop = []
    sl_prop = []
    for t in range(n_h1):
        if swing_highs_h1[t] > 0:
            last_sh = swing_highs_h1[t]
        if swing_lows_h1[t] > 0:
            last_sl = swing_lows_h1[t]
        sh_prop.append(last_sh)
        sl_prop.append(last_sl)
        
    df_h1["last_h1_swing_high"] = sh_prop
    df_h1["last_h1_swing_low"] = sl_prop
    df_h1["h1_close_time"] = df_h1["timestamp"] + 1 * 3600 * 1000
    
    # 4. Load M15 and merge everything onto it
    df_m15 = pd.read_csv(files_m15[0])
    df_m15.columns = [c.strip().lower() for c in df_m15.columns]
    df_m15 = df_m15.sort_values("timestamp").reset_index(drop=True)
    df_m15 = calculate_atr(df_m15)
    
    # Convert M15 timestamps to datetime to merge Weekly/Daily
    df_m15["time"] = pd.to_datetime(df_m15["timestamp"], unit='ms')
    
    # Weekly merge (direction='backward')
    df_1w_merge = df_1w[["w_close_time", "w_trend"]].sort_values("w_close_time")
    df_m15 = pd.merge_asof(df_m15, df_1w_merge, left_on="time", right_on="w_close_time", direction="backward")
    
    # Daily merge
    df_1d_merge = df_1d[["d_close_time", "d_trend"]].sort_values("d_close_time")
    df_m15 = pd.merge_asof(df_m15, df_1d_merge, left_on="time", right_on="d_close_time", direction="backward")
    
    # 4H merge
    df_h4_merge = df_h4[["h4_close_time", "h4_trend"]].sort_values("h4_close_time")
    df_m15 = pd.merge_asof(df_m15, df_h4_merge, left_on="timestamp", right_on="h4_close_time", direction="backward")
    
    # 1H merge
    df_h1_merge = df_h1[["h1_close_time", "last_h1_swing_high", "last_h1_swing_low"]].sort_values("h1_close_time")
    df_m15 = pd.merge_asof(df_m15, df_1h_merge := df_h1_merge, left_on="timestamp", right_on="h1_close_time", direction="backward")
    
    # 5. Calculate M15 Swings (w=5) for SL placement
    n_m15 = len(df_m15)
    highs_m15 = df_m15["high"].values
    lows_m15 = df_m15["low"].values
    
    w_m15 = 5
    swing_highs_m15 = np.zeros(n_m15)
    swing_lows_m15 = np.zeros(n_m15)
    
    for t in range(2 * w_m15 + 1, n_m15):
        swing_idx = t - w_m15
        is_sh = True
        for k in range(1, w_m15 + 1):
            if highs_m15[swing_idx] < highs_m15[swing_idx - k] or highs_m15[swing_idx] < highs_m15[swing_idx + k]:
                is_sh = False
                break
        if is_sh:
            swing_highs_m15[t] = highs_m15[swing_idx]
            
        is_sl = True
        for k in range(1, w_m15 + 1):
            if lows_m15[swing_idx] > lows_m15[swing_idx - k] or lows_m15[swing_idx] > lows_m15[swing_idx + k]:
                is_sl = False
                break
        if is_sl:
            swing_lows_m15[t] = lows_m15[swing_idx]
            
    df_m15["m15_swing_high"] = swing_highs_m15
    df_m15["m15_swing_low"] = swing_lows_m15
    
    # Propagate last confirmed M15 swing high/low
    last_m15_sh = np.nan
    last_m15_sl = np.nan
    m15_sh_prop = []
    m15_sl_prop = []
    for t in range(n_m15):
        if swing_highs_m15[t] > 0:
            last_m15_sh = swing_highs_m15[t]
        if swing_lows_m15[t] > 0:
            last_m15_sl = swing_lows_m15[t]
        m15_sh_prop.append(last_m15_sh)
        m15_sl_prop.append(last_m15_sl)
        
    df_m15["last_m15_swing_high"] = m15_sh_prop
    df_m15["last_m15_swing_low"] = m15_sl_prop
    
    return df_m15

# =============================================================================
# SIMULATOR
# =============================================================================
def run_mtf_trend_backtest(symbol):
    df = prepare_mtf_data(symbol)
    if df is None:
        return None
        
    n = len(df)
    times = df["time"].values
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    atrs = df["atr"].values
    
    w_trend = df["w_trend"].fillna(1).values
    d_trend = df["d_trend"].fillna(1).values
    h4_trend = df["h4_trend"].fillna(1).values
    
    h1_sh = df["last_h1_swing_high"].values
    h1_sl = df["last_h1_swing_low"].values
    
    m15_sh = df["last_m15_swing_high"].values
    m15_sl = df["last_m15_swing_low"].values
    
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
    tp_half = 0.0
    entry_time = None
    lot_size = 0.0
    position_state = 0 # 1: full, 2: partial profit taken (30% closed, SL at breakeven)
    pnl_partial = 0.0
    
    trades = []
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    for t in range(50, n):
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
            
            if direction == 1: # LONG
                if position_state == 1:
                    # Check Stop Loss
                    if low_t <= sl_price:
                        exit_price = sl_price
                        exited = True
                        pnl = (exit_price - entry_price) * lot_size * contract_scale
                    # Check TP halfway (move SL to breakeven, close 30%)
                    elif high_t >= tp_half:
                        pnl_partial = (tp_half - entry_price) * (0.30 * lot_size) * contract_scale
                        equity += pnl_partial
                        sl_price = entry_price # Move SL to breakeven
                        position_state = 2
                elif position_state == 2:
                    # Check Breakeven Stop Loss
                    if low_t <= sl_price:
                        exit_price = sl_price
                        exited = True
                        pnl = 0.0
                    # Check final TP (3R)
                    elif high_t >= tp_price:
                        exit_price = tp_price
                        exited = True
                        pnl = (exit_price - entry_price) * (0.70 * lot_size) * contract_scale
            else: # SHORT
                if position_state == 1:
                    if high_t >= sl_price:
                        exit_price = sl_price
                        exited = True
                        pnl = (entry_price - exit_price) * lot_size * contract_scale
                    elif low_t <= tp_half:
                        pnl_partial = (entry_price - tp_half) * (0.30 * lot_size) * contract_scale
                        equity += pnl_partial
                        sl_price = entry_price # Move SL to breakeven
                        position_state = 2
                elif position_state == 2:
                    if high_t >= sl_price:
                        exit_price = sl_price
                        exited = True
                        pnl = 0.0
                    elif low_t <= tp_price:
                        exit_price = tp_price
                        exited = True
                        pnl = (entry_price - exit_price) * (0.70 * lot_size) * contract_scale
                        
            if exited:
                equity += pnl
                trades.append({
                    "strategy": "MTF Crypto Trend",
                    "symbol": symbol,
                    "entry_time": entry_time,
                    "exit_time": time_t,
                    "direction": "LONG" if direction == 1 else "SHORT",
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "pnl": round(pnl + (pnl_partial if position_state == 2 else 0.0), 2),
                    "equity": round(equity, 2)
                })
                in_position = False
                pnl_partial = 0.0
                
        # 2. Check entry setup on previous closed M15 candle
        if not in_position:
            w_bias = w_trend[t-1]
            d_bias = d_trend[t-1]
            h4_bias = h4_trend[t-1]
            
            # Align trend direction across 1W, 1D, and 4H
            if w_bias == 1 and d_bias == 1 and h4_bias == 1:
                align_direction = 1 # Only buy long
            elif w_bias == -1 and d_bias == -1 and h4_bias == -1:
                align_direction = -1 # Only sell short
            else:
                align_direction = 0 # Consolidation/No alignment
                
            if align_direction != 0:
                prev_close = closes[t-1]
                target_h1_sh = h1_sh[t-1]
                target_h1_sl = h1_sl[t-1]
                
                # Check 1H trend break confirmed on M15
                if align_direction == 1 and not np.isnan(target_h1_sh):
                    # Upside break: M15 candle closes above the last H1 swing high
                    if prev_close > target_h1_sh:
                        # Enter LONG
                        in_position = True
                        direction = 1
                        entry_price = close_t
                        entry_time = time_t
                        position_state = 1
                        
                        # Stop Loss placement: below recent M15 swing low
                        sl_price = m15_sl[t-1] if not np.isnan(m15_sl[t-1]) else (entry_price - 2 * atr_t)
                        if sl_price >= entry_price:
                            sl_price = entry_price - 0.5 * atr_t
                            
                        # Buffer check: min SL
                        min_risk = entry_price * 0.001
                        if (entry_price - sl_price) < min_risk:
                            sl_price = entry_price - min_risk
                            
                        risk = entry_price - sl_price
                        tp_price = entry_price + 3.0 * risk # 3R Target
                        tp_half = entry_price + 1.5 * risk # Halfway to target (1.5R)
                        
                        risk_amount = equity * 0.025
                        lot_size = risk_amount / (risk * contract_scale + 1e-9)
                        lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                        
                elif align_direction == -1 and not np.isnan(target_h1_sl):
                    # Downside break: M15 candle closes below the last H1 swing low
                    if prev_close < target_h1_sl:
                        # Enter SHORT
                        in_position = True
                        direction = -1
                        entry_price = close_t
                        entry_time = time_t
                        position_state = 1
                        
                        # Stop Loss placement: above recent M15 swing high
                        sl_price = m15_sh[t-1] if not np.isnan(m15_sh[t-1]) else (entry_price + 2 * atr_t)
                        if sl_price <= entry_price:
                            sl_price = entry_price + 0.5 * atr_t
                            
                        min_risk = entry_price * 0.001
                        if (sl_price - entry_price) < min_risk:
                            sl_price = entry_price + min_risk
                            
                        risk = sl_price - entry_price
                        tp_price = entry_price - 3.0 * risk # 3R Target
                        tp_half = entry_price - 1.5 * risk
                        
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
        
    stats = {
        "Strategy": "MTF Crypto Trend (M15)",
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
    for sym in ["BTCUSD", "XAUUSD"]:
        res, trades_list = run_mtf_trend_backtest(sym)
        if res:
            results.append(res)
            
            # Save trades list csv
            df_trades = pd.DataFrame(trades_list)
            output_csv = os.path.join(WORKSPACE_DIR, f"{sym}_MTF_Trend_Backtest_Trades.csv")
            df_trades.to_csv(output_csv, index=False)
            log(f"Saved trades log -> {output_csv}")
            
    # Write summary to Excel sheet
    df_excel = pd.DataFrame(results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Styled excel creation
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "MTF Trend Trading Results"
    
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="800000", end_color="800000", fill_type="solid") # Dark Maroon Theme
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
    
    row_fill = PatternFill(start_color="FDF5F5", end_color="FDF5F5", fill_type="solid") # Soft Light Red/Rose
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
    run_both_pairs()
