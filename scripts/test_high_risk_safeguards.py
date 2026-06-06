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
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

# --- Paths ---
DATA_DIR = r"PATHS["historical_data"]"
WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "High_Risk_Safeguards_Backtest.xlsx")

def log(msg):
    print(f"[HIGH-RISK-TEST] {msg}")

# --- Indicator Calculations ---
def calculate_indicators(df):
    df = df.copy()
    close = df["close"]
    volume = df["volume"] if "volume" in df.columns else pd.Series(np.ones(len(df)), index=df.index)
    
    # RSI 21
    def calculate_rsi(series, period=21):
        delta = series.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
        avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
        rs = avg_gain / (avg_loss + 1e-9)
        return (100 - (100 / (1 + rs))).fillna(50)
        
    df["rsi_21"] = calculate_rsi(close, 21)
    df["sma50"] = close.rolling(50).mean().bfill()
    df["sma200"] = close.rolling(200).mean().bfill()
    df["close_to_sma50"] = close / df["sma50"]
    df["close_to_sma200"] = close / df["sma200"]
    
    # ATR 14
    hl = df["high"] - df["low"]
    hc = np.abs(df["high"] - close.shift())
    lc = np.abs(df["low"] - close.shift())
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df["atr_14"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
    df["atr_ratio"] = df["atr_14"] / (close + 1e-9)
    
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

# --- Advanced High-Risk Simulator ---
def run_simulation(df_m30, strategy, mode, symbol):
    """
    Run backtest for a High-Risk strategy.
    Modes:
      - 'RAW': TP=4.0x ATR, SL=2.0x ATR, No safeguards.
      - 'STANDARD_SAFEGUARDS': TP=4.0, SL=2.0, BE at 1.0x ATR (locks entry+0.1), Trailing Stop at 2.0x ATR (trails at 1.0x ATR dist).
      - 'HYPER_SAFEGUARDS': TP=4.0, SL=2.0, BE at 0.5x ATR, Trailing Stop at 1.0x ATR (trails at 0.5x ATR dist).
    """
    balance = 1000.0
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    in_position = False
    direction = strategy["direction"]
    tp_mult = 4.0
    sl_mult = 2.0
    horizon = strategy["horizon"]
    conditions = strategy["conditions"]
    
    trades = []
    
    entry_idx = 0
    entry_price = 0.0
    sl_price = 0.0
    tp_price = 0.0
    atr_at_entry = 0.0
    lot_size = 0.0
    
    max_seen_price = 0.0
    min_seen_price = 999999.0
    break_even_active = False
    
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    pip_scale = 0.1 if symbol == "XAUUSD" else 1.0
    
    n = len(df_m30)
    times = df_m30["time"].values
    closes = df_m30["close"].values
    highs = df_m30["high"].values
    lows = df_m30["low"].values
    atrs = df_m30["atr_14"].values
    
    cond_parsed = []
    for cond in conditions:
        cond_parsed.append((cond["feature"], cond["op"], cond["value"]))
        
    for i in range(50, n):
        # Update peak equity & drawdown
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        if equity <= 50.0:
            equity = 0.0
            break
            
        if not in_position:
            # Check entry conditions on the PREVIOUS closed M30 bar
            prev_idx = i - 1
            entry_signal = True
            for feat, op, val in cond_parsed:
                actual = df_m30.loc[prev_idx, feat]
                if op == "<=" and not (actual <= val): entry_signal = False
                elif op == "<" and not (actual < val): entry_signal = False
                elif op == ">=" and not (actual >= val): entry_signal = False
                elif op == ">" and not (actual > val): entry_signal = False
                if not entry_signal:
                    break
                    
            if entry_signal:
                # Aligned H4 EMA50 and EMA200 from H4 candle closed before this bar
                h4_ema50 = df_m30.loc[prev_idx, "h4_ema50"]
                h4_ema200 = df_m30.loc[prev_idx, "h4_ema200"]
                
                # Check H4 Trend Confirmation Filter
                if not np.isnan(h4_ema50) and not np.isnan(h4_ema200):
                    if direction == "LONG" and h4_ema50 <= h4_ema200:
                        continue
                    elif direction == "SHORT" and h4_ema50 > h4_ema200:
                        continue
                
                # Enter Position
                in_position = True
                entry_idx = i
                entry_price = closes[i]
                atr_at_entry = atrs[prev_idx]
                
                if atr_at_entry <= 0 or np.isnan(atr_at_entry):
                    atr_at_entry = entry_price * 0.002
                    
                sl_dist = atr_at_entry * sl_mult
                tp_dist = atr_at_entry * tp_mult
                
                if direction == "LONG":
                    sl_price = entry_price - sl_dist
                    tp_price = entry_price + tp_dist
                    max_seen_price = entry_price
                else:
                    sl_price = entry_price + sl_dist
                    tp_price = entry_price - tp_dist
                    min_seen_price = entry_price
                    
                break_even_active = False
                
                # Strict 2.5% Equity Risk position sizing
                risk_amount = equity * 0.025
                lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)
                
        else:
            # Inside a Position: check exits and apply dynamic safeguards on current bar
            bars_held = i - entry_idx
            exited = False
            exit_price = 0.0
            exit_reason = ""
            pnl = 0.0
            
            curr_high = highs[i]
            curr_low = lows[i]
            curr_close = closes[i]
            
            # --- DYNAMIC SAFEGUARDS MANAGEMENT ---
            if direction == "LONG":
                # Track max seen price
                max_seen_price = max(max_seen_price, curr_high)
                favorable_move = (max_seen_price - entry_price) / (atr_at_entry + 1e-9)
                
                if mode == "STANDARD_SAFEGUARDS":
                    # Break-even lock at 1.0x ATR
                    if favorable_move >= 1.0 and not break_even_active:
                        sl_price = entry_price + 0.1 * atr_at_entry
                        break_even_active = True
                    # Trailing Stop at 2.0x ATR, trailing at 1.0x ATR distance
                    if favorable_move >= 2.0:
                        trail_sl = max_seen_price - 1.0 * atr_at_entry
                        sl_price = max(sl_price, trail_sl)
                        
                elif mode == "HYPER_SAFEGUARDS":
                    # Break-even lock early at 0.5x ATR
                    if favorable_move >= 0.5 and not break_even_active:
                        sl_price = entry_price + 0.1 * atr_at_entry
                        break_even_active = True
                    # Trailing Stop early at 1.0x ATR, trailing at 0.5x ATR distance
                    if favorable_move >= 1.0:
                        trail_sl = max_seen_price - 0.5 * atr_at_entry
                        sl_price = max(sl_price, trail_sl)
                        
                # Check Exits
                if curr_low <= sl_price and curr_high >= tp_price:
                    exit_price = sl_price
                    exit_reason = "SL (Double Hit)"
                    exited = True
                elif curr_low <= sl_price:
                    exit_price = sl_price
                    exit_reason = "SL/BE/TRAIL"
                    exited = True
                elif curr_high >= tp_price:
                    exit_price = tp_price
                    exit_reason = "TP"
                    exited = True
                elif bars_held >= horizon:
                    exit_price = curr_close
                    exit_reason = "HORIZON"
                    exited = True
                    
                if exited:
                    pnl = (exit_price - entry_price) * lot_size * contract_scale
                    
            else: # SHORT
                # Track min seen price
                min_seen_price = min(min_seen_price, curr_low)
                favorable_move = (entry_price - min_seen_price) / (atr_at_entry + 1e-9)
                
                if mode == "STANDARD_SAFEGUARDS":
                    # Break-even lock at 1.0x ATR
                    if favorable_move >= 1.0 and not break_even_active:
                        sl_price = entry_price - 0.1 * atr_at_entry
                        break_even_active = True
                    # Trailing Stop at 2.0x ATR, trailing at 1.0x ATR distance
                    if favorable_move >= 2.0:
                        trail_sl = min_seen_price + 1.0 * atr_at_entry
                        sl_price = min(sl_price, trail_sl)
                        
                elif mode == "HYPER_SAFEGUARDS":
                    # Break-even lock early at 0.5x ATR
                    if favorable_move >= 0.5 and not break_even_active:
                        sl_price = entry_price - 0.1 * atr_at_entry
                        break_even_active = True
                    # Trailing Stop early at 1.0x ATR, trailing at 0.5x ATR distance
                    if favorable_move >= 1.0:
                        trail_sl = min_seen_price + 0.5 * atr_at_entry
                        sl_price = min(sl_price, trail_sl)
                        
                # Check Exits
                if curr_high >= sl_price and curr_low <= tp_price:
                    exit_price = sl_price
                    exit_reason = "SL (Double Hit)"
                    exited = True
                elif curr_high >= sl_price:
                    exit_price = sl_price
                    exit_reason = "SL/BE/TRAIL"
                    exited = True
                elif curr_low <= tp_price:
                    exit_price = tp_price
                    exit_reason = "TP"
                    exited = True
                elif bars_held >= horizon:
                    exit_price = curr_close
                    exit_reason = "HORIZON"
                    exited = True
                    
                if exited:
                    pnl = (entry_price - exit_price) * lot_size * contract_scale
                    
            if exited:
                in_position = False
                equity += pnl
                trades.append({
                    "entry_time": times[entry_idx],
                    "exit_time": times[i],
                    "direction": direction,
                    "entry_price": round(entry_price, 3),
                    "exit_price": round(exit_price, 3),
                    "exit_reason": exit_reason,
                    "lot_size": lot_size,
                    "pnl": round(pnl, 2),
                    "equity": round(equity, 2)
                })
                
    # Calculate stats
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
        
    return {
        "trades_count": total_trades,
        "win_rate": round(win_rate, 2),
        "net_profit_usd": round(net_profit, 2),
        "return_pct": round(return_pct, 2),
        "profit_factor": round(profit_factor, 2),
        "sharpe_ratio": round(sharpe, 3),
        "max_drawdown_pct": round(max_drawdown, 2),
        "trades_list": trades
    }

