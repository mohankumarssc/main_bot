import os
import glob
import pandas as pd
import numpy as np

WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
REPORT_OUTPUT = os.path.join(WORKSPACE_DIR, "scratch", "amt_analysis_report.md")

def analyze_file(filepath):
    filename = os.path.basename(filepath)
    df = pd.read_csv(filepath)
    
    if len(df) == 0:
        return {
            "filename": filename,
            "trades": 0,
            "win_rate": 0.0,
            "net_pnl": 0.0,
            "return_pct": 0.0,
            "profit_factor": 0.0,
            "max_dd": 0.0,
            "avg_trade": 0.0,
            "exit_reasons": {},
            "direction_stats": {},
            "avg_duration_mins": 0.0
        }
    
    # Calculate duration
    df["entry_time"] = pd.to_datetime(df["entry_time"])
    df["exit_time"] = pd.to_datetime(df["exit_time"])
    df["duration"] = (df["exit_time"] - df["entry_time"]).dt.total_seconds() / 60.0
    avg_duration = df["duration"].mean()
    
    # Basic Metrics
    total_trades = len(df)
    wins = df[df["pnl"] > 0]
    losses = df[df["pnl"] <= 0]
    win_rate = (len(wins) / total_trades) * 100.0 if total_trades > 0 else 0.0
    
    net_pnl = df["pnl"].sum()
    # Assume starting equity is 1000 or the first equity - first pnl
    start_equity = 1000.0
    return_pct = (net_pnl / start_equity) * 100.0
    
    gross_profit = wins["pnl"].sum()
    gross_loss = abs(losses["pnl"].sum())
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
    
    # Max Drawdown from the CSV drawdown column
    max_dd = df["drawdown"].min()
    
    # Average Trade PnL
    avg_trade = df["pnl"].mean()
    
    # Exit reasons breakdown
    exit_reasons = df["exit_reason"].value_counts().to_dict()
    exit_pcts = {k: f"{v} ({v/total_trades*100:.1f}%)" for k, v in exit_reasons.items()}
    
    # Direction breakdown
    dir_stats = {}
    for d in ["LONG", "SHORT"]:
        sub = df[df["direction"] == d]
        if len(sub) > 0:
            sub_wins = sub[sub["pnl"] > 0]
            dir_stats[d] = {
                "trades": len(sub),
                "win_rate": len(sub_wins) / len(sub) * 100.0,
                "pnl": sub["pnl"].sum()
            }
        else:
            dir_stats[d] = {"trades": 0, "win_rate": 0.0, "pnl": 0.0}
            
    return {
        "filename": filename,
        "trades": total_trades,
        "win_rate": win_rate,
        "net_pnl": net_pnl,
        "return_pct": return_pct,
        "profit_factor": profit_factor,
        "max_dd": max_dd,
        "avg_trade": avg_trade,
        "exit_reasons": exit_pcts,
        "direction_stats": dir_stats,
        "avg_duration_mins": avg_duration
    }

