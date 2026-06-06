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
db_files = [
    "PATHS["btc_db"]",
    "PATHS["xau_db"]",
    "PATHS["dxy_db"]"
]

def inspect_databases():
    con = duckdb.connect()
    con.execute("INSTALL sqlite;")
    con.execute("LOAD sqlite;")
    
    print("=== DUCKDB SQLITE DATABASE INSPECTION ===\n")
    
    for db_name in db_files:
        db_path = os.path.join(WORKSPACE_DIR, db_name)
        if not os.path.exists(db_path):
            print(f"Database {db_name} not found at {db_path}\n")
            continue
            
        print(f"--- Database: {db_name} ---")
        try:
            alias = db_name.replace(".db", "").replace("trading_bot_data_", "db_")
            con.execute(f"ATTACH '{db_path}' AS {alias} (TYPE SQLITE);")
            
            # Query tables from duckdb_tables() catalog
            tables_df = con.execute(f"SELECT table_name FROM duckdb_tables() WHERE database_name = '{alias}'").df()
            
            if tables_df.empty:
                print("  No tables found.")
            else:
                for idx, row in tables_df.iterrows():
                    table_name = row["table_name"]
                    # Get row count
                    count_res = con.execute(f"SELECT COUNT(*) FROM {alias}.{table_name}").fetchone()[0]
                    print(f"  Table: {table_name} | Rows: {count_res}")
                    
                    # Show columns
                    columns_res = con.execute(f"PRAGMA table_info('{alias}.{table_name}')").fetchall()
                    cols_str = ", ".join([f"{col[1]} ({col[2]})" for col in columns_res])
                    print(f"    Columns: {cols_str}")
                    
                    # Print sample rows if there are rows
                    if count_res > 0:
                        sample = con.execute(f"SELECT * FROM {alias}.{table_name} LIMIT 2").df()
                        print("    Sample Rows:")
                        print(sample.to_string(index=False, header=True))
                        print()
                        
            # Detach db
            con.execute(f"DETACH {alias};")
        except Exception as e:
            print(f"  Error inspecting {db_name}: {e}")
        print("-" * 40 + "\n")

if __name__ == "__main__":
    inspect_databases()
