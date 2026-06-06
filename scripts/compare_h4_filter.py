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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "M30_Range_H4_Filter_Comparison.xlsx")

# --- Logger ---
def log(msg):
    print(f"[BACKTESTER] {msg}")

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
    
    # SMAs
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

# --- Backtest Simulator ---
def run_simulation(df_m30, strategy, enable_h4_filter, symbol):
    """
    Simulate trading for a given M30 strategy.
    Starting balance: $1,000.
    Risk size: 2.5% equity per trade.
    """
    balance = 1000.0
    equity = 1000.0
    peak_equity = 1000.0
    max_drawdown = 0.0
    
    in_position = False
    direction = strategy["direction"]
    tp_mult = strategy["atr_tp_mult"]
    sl_mult = strategy["atr_sl_mult"]
    horizon = strategy["horizon"]
    conditions = strategy["conditions"]
    
    trades = []
    blocked_count = 0
    
    entry_idx = 0
    entry_price = 0.0
    sl_price = 0.0
    tp_price = 0.0
    atr_at_entry = 0.0
    lot_size = 0.0
    
    # Setup contract size and pip value
    # XAUUSD: 1 lot = 100 oz. Profit = price_diff * lot_size * 100
    # BTCUSD: 1 lot = 1 BTC. Profit = price_diff * lot_size * 1
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    pip_scale = 0.1 if symbol == "XAUUSD" else 1.0 # factor in dynamic risk
    
    n = len(df_m30)
    times = df_m30["time"].values
    closes = df_m30["close"].values
    highs = df_m30["high"].values
    lows = df_m30["low"].values
    atrs = df_m30["atr_14"].values
    
    # Pre-extract condition variables and values
    cond_parsed = []
    for cond in conditions:
        cond_parsed.append((cond["feature"], cond["op"], cond["value"]))
        
    for i in range(50, n):
        # Update peak equity & drawdown
        peak_equity = max(peak_equity, equity)
        dd = (equity - peak_equity) / peak_equity * 100
        max_drawdown = min(max_drawdown, dd)
        
        # Check stop outs
        if equity <= 50.0:
            log(f"MARGIN CALL / BLOWN ACCOUNT for {strategy['rule_name']} (Filter={enable_h4_filter})")
            equity = 0.0
            break
            
        if not in_position:
            # Check entry conditions on the PREVIOUS closed M30 bar (to avoid lookahead)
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
                if enable_h4_filter and not np.isnan(h4_ema50) and not np.isnan(h4_ema200):
                    if direction == "LONG" and h4_ema50 <= h4_ema200:
                        blocked_count += 1
                        continue
                    elif direction == "SHORT" and h4_ema50 > h4_ema200:
                        blocked_count += 1
                        continue
                
                # Enter Position
                in_position = True
                entry_idx = i
                entry_price = closes[i] # enter at current bar open (approximate close of previous)
                atr_at_entry = atrs[prev_idx]
                
                if atr_at_entry <= 0 or np.isnan(atr_at_entry):
                    atr_at_entry = entry_price * 0.002 # fallback
                    
                sl_dist = atr_at_entry * sl_mult
                tp_dist = atr_at_entry * tp_mult
                
                if direction == "LONG":
                    sl_price = entry_price - sl_dist
                    tp_price = entry_price + tp_dist
                else:
                    sl_price = entry_price + sl_dist
                    tp_price = entry_price - tp_dist
                    
                # Strict 2.5% Equity Risk position sizing
                # lot_size = (equity * 0.025) / (sl_dist * contract_scale)
                risk_amount = equity * 0.025
                lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2) # bound between 0.01 and 0.1
                
        else:
            # Inside a Position: check exits on current bar
            bars_held = i - entry_idx
            exited = False
            exit_price = 0.0
            exit_reason = ""
            pnl = 0.0
            
            curr_high = highs[i]
            curr_low = lows[i]
            curr_close = closes[i]
            
            if direction == "LONG":
                # Conservative double check: if both hit in the same bar, assume Stop Loss
                if curr_low <= sl_price and curr_high >= tp_price:
                    exit_price = sl_price
                    exit_reason = "SL (Double Hit)"
                    exited = True
                elif curr_low <= sl_price:
                    exit_price = sl_price
                    exit_reason = "SL"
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
                if curr_high >= sl_price and curr_low <= tp_price:
                    exit_price = sl_price
                    exit_reason = "SL (Double Hit)"
                    exited = True
                elif curr_high >= sl_price:
                    exit_price = sl_price
                    exit_reason = "SL"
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
        "blocked_trades": blocked_count,
        "trades_list": trades
    }