def main():
    print("Searching for AMT trade CSVs...")
    patterns = [
        "*AMT_Model_1_Trades.csv",
        "*AMT_Model_2_Trades.csv",
        "*AMT_Order_Flow_Trades.csv"
    ]
    
    filepaths = []
    for pattern in patterns:
        filepaths.extend(glob.glob(os.path.join(WORKSPACE_DIR, pattern)))
        
    # Remove duplicates and sort
    filepaths = sorted(list(set(filepaths)))
    
    if not filepaths:
        print("No trade files found.")
        return
        
    print(f"Found {len(filepaths)} files to analyze.")
    
    results = []
    for fp in filepaths:
        print(f"Analyzing {os.path.basename(fp)}...")
        results.append(analyze_file(fp))
        
    # Generate Markdown Report
    md = []
    md.append("# Auction Market Theory (AMT) Strategy Analysis Report")
    md.append(f"Generated on: 2026-06-05 (Local Time: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')})")
    md.append("\nThis report provides an in-depth analysis of the backtest trade results for **BTCUSD** and **XAUUSD** across different Auction Market Theory (AMT) models.")
    
    # Summary table
    md.append("\n## Performance Summary Table\n")
    md.append("| Strategy & Pair | Total Trades | Win Rate % | Net P&L ($) | Return % | Profit Factor | Max Drawdown % | Avg Trade ($) | Avg Duration |")
    md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    
    for r in results:
        # Format name from filename
        # e.g., BTCUSD_AMT_Model_2_Trades.csv -> BTCUSD Model 2
        name = r["filename"].replace("_Trades.csv", "").replace("_", " ")
        md.append(f"| **{name}** | {r['trades']} | {r['win_rate']:.2f}% | ${r['net_pnl']:.2f} | {r['return_pct']:.2f}% | {r['profit_factor']:.2f} | {r['max_dd']:.2f}% | ${r['avg_trade']:.2f} | {r['avg_duration_mins']:.1f} min |")
        
    md.append("\n---\n")
    
    # Detailed sections for each strategy
    md.append("## Detailed Performance Breakdown")
    
    for r in results:
        name = r["filename"].replace("_Trades.csv", "").replace("_", " ")
        md.append(f"\n### {name}")
        md.append(f"- **Total Net Profit:** ${r['net_pnl']:.2f} ({r['return_pct']:.2f}% return on $1,000)")
        md.append(f"- **Profit Factor:** {r['profit_factor']:.2f}")
        md.append(f"- **Max Peak-to-Trough Drawdown:** {r['max_dd']:.2f}%")
        md.append(f"- **Average Trade P&L:** ${r['avg_trade']:.2f}")
        md.append(f"- **Average Time Spent in Trade:** {r['avg_duration_mins']:.1f} minutes")
        
        # Directions
        md.append("\n**Long vs. Short Performance:**")
        for d, stats in r["direction_stats"].items():
            if stats["trades"] > 0:
                md.append(f"  * **{d}**: {stats['trades']} trades | Win Rate: {stats['win_rate']:.1f}% | Net Profit: ${stats['pnl']:.2f}")
            else:
                md.append(f"  * **{d}**: No trades taken.")
                
        # Exit reasons
        md.append("\n**Trade Exit Reasons (Metrics & Frequencies):**")
        if r["exit_reasons"]:
            for reason, freq in r["exit_reasons"].items():
                md.append(f"  * **{reason}**: {freq}")
        else:
            md.append("  * No exits logged.")
            
        md.append("\n---")
        
    # Key insights and recommendations
    md.append("\n## Key Insights & Strategy Comparisons")
    
    # Let's dynamically add some key observations
    md.append("\n### 1. BTCUSD vs. XAUUSD Performance")
    btc_res = [r for r in results if "BTCUSD" in r["filename"]]
    xau_res = [r for r in results if "XAUUSD" in r["filename"]]
    
    btc_profit = sum(r["net_pnl"] for r in btc_res)
    xau_profit = sum(r["net_pnl"] for r in xau_res)
    
    md.append(f"- **BTCUSD total net profit across analyzed strategies:** ${btc_profit:.2f}")
    md.append(f"- **XAUUSD total net profit across analyzed strategies:** ${xau_profit:.2f}")
    if btc_profit > xau_profit:
        md.append("- **Insight:** BTCUSD outperformed XAUUSD under the Auction Market Theory logic.")
    else:
        md.append("- **Insight:** XAUUSD outperformed BTCUSD under the Auction Market Theory logic.")
        
    md.append("\n### 2. Model 1 (Trend-Following) vs. Model 2 (Mean-Reverting)")
    m1_res = [r for r in results if "Model 1" in r["filename"] or "Model_1" in r["filename"]]
    m2_res = [r for r in results if "Model 2" in r["filename"] or "Model_2" in r["filename"]]
    
    m1_profit = sum(r["net_pnl"] for r in m1_res)
    m2_profit = sum(r["net_pnl"] for r in m2_res)
    
    md.append(f"- **Model 1 (Trend-Following/Imbalance) total profit:** ${m1_profit:.2f}")
    md.append(f"- **Model 2 (Mean-Reverting/Failed Breakout) total profit:** ${m2_profit:.2f}")
    if m1_profit > m2_profit:
        md.append("- **Insight:** The trend-following model (Model 1) was more profitable, suggesting stronger breakouts and trending dynamics in these pairs over the backtest period.")
    else:
        md.append("- **Insight:** The mean-reverting model (Model 2) was significantly more profitable. This indicates that most breakouts out of range bounds failed, making mean reversion to the Point of Control (POC) a highly effective trade type.")
        
    md.append("\n### 3. Drawdown and Risk Analysis")
    worst_dd_strat = min(results, key=lambda x: x["max_dd"])
    md.append(f"- **Maximum Drawdown Encountered:** {worst_dd_strat['max_dd']:.2f}% in **{worst_dd_strat['filename'].replace('_Trades.csv','').replace('_',' ')}**")
    
    # Save the report
    with open(REPORT_OUTPUT, "w") as f:
        f.write("\n".join(md))
        
    print(f"Report generated successfully at: {REPORT_OUTPUT}")

if __name__ == "__main__":
    main()
