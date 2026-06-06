import os
import duckdb

WORKSPACE_DIR = r"c:\Users\sanaskri\Desktop\main_bot\AI agents"
db_path = os.path.join(WORKSPACE_DIR, "trading_agents", "results", "simulated_trades.db")

if os.path.exists(db_path):
    print(f"Connecting to {db_path} with DuckDB...")
    con = duckdb.connect()
    con.execute("INSTALL sqlite;")
    con.execute("LOAD sqlite;")
    
    con.execute(f"ATTACH '{db_path}' AS sim (TYPE SQLITE);")
    
    # Query row count
    count = con.execute("SELECT COUNT(*) FROM sim.simulated_trades").fetchone()[0]
    print(f"Total simulated trades in DB: {count}")
    
    # Query summary group by strategy
    print("\n--- Trade Summary by Strategy ---")
    summary = con.execute("""
        SELECT 
            strategy_name, 
            symbol, 
            h4_filter, 
            COUNT(*) as trade_count,
            ROUND(SUM(pnl), 2) as total_pnl,
            ROUND(AVG(pnl), 4) as avg_pnl
        FROM sim.simulated_trades
        GROUP BY strategy_name, symbol, h4_filter
        ORDER BY total_pnl DESC
    """).df()
    print(summary)
    
    # Detach database
    con.execute("DETACH sim;")
else:
    print("Database simulated_trades.db not found!")
