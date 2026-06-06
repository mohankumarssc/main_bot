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
OUTPUT_EXCEL = os.path.join(WORKSPACE_DIR, "Timeframe_Confirmations_Backtest.xlsx")

def log(msg):
    print(f"[TF-BACKTESTER] {msg}")

# --- Indicator Calculations ---
def calculate_indicators(df):
    df = df.copy()
    close = df["close"]
    volume = df["volume"] if "volume" in df.columns else pd.Series(np.ones(len(df)), index=df.index)
    
    # RSI
    def calculate_rsi(series, period):
        delta = series.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
        avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
        rs = avg_gain / (avg_loss + 1e-9)
        return (100 - (100 / (1 + rs))).fillna(50)
        
    df["rsi_21"] = calculate_rsi(close, 21)
    df["rsi_7"] = calculate_rsi(close, 7)
    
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
    
    # MACD (12, 26, 9)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd_line"] = ema12 - ema26
    df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd_line"] - df["macd_signal"]
    
    # Bollinger Bands (20, 2)
    sma20 = close.rolling(20).mean().bfill()
    std20 = close.rolling(20).std().fillna(0)
    df["bb_low"] = sma20 - 2.0 * std20
    df["bb_high"] = sma20 + 2.0 * std20
    df["bb_pct"] = (close - df["bb_low"]) / (df["bb_high"] - df["bb_low"] + 1e-9)
    
    return df