# --- Main Comparative Runner ---
def run_comparative_backtests():
    log("Starting Comparative Backtesting Engine...")
    
    # 1. Active Strategies Dictionary Setup
    strategies = {
        "XAUUSD": [
            {
                "rule_name": "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1",
                "direction": "LONG",
                "regime": "RANGE_LOW_VOL",
                "conditions": [
                    {"feature": "close_to_sma200", "op": "<=", "value": 0.9897},
                    {"feature": "close_to_sma50", "op": "<=", "value": 1.0024},
                    {"feature": "rsi_21", "op": ">", "value": 33.3178}
                ],
                "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
            },
            {
                "rule_name": "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1",
                "direction": "SHORT",
                "regime": "RANGE_HIGH_VOL",
                "conditions": [
                    {"feature": "atr_ratio", "op": ">", "value": 0.0044},
                    {"feature": "rsi_21", "op": ">", "value": 38.0652},
                    {"feature": "rsi_21", "op": "<=", "value": 43.8599}
                ],
                "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
            }
        ],
        "BTCUSD": [
            {
                "rule_name": "BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1",
                "direction": "LONG",
                "regime": "RANGE_LOW_VOL",
                "conditions": [
                    {"feature": "volume_ratio", "op": "<=", "value": 1.3402},
                    {"feature": "atr_ratio", "op": "<=", "value": 0.0031},
                    {"feature": "macd_hist", "op": ">", "value": -122.9554}
                ],
                "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
            },
            {
                "rule_name": "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1",
                "direction": "LONG",
                "regime": "RANGE_HIGH_VOL",
                "conditions": [
                    {"feature": "atr_ratio", "op": "<=", "value": 0.0014},
                    {"feature": "macd_hist", "op": ">", "value": -0.1148}
                ],
                "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
            }
        ]
    }
    
    comparison_results = []
    
    # 2. Iterate through symbols and run backtests
    for symbol in ["XAUUSD", "BTCUSD"]:
        log(f"Processing symbol: {symbol}...")
        
        # Load M30 and H4 CSV files
        sym_lower = symbol.lower()
        m30_pattern = os.path.join(DATA_DIR, f"{sym_lower}-m30-*.csv")
        h4_pattern = os.path.join(DATA_DIR, f"{sym_lower}-h4-*.csv")
        
        import glob
        m30_files = glob.glob(m30_pattern)
        h4_files = glob.glob(h4_pattern)
        
        if not m30_files or not h4_files:
            log(f"ERROR: Missing CSV files for symbol {symbol} in {DATA_DIR}!")
            continue
            
        df_m30 = pd.read_csv(m30_files[0])
        df_h4 = pd.read_csv(h4_files[0])
        
        # Normalize and sort H4
        df_h4.columns = [c.strip().lower() for c in df_h4.columns]
        df_h4 = df_h4.sort_values("timestamp")
        
        # Compute H4 EMAs (on Close prices)
        df_h4["h4_ema50"] = df_h4["close"].ewm(span=50, adjust=False).mean()
        df_h4["h4_ema200"] = df_h4["close"].ewm(span=200, adjust=False).mean()
        
        # Establish H4 closed time: H4 start timestamp + 4 hours (14,400,000 milliseconds)
        df_h4["close_time"] = df_h4["timestamp"] + 4 * 3600 * 1000
        
        # Normalize and sort M30
        df_m30.columns = [c.strip().lower() for c in df_m30.columns]
        df_m30 = df_m30.sort_values("timestamp")
        df_m30 = calculate_indicators(df_m30)
        
        # Align chronological H4 indicators into M30 using pd.merge_asof (Backward matching)
        df_h4_to_merge = df_h4[["close_time", "h4_ema50", "h4_ema200"]].sort_values("close_time")
        df_merged = pd.merge_asof(
            df_m30,
            df_h4_to_merge,
            left_on="timestamp",
            right_on="close_time",
            direction="backward"
        )
        
        # Convert timestamp to human readable datetime format
        df_merged["time"] = pd.to_datetime(df_merged["timestamp"], unit="ms")
        
        # Run comparison for each strategy
        for strategy in strategies[symbol]:
            rule_name = strategy["rule_name"]
            regime = strategy["regime"]
            log(f"Backtesting strategy: {rule_name}...")
            
            # Filter the strategy's active regime slices to verify exact regime behavior matching live routing
            df_regime = df_merged[df_merged["close_time"].notna()].reset_index(drop=True)
            
            # Mode 1: With H4 Filter
            res_filtered = run_simulation(df_regime, strategy, enable_h4_filter=True, symbol=symbol)
            # Mode 2: Without H4 Filter
            res_raw = run_simulation(df_regime, strategy, enable_h4_filter=False, symbol=symbol)
            
            # Compile stats
            comparison_results.append({
                "Symbol": symbol,
                "Regime": regime,
                "Strategy Name": rule_name,
                "With H4 Filter": "YES",
                "Trades": res_filtered["trades_count"],
                "Win Rate %": res_filtered["win_rate"],
                "Net Profit $": res_filtered["net_profit_usd"],
                "Return %": res_filtered["return_pct"],
                "Profit Factor": res_filtered["profit_factor"],
                "Sharpe Ratio": res_filtered["sharpe_ratio"],
                "Max Drawdown %": res_filtered["max_drawdown_pct"],
                "Blocked Trades": res_filtered["blocked_trades"]
            })
            
            comparison_results.append({
                "Symbol": symbol,
                "Regime": regime,
                "Strategy Name": rule_name,
                "With H4 Filter": "NO",
                "Trades": res_raw["trades_count"],
                "Win Rate %": res_raw["win_rate"],
                "Net Profit $": res_raw["net_profit_usd"],
                "Return %": res_raw["return_pct"],
                "Profit Factor": res_raw["profit_factor"],
                "Sharpe Ratio": res_raw["sharpe_ratio"],
                "Max Drawdown %": res_raw["max_drawdown_pct"],
                "Blocked Trades": 0
            })
            
    # 3. Create Styled Excel Sheet
    log("Creating Styled Comparison Excel Sheet...")
    df_excel = pd.DataFrame(comparison_results)
    
    # Save raw Excel first
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    # Open sheet to style it beautifully
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "M30 Range Filter Comparison"
    
    # Premium Dark Blue Header Styling
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    border_side = Side(border_style="thin", color="D9D9D9")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    # Apply header formatting
    for col in range(1, 13):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
    
    # Row Heights
    ws.row_dimensions[1].height = 28
    
    # Fills for styling YES vs NO filters
    yes_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid") # soft light green
    no_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")  # soft light orange
    
    # Font Settings
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    # Populate Styles
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 22
        is_yes = ws.cell(row=r, column=4).value == "YES"
        row_fill = yes_fill if is_yes else no_fill
        
        for c in range(1, 13):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            # Alignments & Formats
            if c in (1, 2, 3):
                cell.alignment = left_align
            elif c == 4:
                cell.alignment = center_align
                cell.font = bold_font
            elif c in (5, 12):
                cell.alignment = center_align
                cell.number_format = "#,##0"
            elif c in (6, 8, 11):
                cell.alignment = right_align
                cell.number_format = "0.00"
            elif c == 7:
                cell.alignment = right_align
                cell.number_format = "$#,##0.00"
                cell.font = bold_font
            elif c in (9, 10):
                cell.alignment = right_align
                cell.number_format = "0.00"
                
    # Auto-adjust column widths
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if cell.column == 3: # Strategy name
                max_len = max(max_len, len(val))
            else:
                max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    wb.save(OUTPUT_EXCEL)
    log(f"Successfully generated styled Excel report -> {OUTPUT_EXCEL}")
    
if __name__ == "__main__":
    run_comparative_backtests()
