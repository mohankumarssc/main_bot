import sqlite3
import os

db_path = 'data/databases/trading_bot_data_GBPUSD.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get table names
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
print("Tables:", cursor.fetchall())

# Get schema of trades table
cursor.execute("PRAGMA table_info(trades);")
print("\nTrades schema:")
for col in cursor.fetchall():
    print(col)

# Get last 10 trades
cursor.execute("SELECT * FROM trades ORDER BY timestamp DESC LIMIT 10;")
print("\nLast 10 trades in GBPUSD:")
for r in cursor.fetchall():
    print(r)

conn.close()
