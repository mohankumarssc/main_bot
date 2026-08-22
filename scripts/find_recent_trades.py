import sqlite3
import os
import glob
from datetime import datetime

db_dir = 'data/databases'
db_files = glob.glob(os.path.join(db_dir, '*.db'))

print("Searching for trades since 2026-08-15 across all databases:")

all_trades = []

for db_file in db_files:
    symbol = os.path.basename(db_file).replace('trading_bot_data_', '').replace('.db', '')
    try:
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # Check if trades table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='trades';")
        if not cursor.fetchone():
            conn.close()
            continue
            
        cursor.execute("SELECT timestamp, signal, entry_price, stop_loss, take_profit, lot_size, result, profit, strategy_name, is_live FROM trades WHERE timestamp >= '2026-08-14' ORDER BY timestamp DESC;")
        rows = cursor.fetchall()
        for r in rows:
            all_trades.append((symbol, r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]))
        conn.close()
    except Exception as e:
        print(f"Error checking {symbol}: {e}")

# Sort by timestamp descending
all_trades.sort(key=lambda x: x[1], reverse=True)

print(f"Found {len(all_trades)} trades since 2026-08-14:")
for t in all_trades[:30]:
    print(f"Symbol: {t[0]:8} | Time: {t[1]:25} | Signal: {t[2]:4} | Entry: {t[3]:.5f} | SL: {t[4]:.5f} | TP: {t[5]:.5f} | Lots: {t[6]:.4f} | Result: {t[7]} | Profit: {t[8]} | Strategy: {t[9]} | Live: {t[10]}")
