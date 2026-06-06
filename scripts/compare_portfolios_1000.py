import os
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime

# --- Paths ---
WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
RESULTS_DIR = os.path.join(WORKSPACE_DIR, "trading_agents", "results")
HISTORY_DIR = os.path.join(RESULTS_DIR, "history")

STRATEGY_FILES = {
    # M30 Range strategies (from history dir)
    ("M30 Range Low Vol Day Trading (SMAxRSI)", "XAUUSD"): os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"),
    ("M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter", "XAUUSD"): os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"),
    ("M30 Range High Vol Day Trading (ATRxRSI)", "XAUUSD"): os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"),
    ("M30 Range Low Vol Day Trading (VOLUxATRxMACD)", "BTCUSD"): os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_NO_Trades.csv"),
    ("M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter", "BTCUSD"): os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_YES_Trades.csv"),
    ("M30 Range High Vol Day Trading (ATRxMACD)", "BTCUSD"): os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"),
    ("M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter", "BTCUSD"): os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"),
    
    # Root folder strategies
    ("9 and 15 EMA Scalping Strategy", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_9_15_EMA_Scalping_Trades.csv"),
    ("9 and 15 EMA Scalping Strategy", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_9_15_EMA_Scalping_Trades.csv"),
    ("AMT & Order Flow: Model 1 (Trend-Following)", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_AMT_Model_1_Trades.csv"),
    ("AMT & Order Flow: Model 1 (Trend-Following)", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_AMT_Model_1_Trades.csv"),
    ("AMT & Order Flow: Model 2 (Mean-Reverting)", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_AMT_Model_2_Trades.csv"),
    ("AMT & Order Flow: Model 2 (Mean-Reverting)", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_AMT_Model_2_Trades.csv"),
    ("The Order Flow & AMT Framework (Fabio Valentino)", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_AMT_Order_Flow_Trades.csv"),
    ("The Order Flow & AMT Framework (Fabio Valentino)", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_AMT_Order_Flow_Trades.csv"),
    ("Mastering Gold: The Three Pillar Strategy for Day Trading", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_Gold_Strategy_H1_Trades.csv"),
    ("Mastering Gold: The Three Pillar Strategy for Day Trading", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_Gold_Strategy_H1_Trades.csv"),
    ("Market Structure Scalping: Price Action & Trend Continuation", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_MSS_Backtest_Trades.csv"),
    ("Market Structure Scalping: Price Action & Trend Continuation", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_MSS_Backtest_Trades.csv"),
    ("The Multi-Time Frame Crypto Trend Trading Strategy", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_MTF_Trend_Backtest_Trades.csv"),
    ("The Multi-Time Frame Crypto Trend Trading Strategy", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_MTF_Trend_Backtest_Trades.csv"),
    ("The Mechanical 4-Hour Range Framework", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_NY_Range_Backtest_Trades.csv"),
    ("The Mechanical 4-Hour Range Framework", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_NY_Range_Backtest_Trades.csv"),
    ("Precision Price Action: 3-Step Profit Formula", "BTCUSD"): os.path.join(WORKSPACE_DIR, "BTCUSD_PPA_Backtest_Trades.csv"),
    ("Precision Price Action: 3-Step Profit Formula", "XAUUSD"): os.path.join(WORKSPACE_DIR, "XAUUSD_PPA_Backtest_Trades.csv"),
}

def parse_dates(df, col):
    if col not in df.columns:
        return None
    s = df[col]
    if np.issubdtype(s.dtype, np.number):
        return pd.to_datetime(s, unit='s' if s.mean() < 1e12 else 'ms')
    else:
        return pd.to_datetime(s)

def load_standardized_trades(filepath, strategy_name, symbol):
    if not os.path.exists(filepath):
        return None
    df = pd.read_csv(filepath)
    if len(df) == 0:
        return None
        
    df.columns = [c.lower().strip() for c in df.columns]
    
    entry_col = "entry_time" if "entry_time" in df.columns else ("time" if "time" in df.columns else df.columns[0])
    exit_col = "exit_time" if "exit_time" in df.columns else df.columns[1]
    
    res_df = pd.DataFrame()
    res_df["entry_time"] = parse_dates(df, entry_col)
    res_df["exit_time"] = parse_dates(df, exit_col)
    res_df["pnl"] = df["pnl"].astype(float)
    res_df["strategy"] = strategy_name
    res_df["symbol"] = symbol
    return res_df

def run_simulation(trades_df, start_equity=1000.0):
    sorted_trades = trades_df.sort_values("exit_time").reset_index(drop=True)
    equity = start_equity
    equity_curve = [equity]
    min_equity = start_equity
    peak = start_equity
    max_dd = 0.0
    max_dd_dollar = 0.0
    dd_date = None
    
    for _, row in sorted_trades.iterrows():
        pnl = row["pnl"]
        equity += pnl
        equity_curve.append(equity)
        
        if equity < min_equity:
            min_equity = equity
        if equity > peak:
            peak = equity
            
        dd = (equity - peak) / peak * 100.0
        if dd < max_dd:
            max_dd = dd
            dd_date = row["exit_time"]
            
        dd_dollar = peak - equity
        if dd_dollar > max_dd_dollar:
            max_dd_dollar = dd_dollar
            
    # Win rate and profit factor
    wins = sorted_trades[sorted_trades["pnl"] > 0]
    losses = sorted_trades[sorted_trades["pnl"] <= 0]
    win_rate = (len(wins) / len(sorted_trades)) * 100.0 if len(sorted_trades) > 0 else 0.0
    pf = wins["pnl"].sum() / (abs(losses["pnl"].sum()) + 1e-9)
    
    sorted_trades["date"] = sorted_trades["exit_time"].dt.date
    daily_pnl = sorted_trades.groupby("date")["pnl"].sum()
    all_dates = pd.date_range(start=daily_pnl.index.min(), end=daily_pnl.index.max(), freq='D')
    daily_pnl = daily_pnl.reindex(all_dates.date, fill_value=0.0)
    sharpe = (daily_pnl.mean() / (daily_pnl.std() + 1e-9)) * np.sqrt(252) if len(daily_pnl) > 1 else 0.0
    
    return {
        "trades": len(sorted_trades),
        "final_balance": round(equity, 2),
        "net_profit": round(equity - start_equity, 2),
        "return_pct": round(((equity - start_equity) / start_equity) * 100.0, 2),
        "min_equity": round(min_equity, 2),
        "peak_equity": round(peak, 2),
        "max_dd_pct": round(max_dd, 2),
        "max_dd_dollar": round(max_dd_dollar, 2),
        "dd_date": dd_date,
        "win_rate": round(win_rate, 2),
        "profit_factor": round(pf, 2),
        "sharpe": round(sharpe, 3)
    }

def main():
    print("Loading strategy registry Excel...")
    excel_path = os.path.join(WORKSPACE_DIR, "Master_Backtest_Registry.xlsx")
    if not os.path.exists(excel_path):
        print("ERROR: Master_Backtest_Registry.xlsx not found!")
        return
        
    xl = pd.ExcelFile(excel_path)
    df_registry = xl.parse('Master Strategy Registry')
    
    # Map strategies to their status and details
    registry_map = {}
    for _, row in df_registry.iterrows():
        name = row["Strategy Name"]
        symbol = row["Symbol"]
        status = str(row["Status"])
        registry_map[(name, symbol)] = status

    # Load all trades
    all_trades = []
    
    for (name, symbol), filepath in STRATEGY_FILES.items():
        # Get status from registry or default to Active
        status = registry_map.get((name, symbol), "Active")
        is_retired = "retired" in status.lower() or "unprofitable" in status.lower() or "safeguard" in status.lower()
        
        trades_df = load_standardized_trades(filepath, name, symbol)
        if trades_df is not None:
            # Let's see individual profitability
            net_pnl = trades_df["pnl"].sum()
            
            # Check if this strategy is selected for portfolio
            is_active_profitable = net_pnl > 10.0 and not is_retired
            
            trades_df["is_active_profitable"] = is_active_profitable
            trades_df["status"] = status
            trades_df["strategy_label"] = f"{symbol}_{name}"
            all_trades.append(trades_df)
            
    df_all = pd.concat(all_trades, ignore_index=True)
    
    # Active profitable strategies
    df_active = df_all[df_all["is_active_profitable"] == True].copy()
    
    # Identify AMT & Order Flow strategies
    amt_keywords = ["amt", "order flow"]
    is_amt = df_active["strategy"].str.lower().apply(lambda x: any(kw in x for kw in amt_keywords))
    
    df_with_amt = df_active.copy()
    df_without_amt = df_active[~is_amt].copy()
    
    print(f"Active & Profitable strategies: {df_active['strategy_label'].unique()}")
    print(f"AMT strategies identified: {df_active[is_amt]['strategy_label'].unique()}")
    
    # Run simulations
    res_with = run_simulation(df_with_amt, start_equity=1000.0)
    res_without = run_simulation(df_without_amt, start_equity=1000.0)
    
    print("\n--- RESULTS WITH AMT ---")
    for k, v in res_with.items():
        print(f"{k}: {v}")
        
    print("\n--- RESULTS WITHOUT AMT ---")
    for k, v in res_without.items():
        print(f"{k}: {v}")

    # Print markdown comparison table
    print("\nMarkdown Comparison:")
    md = f"""# Portfolio Performance Comparison: With vs. Without AMT Strategies
Starting Balance: **$1,000 USD**
Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This simulation compares the performance of the active portfolio on a **$1,000 USD** starting balance with and without the Auction Market Theory (AMT) and Order Flow strategies.

| Metric | With AMT (17 Strategies) | Without AMT (12 Strategies) | Difference |
| :--- | :---: | :---: | :---: |
| **Total Trades** | {res_with['trades']} | {res_without['trades']} | {res_without['trades'] - res_with['trades']} |
| **Win Rate** | {res_with['win_rate']}% | {res_without['win_rate']}% | {round(res_without['win_rate'] - res_with['win_rate'], 2)}% |
| **Profit Factor** | {res_with['profit_factor']} | {res_without['profit_factor']} | {round(res_without['profit_factor'] - res_with['profit_factor'], 2)} |
| **Sharpe Ratio** | {res_with['sharpe']} | {res_without['sharpe']} | {round(res_without['sharpe'] - res_with['sharpe'], 3)} |
| **Final Balance** | ${res_with['final_balance']:,} | ${res_without['final_balance']:,} | -${round(res_with['final_balance'] - res_without['final_balance'], 2):,} |
| **Net Profit** | ${res_with['net_profit']:,} | ${res_without['net_profit']:,} | -${round(res_with['net_profit'] - res_without['net_profit'], 2):,} |
| **Return %** | {res_with['return_pct']:,}% | {res_without['return_pct']:,}% | {round(res_without['return_pct'] - res_with['return_pct'], 2):,}% |
| **Max Drawdown %** | **{res_with['max_dd_pct']}%** | **{res_without['max_dd_pct']}%** | {round(res_without['max_dd_pct'] - res_with['max_dd_pct'], 2)}% |
| **Max Drawdown ($)** | ${res_with['max_dd_dollar']:,} | ${res_without['max_dd_dollar']:,} | -${round(res_with['max_dd_dollar'] - res_without['max_dd_dollar'], 2):,} |
| **Min Equity Reached** | ${res_with['min_equity']:,} | ${res_without['min_equity']:,} | ${round(res_without['min_equity'] - res_with['min_equity'], 2):,} |
| **Max DD Date** | {res_with['dd_date']} | {res_without['dd_date']} | - |
"""
    print(md)
    
    # Save comparison report to scratch and to artifact folder
    report_path = os.path.join(WORKSPACE_DIR, "scratch", "amt_comparison_report_1000.md")
    with open(report_path, "w") as f:
        f.write(md)
    print(f"\nSaved report to {report_path}")

if __name__ == "__main__":
    main()