# --- Main Comparative Runner ---
def run_high_risk_safeguard_tests():
    log("Starting Experimental High-Risk Safeguards simulation...")
    
    # Selected high-performing HIGH_RISK strategies mined for M30 Range
    strategies = {
        "XAUUSD": [
            {
                "rule_name": "XAUUSD_M30_RANGE_HIGH_VOL_SWING_LONG_HIGH_RISK_Mom_v1",
                "direction": "LONG",
                "conditions": [
                    {"feature": "close_to_sma200", "op": "<=", "value": 1.012},
                    {"feature": "rsi_21", "op": "<=", "value": 45.88}
                ],
                "horizon": 20
            }
        ],
        "BTCUSD": [
            {
                "rule_name": "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_HIGH_RISK_Mom_v1",
                "direction": "LONG",
                "conditions": [
                    {"feature": "atr_ratio", "op": "<=", "value": 0.0014},
                    {"feature": "macd_hist", "op": ">", "value": -0.1148}
                ],
                "horizon": 20
            }
        ]
    }
    
    comparison_results = []
    
    for symbol in ["XAUUSD", "BTCUSD"]:
        log(f"Processing symbol: {symbol}...")
        
        sym_lower = symbol.lower()
        m30_pattern = os.path.join(DATA_DIR, f"{sym_lower}-m30-*.csv")
        h4_pattern = os.path.join(DATA_DIR, f"{sym_lower}-h4-*.csv")
        
        import glob
        m30_files = glob.glob(m30_pattern)
        h4_files = glob.glob(h4_pattern)
        
        if not m30_files or not h4_files:
            log(f"ERROR: Missing CSV files for symbol {symbol}!")
            continue
            
        df_m30 = pd.read_csv(m30_files[0])
        df_h4 = pd.read_csv(h4_files[0])
        
        # Normalize and sort H4
        df_h4.columns = [c.strip().lower() for c in df_h4.columns]
        df_h4 = df_h4.sort_values("timestamp")
        df_h4["h4_ema50"] = df_h4["close"].ewm(span=50, adjust=False).mean()
        df_h4["h4_ema200"] = df_h4["close"].ewm(span=200, adjust=False).mean()
        df_h4["close_time"] = df_h4["timestamp"] + 4 * 3600 * 1000
        
        # Normalize and sort M30
        df_m30.columns = [c.strip().lower() for c in df_m30.columns]
        df_m30 = df_m30.sort_values("timestamp")
        df_m30 = calculate_indicators(df_m30)
        
        # Align chronological H4 indicators
        df_h4_to_merge = df_h4[["close_time", "h4_ema50", "h4_ema200"]].sort_values("close_time")
        df_merged = pd.merge_asof(
            df_m30,
            df_h4_to_merge,
            left_on="timestamp",
            right_on="close_time",
            direction="backward"
        )
        df_merged["time"] = pd.to_datetime(df_merged["timestamp"], unit="ms")
        df_merged = df_merged[df_merged["close_time"].notna()].reset_index(drop=True)
        
        for strategy in strategies[symbol]:
            rule_name = strategy["rule_name"]
            
            for mode in ["RAW", "STANDARD_SAFEGUARDS", "HYPER_SAFEGUARDS"]:
                log(f"Running strategy: {rule_name} | Mode: {mode}...")
                res = run_simulation(df_merged, strategy, mode=mode, symbol=symbol)
                
                comparison_results.append({
                    "Symbol": symbol,
                    "Strategy Name": rule_name,
                    "Safeguard Mode": mode,
                    "Trades": res["trades_count"],
                    "Win Rate %": res["win_rate"],
                    "Net Profit $": res["net_profit_usd"],
                    "Return %": res["return_pct"],
                    "Profit Factor": res["profit_factor"],
                    "Sharpe Ratio": res["sharpe_ratio"],
                    "Max Drawdown %": res["max_drawdown_pct"]
                })
                
    # 3. Create Styled Excel Sheet
    log("Creating Styled excel sheet...")
    df_excel = pd.DataFrame(comparison_results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "High Risk Safeguards Results"
    
    # Premium Dark Blue Header Styling
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="112031", end_color="112031", fill_type="solid") # Dark steel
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
    
    # Fills based on configuration
    raw_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")   # soft gold/yellow
    std_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")   # soft green
    hyper_fill = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid") # soft blue
    
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 22
        mode_val = ws.cell(row=r, column=3).value
        
        if mode_val == "RAW":
            row_fill = raw_fill
        elif mode_val == "STANDARD_SAFEGUARDS":
            row_fill = std_fill
        else:
            row_fill = hyper_fill
            
        for c in range(1, 11):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            if c in (1, 2):
                cell.alignment = left_align
            elif c == 3:
                cell.alignment = center_align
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
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    wb.save(OUTPUT_EXCEL)
    log(f"Successfully generated styled Excel report -> {OUTPUT_EXCEL}")

if __name__ == "__main__":
    run_high_risk_safeguard_tests()
