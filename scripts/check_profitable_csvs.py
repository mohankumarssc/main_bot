import os
import sys
import pandas as pd

project_root = r"C:\Users\sanaskri\Desktop\main_bot"
sys.path.insert(0, project_root)

BACKTEST_RESULTS_DIR = os.path.join(project_root, "strategies", "backtest_results")
REGISTRY_PATH = os.path.join(BACKTEST_RESULTS_DIR, "Master_Backtest_Registry.xlsx")

df_reg = pd.read_excel(REGISTRY_PATH, sheet_name="Master Strategy Registry")

CSV_MAP = {
    "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1": "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_Trades.csv",
    "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1": "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_Trades.csv",
    "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1": "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_Trades.csv",
    "BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1": "BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1_Trades.csv",
    "BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2": "BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2_Trades.csv",
    "BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1": "BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1_Trades.csv",
    "BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2": "BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2_Trades.csv",
    "XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2": "XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2_Trades.csv",
    "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2": "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2_Trades.csv",
    "XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2": "XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2_Trades.csv",
    "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2": "XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2_Trades.csv",
    
    "NYRange_XAUUSD_M5_LONG/SHORT": "XAUUSD_NY_Range_Backtest_Trades.csv",
    "NYRange_BTCUSD_M5_LONG/SHORT": "BTCUSD_NY_Range_Backtest_Trades.csv",
    "PPA_XAUUSD_H1_LONG/SHORT": "XAUUSD_PPA_Backtest_Trades.csv",
    "PPA_BTCUSD_H1_LONG/SHORT": "BTCUSD_PPA_Backtest_Trades.csv",
    "Gold3P_XAUUSD_H1_LONG": "XAUUSD_Gold_Strategy_H1_Trades.csv",
    "Gold3P_BTCUSD_H1_LONG": "BTCUSD_Gold_Strategy_H1_Trades.csv",
    "MTF_BTCUSD_M15_LONG/SHORT": "BTCUSD_MTF_Trend_Backtest_Trades.csv",
    "MTF_XAUUSD_M15_LONG/SHORT": "XAUUSD_MTF_Trend_Backtest_Trades.csv",
    "AMT2_BTCUSD_M1_LONG/SHORT": "BTCUSD_AMT_Model_2_Trades.csv",
    "AMT2_XAUUSD_M1_LONG/SHORT": "XAUUSD_AMT_Model_2_Trades.csv",
}

STRATEGY_NAME_CSV_MAP = {
    "M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter": None,
    "M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter": None,
    "M30 Range Low Vol Day Trading (VOLUxATRxMACD)": None,
    "M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter": None,
    "M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter": None,
    "M30 Range High Vol Swing (Mom) - RAW": None,
    "M30 Range High Vol Swing (Mom) - Standard Safeguards": None,
    "M30 Range High Vol Swing (Mom) - Hyper Safeguards": None,
    "M30 Range High Vol Day Trading (Mom) - RAW": None,
    "M30 Range High Vol Day Trading (Mom) - Standard Safeguards": None,
    "M30 Range High Vol Day Trading (Mom) - Hyper Safeguards": None,
    "M15 Range Low Vol Day Trading (ATRxSMA) - RAW": None,
    "M15 Range Low Vol Day Trading (ATRxSMA) + H1 Filter": None,
    "M15 Trend Low Vol Day Trading (ATRxSMAxMACD) - RAW": None,
    "M15 Trend Low Vol Day Trading (ATRxSMAxMACD) + H1 Filter": None,
    "M5 Range Low Vol Scalping (MeanRev) - RAW": None,
    "M5 Range Low Vol Scalping (MeanRev) + M30 Filter": None,
    "The Mechanical 4-Hour Range Framework": "BTCUSD_NY_Range_Backtest_Trades.csv",
    "The Order Flow & AMT Framework (Fabio Valentino)": "AMT_Order_Flow_Trades.csv",
    "Fibonacci and Pullback Trading": None,
    "Session-Based Strategy (London Continuation)": None,
    "Market Structure Scalping": "MSS_Backtest_Trades.csv",
    "Mastering Gold": "Gold_Strategy_H1_Trades.csv",
    "Smart Money Concepts (SMC)": None,
    "Breakout Trading": None,
    "MA / Mean Reversion": None,
    "Support & Resistance Bounces": None,
    "Indicator Overload (BB+RSI+MACD)": None,
    "9 and 15 EMA Scalping Strategy": "9_15_EMA_Scalping_Trades.csv",
    "AMT & Order Flow: Model 1 (Trend-Following)": "AMT_Model_1_Trades.csv",
    "AMT & Order Flow: Model 2 (Mean-Reverting) - M15": None,
    "H1 Range High Vol Day Trading (ATRxMACD) + H4 Filter": None,
}

