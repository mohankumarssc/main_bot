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

import sqlite3, os
path = r"C:\Users\sanaskri\Desktop\main_bot\AI agents\PATHS["xau_db"]"
conn = sqlite3.connect(path)
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print("Tables:", tables)
for t in tables:
    cols = conn.execute(f"PRAGMA table_info({t})").fetchall()
    print(f"\n{t} columns:", [c[1] for c in cols])
conn.close()
