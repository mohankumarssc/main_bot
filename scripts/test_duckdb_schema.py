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
db_path = os.path.join(WORKSPACE_DIR, "PATHS["xau_db"]")

con = duckdb.connect()
con.execute("INSTALL sqlite;")
con.execute("LOAD sqlite;")

# Attach database
con.execute(f"ATTACH '{db_path}' AS db_xau (TYPE SQLITE);")

print("--- Schemas ---")
print(con.execute("SELECT * FROM duckdb_schemas()").df())

print("\n--- Tables ---")
print(con.execute("SELECT * FROM duckdb_tables()").df())
