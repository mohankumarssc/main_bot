import os
import csv

workspace = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
history = os.path.join(workspace, "trading_agents", "results", "history")

all_strategy_files = {
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)": os.path.join(history, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"),
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter": os.path.join(history, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"),
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)": os.path.join(history, "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"),
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter": os.path.join(history, "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_YES_Trades.csv"),
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)": os.path.join(history, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"),
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter": os.path.join(history, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"),
    "XAUUSD_The Mechanical 4-Hour Range Framework": os.path.join(workspace, "XAUUSD_NY_Range_Backtest_Trades.csv"),
    "XAUUSD_Precision Price Action: 3-Step Profit Formula": os.path.join(workspace, "XAUUSD_PPA_Backtest_Trades.csv"),
    "BTCUSD_Precision Price Action: 3-Step Profit Formula": os.path.join(workspace, "BTCUSD_PPA_Backtest_Trades.csv"),
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy": os.path.join(workspace, "BTCUSD_MTF_Trend_Backtest_Trades.csv"),
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy": os.path.join(workspace, "XAUUSD_MTF_Trend_Backtest_Trades.csv"),
    "BTCUSD_9 and 15 EMA Scalping Strategy": os.path.join(workspace, "BTCUSD_9_15_EMA_Scalping_Trades.csv"),
    "XAUUSD_9 and 15 EMA Scalping Strategy": os.path.join(workspace, "XAUUSD_9_15_EMA_Scalping_Trades.csv"),
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)": os.path.join(workspace, "XAUUSD_AMT_Order_Flow_Trades.csv"),
    "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)": os.path.join(workspace, "BTCUSD_AMT_Order_Flow_Trades.csv"),
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)": os.path.join(workspace, "BTCUSD_AMT_Model_1_Trades.csv"),
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)": os.path.join(workspace, "XAUUSD_AMT_Model_1_Trades.csv"),
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)": os.path.join(workspace, "BTCUSD_AMT_Model_2_Trades.csv"),
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)": os.path.join(workspace, "XAUUSD_AMT_Model_2_Trades.csv"),
}

results = []

for key, filepath in all_strategy_files.items():
    if not os.path.exists(filepath):
        print(f"Warning: File not found: {filepath}")
        continue
        
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            continue
            
        header_lower = [col.lower().strip() for col in header]
        pnl_idx = -1
        for idx, col in enumerate(header_lower):
            if col == 'pnl':
                pnl_idx = idx
                break
        
        if pnl_idx == -1:
            print(f"Warning: 'pnl' column not found in {filepath}")
            continue
            
        all_pnl = []
        for row in reader:
            if not row or len(row) <= pnl_idx:
                continue
            try:
                val = float(row[pnl_idx])
                all_pnl.append(val)
            except ValueError:
                continue
                
        total_trades = len(all_pnl)
        if total_trades == 0:
            continue
            
        wins = 0
        losses = 0
        gross_profit = 0.0
        gross_loss = 0.0
        net_profit = sum(all_pnl)
        
        for p in all_pnl:
            if p > 0:
                wins += 1
                gross_profit += p
            else:
                losses += 1
                gross_loss += abs(p)
                
        win_rate = (wins / total_trades) * 100.0
        avg_pnl = net_profit / total_trades
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 999.0
        
        # Calculate Max Drawdown based on $1000 starting equity
        equity = 1000.0
        peak = 1000.0
        max_dd = 0.0
        for p in all_pnl:
            equity += p
            if equity > peak:
                peak = equity
            dd = (equity - peak) / peak * 100.0
            if dd < max_dd:
                max_dd = dd
                
        parts = key.split('_', 1)
        symbol = parts[0]
        strat_name = parts[1]
        
        results.append({
            'symbol': symbol,
            'strategy': strat_name,
            'trades': total_trades,
            'win_rate': win_rate,
            'net_profit': net_profit,
            'avg_profit': avg_pnl,
            'profit_factor': profit_factor,
            'max_dd': max_dd
        })

# Sort results by symbol, then strategy name
results.sort(key=lambda x: (x['symbol'], x['strategy']))

md = """# Complete Strategy Scorecard (Individual Results)
Starting Balance: **$1,000 USD** per strategy

Below is the complete scorecard for all 18 strategy configurations, calculated directly from their backtest trade log CSVs.

| Symbol | Strategy Name | Trades | Win Rate % | Net Profit | Avg Profit/Trade | Profit Factor | Max Drawdown % |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
"""

for r in results:
    symbol = r['symbol']
    strat = r['strategy']
    trades = r['trades']
    wr = f"{r['win_rate']:.2f}%"
    
    profit_val = r['net_profit']
    profit = f"${profit_val:.2f}" if profit_val >= 0 else f"-${abs(profit_val):.2f}"
    
    avg_val = r['avg_profit']
    avg = f"${avg_val:.2f}" if avg_val >= 0 else f"-${abs(avg_val):.2f}"
    
    pf = f"{r['profit_factor']:.2f}"
    dd = f"{r['max_dd']:.2f}%"
    
    md += f"| {symbol} | {strat} | {trades} | {wr} | **{profit}** | {avg} | {pf} | {dd} |\n"

scratch_md_path = os.path.join(workspace, "scratch", "all_strategies_scorecard.md")
with open(scratch_md_path, 'w', encoding='utf-8') as f:
    f.write(md)

artifact_dir = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\9c09e5e8-76bb-4adc-ad28-ab2e58011ac1"
artifact_md_path = os.path.join(artifact_dir, "all_strategies_scorecard.md")
if os.path.exists(artifact_dir):
    with open(artifact_md_path, 'w', encoding='utf-8') as f:
        f.write(md)
    print(f"Successfully wrote scorecard to both scratch and artifact directories.")
else:
    print(f"Warning: Artifact directory does not exist: {artifact_dir}")

# Print simple table output for stdout verification
print(f"{'Symbol':<8} | {'Strategy':<50} | {'Trades':<6} | {'WinRate':<7} | {'NetProfit':<10} | {'AvgProfit':<10} | {'PF':<5} | {'MaxDD':<8}")
print("-" * 115)
for r in results:
    profit_str = f"${r['net_profit']:.2f}" if r['net_profit'] >= 0 else f"-${abs(r['net_profit']):.2f}"
    avg_str = f"${r['avg_profit']:.2f}" if r['avg_profit'] >= 0 else f"-${abs(r['avg_profit']):.2f}"
    print(f"{r['symbol']:<8} | {r['strategy'][:50]:<50} | {r['trades']:<6} | {r['win_rate']:.2f}% | {profit_str:<10} | {avg_str:<10} | {r['profit_factor']:.2f} | {r['max_dd']:.2f}%")