def find_csv_for_strategy_corrected(strat_name, symbol, timeframe, bot_rule_name):
    rule_name = str(bot_rule_name).strip() if pd.notna(bot_rule_name) else ""
    strat_name = str(strat_name).strip()
    symbol = str(symbol).strip().upper()
    timeframe = str(timeframe).strip().upper()
    
    if rule_name and rule_name in CSV_MAP:
        csv_file = CSV_MAP[rule_name]
        if csv_file:
            path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
            if os.path.exists(path):
                return path
            
    if "Mastering Gold" in strat_name:
        if timeframe == "M5":
            csv_file = f"{symbol}_Gold_Strategy_M5_Trades.csv"
        else:
            csv_file = f"{symbol}_Gold_Strategy_H1_Trades.csv"
        path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
        if os.path.exists(path):
            return path
        return None

    sorted_keys = sorted(STRATEGY_NAME_CSV_MAP.keys(), key=lambda x: len(x), reverse=True)
    for k in sorted_keys:
        if k in strat_name:
            csv_file = STRATEGY_NAME_CSV_MAP[k]
            if csv_file:
                if not csv_file.startswith("BTCUSD") and not csv_file.startswith("XAUUSD"):
                    csv_file = f"{symbol}_{csv_file}"
                path = os.path.join(BACKTEST_RESULTS_DIR, csv_file)
                if os.path.exists(path):
                    return path
            return None
            
    return None

SIM_START = pd.Timestamp("2023-08-20")
SIM_END = pd.Timestamp("2025-08-20")

def load_trade_csv(csv_path):
    try:
        df = pd.read_csv(csv_path)
        if len(df) == 0:
            return None
        df.columns = [c.lower().strip() for c in df.columns]
        
        entry_col = None
        for c in ["entry_time", "time", "entry_date"]:
            if c in df.columns:
                entry_col = c
                break
        if entry_col is None:
            entry_col = df.columns[0]
            
        exit_col = None
        for c in ["exit_time", "exit_date", "close_time"]:
            if c in df.columns:
                exit_col = c
                break
        if exit_col is None:
            exit_col = df.columns[1]
            
        res = pd.DataFrame()
        res["entry_time"] = pd.to_datetime(df[entry_col], errors='coerce')
        res["exit_time"] = pd.to_datetime(df[exit_col], errors='coerce')
        res["pnl"] = df["pnl"].astype(float) if "pnl" in df.columns else 0.0
        res = res[(res["exit_time"] >= SIM_START) & (res["exit_time"] <= SIM_END)]
        res = res.dropna(subset=["entry_time", "exit_time"])
        return res
    except Exception as e:
        return None

profitable_csvs = []
unprofitable_csvs = []
unmapped_count = 0

for idx, row in df_reg.iterrows():
    s_name = row.iloc[0]
    symbol = row.iloc[1]
    tf = row.iloc[2]
    rule = row.iloc[15] if len(row) > 15 else ""
    
    csv_path = find_csv_for_strategy_corrected(s_name, symbol, tf, rule)
    if csv_path:
        trades = load_trade_csv(csv_path)
        if trades is not None and len(trades) > 0:
            net_profit = trades["pnl"].sum()
            item = {
                "row": idx + 2,
                "strategy_name": s_name,
                "symbol": symbol,
                "timeframe": tf,
                "csv_path": csv_path,
                "trades_count": len(trades),
                "net_profit": net_profit,
                "bot_rule_name": rule
            }
            if net_profit > 0:
                profitable_csvs.append(item)
            else:
                unprofitable_csvs.append(item)
        else:
            unmapped_count += 1
    else:
        unmapped_count += 1

print(f"Total mapped CSV strategies: {len(profitable_csvs) + len(unprofitable_csvs)}")
print(f"Profitable CSV strategies: {len(profitable_csvs)}")
print(f"Unprofitable CSV strategies: {len(unprofitable_csvs)}")
print(f"Unmapped / No CSV strategies: {unmapped_count}")

print("\n--- PROFITABLE STRATEGIES WITH CSV ---")
for s in profitable_csvs:
    print(f"Row {s['row']}: {s['strategy_name'][:30]} ({s['symbol']}, {s['timeframe']}) -> Profit: ${s['net_profit']:.2f}, Trades: {s['trades_count']}")
