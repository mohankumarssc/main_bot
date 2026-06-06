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
import duckdb

WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
db_files = {
    "BTCUSD": "PATHS["btc_db"]",
    "XAUUSD": "PATHS["xau_db"]"
}

def analyze_trades_in_db():
    con = duckdb.connect()
    con.execute("INSTALL sqlite;")
    con.execute("LOAD sqlite;")
    
    report = []
    report.append("# DuckDB Database Trade Performance Analysis Report")
    report.append("This report analyzes the recorded live/historical trades logged in the local SQLite databases using SQL queries via DuckDB.")
    
    for symbol, db_name in db_files.items():
        db_path = os.path.join(WORKSPACE_DIR, db_name)
        if not os.path.exists(db_path):
            continue
            
        alias = f"db_{symbol.lower()}"
        con.execute(f"ATTACH '{db_path}' AS {alias} (TYPE SQLITE);")
        
        # Verify if trades table exists
        tables = con.execute(f"SELECT table_name FROM duckdb_tables() WHERE database_name = '{alias}' AND table_name = 'trades'").fetchall()
        if not tables:
            con.execute(f"DETACH {alias};")
            continue
            
        report.append(f"\n## Performance Analysis for **{symbol}**")
        
        # 1. Overall Statistics
        total_stats = con.execute(f"""
            SELECT 
                COUNT(*) as total_trades,
                SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN result = 'LOSS' THEN 1 ELSE 0 END) as losses,
                ROUND(AVG(duration), 1) as avg_duration_bars,
                ROUND(SUM(profit), 2) as net_profit,
                ROUND(SUM(CASE WHEN profit > 0 THEN profit ELSE 0 END), 2) as gross_profit,
                ROUND(SUM(CASE WHEN profit < 0 THEN ABS(profit) ELSE 0 END), 2) as gross_loss
            FROM {alias}.main.trades
        """).df()
        
        stats = total_stats.iloc[0]
        total = int(stats['total_trades'])
        wins = int(stats['wins'])
        losses = int(stats['losses'])
        win_rate = (wins / total * 100.0) if total > 0 else 0.0
        profit_factor = stats['gross_profit'] / stats['gross_loss'] if stats['gross_loss'] > 0 else (999.0 if stats['gross_profit'] > 0 else 0.0)
        
        report.append(f"- **Total Trades:** {total}")
        report.append(f"- **Win Rate:** {win_rate:.2f}% ({wins} wins, {losses} losses)")
        report.append(f"- **Net Profit:** ${stats['net_profit']:.2f}")
        report.append(f"- **Profit Factor:** {profit_factor:.2f}")
        report.append(f"- **Average Trade Duration:** {stats['avg_duration_bars']} bars")
        
        # 2. Performance by BUY / SELL
        report.append("\n### Directional Performance (BUY vs. SELL)")
        dir_df = con.execute(f"""
            SELECT 
                signal as direction,
                COUNT(*) as count,
                ROUND(SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as win_rate_pct,
                ROUND(SUM(profit), 2) as net_profit,
                ROUND(AVG(duration), 1) as avg_duration_bars
            FROM {alias}.main.trades
            GROUP BY signal
        """).df()
        
        report.append(dir_df.to_markdown(index=False))
        
        # 3. Performance by Volatility Regime
        report.append("\n### Volatility Regime Performance")
        vol_df = con.execute(f"""
            SELECT 
                volatility_regime,
                COUNT(*) as count,
                ROUND(SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as win_rate_pct,
                ROUND(SUM(profit), 2) as net_profit,
                ROUND(AVG(volatility), 5) as avg_volatility
            FROM {alias}.main.trades
            GROUP BY volatility_regime
        """).df()
        
        report.append(vol_df.to_markdown(index=False))
        
        # 4. Average Indicators for Wins vs. Losses
        report.append("\n### Indicator Profiles (Wins vs. Losses)")
        ind_df = con.execute(f"""
            SELECT 
                result,
                COUNT(*) as count,
                ROUND(AVG(rsi), 2) as avg_rsi,
                ROUND(AVG(atr), 4) as avg_atr,
                ROUND(AVG(spread), 2) as avg_spread,
                ROUND(AVG(price_momentum), 4) as avg_momentum
            FROM {alias}.main.trades
            GROUP BY result
        """).df()
        
        report.append(ind_df.to_markdown(index=False))
        
        # 5. Day of Week Analysis
        report.append("\n### Performance by Day of Week (0=Monday, 6=Sunday)")
        day_df = con.execute(f"""
            SELECT 
                day_of_week,
                COUNT(*) as count,
                ROUND(SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as win_rate_pct,
                ROUND(SUM(profit), 2) as net_profit
            FROM {alias}.main.trades
            GROUP BY day_of_week
            ORDER BY day_of_week
        """).df()
        
        report.append(day_df.to_markdown(index=False))
        
        report.append("\n" + "="*50 + "\n")
        
        # Detach database
        con.execute(f"DETACH {alias};")
        
    # Write report file
    report_output_path = os.path.join(WORKSPACE_DIR, "scratch", "db_trade_analysis_report.md")
    with open(report_output_path, "w") as f:
        f.write("\n".join(report))
        
    print(f"Database trade report generated at: {report_output_path}")

if __name__ == "__main__":
    analyze_trades_in_db()