# --- Backtest Simulator ---
def run_simulation(df_ltf, strategy, enable_filter, symbol):
    """
    Simulate trading for a given lower-timeframe strategy.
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
    
    contract_scale = 100.0 if symbol == "XAUUSD" else 1.0
    
    n = len(df_ltf)
    times = df_ltf["time"].values
    closes = df_ltf["close"].values
    highs = df_ltf["high"].values
    lows = df_ltf["low"].values
    atrs = df_ltf["atr_14"].values
    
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
            log(f"MARGIN CALL / BLOWN ACCOUNT for {strategy['rule_name']} (Filter={enable_filter})")
            equity = 0.0
            break
            
        if not in_position:
            # Check entry conditions on the PREVIOUS closed bar (avoid lookahead bias)
            prev_idx = i - 1
            entry_signal = True
            for feat, op, val in cond_parsed:
                actual = df_ltf.loc[prev_idx, feat]
                if op == "<=" and not (actual <= val): entry_signal = False
                elif op == "<" and not (actual < val): entry_signal = False
                elif op == ">=" and not (actual >= val): entry_signal = False
                elif op == ">" and not (actual > val): entry_signal = False
                if not entry_signal:
                    break
                    
            if entry_signal:
                # Aligned Higher Timeframe indicators merged onto the previous bar
                filter_ema50 = df_ltf.loc[prev_idx, "filter_ema50"]
                filter_ema200 = df_ltf.loc[prev_idx, "filter_ema200"]
                
                # Check Confirmation Filter
                if enable_filter and not np.isnan(filter_ema50) and not np.isnan(filter_ema200):
                    if direction == "LONG" and filter_ema50 <= filter_ema200:
                        blocked_count += 1
                        continue
                    elif direction == "SHORT" and filter_ema50 > filter_ema200:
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
                risk_amount = equity * 0.025
                lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2) # bound between 0.01 and 0.10 for risk consistency
                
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
def run_comparative_tests():
    log("Initializing Multi-Timeframe Confirmation Backtests...")
    
    # 1. Configuration Setup
    setups = [
        {
            "name": "Setup 1: M15 Candles + H1 EMA Filter",
            "ltf": "m15",
            "htf": "h1",
            "htf_duration_ms": 1 * 3600 * 1000, # 1 hour
            "strategies": {
                "XAUUSD": {
                    "rule_name": "XAUUSD_M15_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxSMA_v1",
                    "direction": "LONG",
                    "conditions": [
                        {"feature": "atr_ratio", "op": "<=", "value": 0.001},
                        {"feature": "atr_ratio", "op": ">", "value": 0.0004},
                        {"feature": "close_to_sma50", "op": ">", "value": 0.998}
                    ],
                    "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
                },
                "BTCUSD": {
                    "rule_name": "BTCUSD_M15_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxSMAxMACD_v2",
                    "direction": "LONG",
                    "conditions": [
                        {"feature": "atr_ratio", "op": "<=", "value": 0.0043},
                        {"feature": "close_to_sma200", "op": ">", "value": 0.9995},
                        {"feature": "macd_line", "op": "<=", "value": 182.4431}
                    ],
                    "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 21
                }
            }
        },
        {
            "name": "Setup 2: M5 Candles + M30 EMA Filter",
            "ltf": "m5",
            "htf": "m30",
            "htf_duration_ms": 30 * 60 * 1000, # 30 mins
            "strategies": {
                "XAUUSD": {
                    "rule_name": "XAUUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1",
                    "direction": "LONG",
                    "conditions": [
                        {"feature": "rsi_7", "op": "<=", "value": 35.0},
                        {"feature": "bb_pct", "op": "<=", "value": 0.22}
                    ],
                    "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 20
                },
                "BTCUSD": {
                    "rule_name": "BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1",
                    "direction": "LONG",
                    "conditions": [
                        {"feature": "rsi_7", "op": "<=", "value": 35.0},
                        {"feature": "bb_pct", "op": "<=", "value": 0.22}
                    ],
                    "atr_tp_mult": 1.5, "atr_sl_mult": 0.75, "horizon": 20
                }
            }
        }
    ]
    
    comparison_results = []
    
    # 2. Iterate through setups and symbols
    for setup in setups:
        setup_name = setup["name"]
        ltf = setup["ltf"]
        htf = setup["htf"]
        htf_duration_ms = setup["htf_duration_ms"]
        
        for symbol in ["XAUUSD", "BTCUSD"]:
            log(f"Running simulation for {symbol} on {setup_name}...")
            
            # Find CSV files
            sym_lower = symbol.lower()
            import glob
            ltf_files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-{ltf}-*.csv"))
            htf_files = glob.glob(os.path.join(DATA_DIR, f"{sym_lower}-{htf}-*.csv"))
            
            if not ltf_files or not htf_files:
                log(f"ERROR: Missing CSV files for symbol {symbol} {ltf}/{htf}!")
                continue
                
            df_ltf = pd.read_csv(ltf_files[0])
            df_htf = pd.read_csv(htf_files[0])
            
            # Normalize and sort HTF
            df_htf.columns = [c.strip().lower() for c in df_htf.columns]
            df_htf = df_htf.sort_values("timestamp")
            
            # Compute HTF EMA50 vs EMA200
            df_htf["filter_ema50"] = df_htf["close"].ewm(span=50, adjust=False).mean()
            df_htf["filter_ema200"] = df_htf["close"].ewm(span=200, adjust=False).mean()
            
            # Define close_time to prevent lookahead bias (open_timestamp + duration_ms)
            df_htf["close_time"] = df_htf["timestamp"] + htf_duration_ms
            
            # Normalize and sort LTF
            df_ltf.columns = [c.strip().lower() for c in df_ltf.columns]
            df_ltf = df_ltf.sort_values("timestamp")
            df_ltf = calculate_indicators(df_ltf)
            
            # Align chronological HTF indicators using pd.merge_asof (Backward matching)
            df_htf_to_merge = df_htf[["close_time", "filter_ema50", "filter_ema200"]].sort_values("close_time")
            df_merged = pd.merge_asof(
                df_ltf,
                df_htf_to_merge,
                left_on="timestamp",
                right_on="close_time",
                direction="backward"
            )
            
            # Convert timestamp to human readable datetime
            df_merged["time"] = pd.to_datetime(df_merged["timestamp"], unit="ms")
            
            # Get strategy configurations
            strategy = setup["strategies"][symbol]
            rule_name = strategy["rule_name"]
            
            # We filter the df to where we have valid merged HTF close times
            df_valid = df_merged[df_merged["close_time"].notna()].reset_index(drop=True)
            
            # Run comparison (Mode 1: Without filter vs. Mode 2: With filter)
            res_raw = run_simulation(df_valid, strategy, enable_filter=False, symbol=symbol)
            res_filtered = run_simulation(df_valid, strategy, enable_filter=True, symbol=symbol)
            
            # Append RAW Result
            comparison_results.append({
                "Setup": setup_name,
                "Symbol": symbol,
                "Strategy Name": rule_name,
                "HTF Filter": "NO (RAW)",
                "Trades": res_raw["trades_count"],
                "Win Rate %": res_raw["win_rate"],
                "Net Profit $": res_raw["net_profit_usd"],
                "Return %": res_raw["return_pct"],
                "Profit Factor": res_raw["profit_factor"],
                "Sharpe Ratio": res_raw["sharpe_ratio"],
                "Max Drawdown %": res_raw["max_drawdown_pct"],
                "Blocked Trades": 0
            })
            
            # Append FILTERED Result
            comparison_results.append({
                "Setup": setup_name,
                "Symbol": symbol,
                "Strategy Name": rule_name,
                "HTF Filter": "YES (Confirmed)",
                "Trades": res_filtered["trades_count"],
                "Win Rate %": res_filtered["win_rate"],
                "Net Profit $": res_filtered["net_profit_usd"],
                "Return %": res_filtered["return_pct"],
                "Profit Factor": res_filtered["profit_factor"],
                "Sharpe Ratio": res_filtered["sharpe_ratio"],
                "Max Drawdown %": res_filtered["max_drawdown_pct"],
                "Blocked Trades": res_filtered["blocked_trades"]
            })
            
    # 3. Create styled Excel sheet
    log("Creating beautifully styled Excel report...")
    df_excel = pd.DataFrame(comparison_results)
    df_excel.to_excel(OUTPUT_EXCEL, index=False)
    
    wb = openpyxl.load_workbook(OUTPUT_EXCEL)
    ws = wb.active
    ws.title = "Timeframe Confirmation Results"
    
    # Theme: Sleek Premium Dark Steel/Blue Headers
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1A365D", end_color="1A365D", fill_type="solid") # Dark Navy Blue
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    border_side = Side(border_style="thin", color="D9D9D9")
    double_bottom_side = Side(border_style="double", color="333333")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    for col in range(1, 13):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        
    ws.row_dimensions[1].height = 28
    
    # Alternating fills for YES vs NO filters
    yes_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid") # Soft Light Sage Green
    no_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")  # Soft Light Coral/Orange
    
    regular_font = Font(name="Segoe UI", size=10, color="333333")
    bold_font = Font(name="Segoe UI", size=10, bold=True, color="000000")
    
    max_row = ws.max_row
    for r in range(2, max_row + 1):
        ws.row_dimensions[r].height = 24
        is_yes = "YES" in str(ws.cell(row=r, column=4).value)
        row_fill = yes_fill if is_yes else no_fill
        
        for c in range(1, 13):
            cell = ws.cell(row=r, column=c)
            cell.font = regular_font
            cell.fill = row_fill
            cell.border = thin_border
            
            # Alignment and number formatting
            if c in (1, 3):
                cell.alignment = left_align
            elif c in (2, 4):
                cell.alignment = center_align
                if c == 4:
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
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    wb.save(OUTPUT_EXCEL)
    log(f"Successfully generated styled Excel report -> {OUTPUT_EXCEL}")

if __name__ == "__main__":
    run_comparative_tests()
