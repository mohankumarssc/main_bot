import os
import sys
import pandas as pd

# Ensure parent directory is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main_bot

def test_all_connections():
    test_cases = {
        'BTCUSD': ['M1', 'M5', 'M15', 'M30', 'H1', 'H4'],
        'XAUUSD': ['M1', 'M5', 'M15', 'M30', 'H1', 'H4'],
        'DXY': ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']
    }
    
    all_ok = True
    print("=" * 70)
    print("RUNNING DYNAMIC CSV DATA LINKAGE VERIFICATION")
    print("=" * 70)
    
    for sym, tfs in test_cases.items():
        print(f"\n[Testing Symbol: {sym}]")
        try:
            bot = main_bot.SmartTradingBot(sym)
            for tf in tfs:
                df = bot.get_recent_data(tf)
                if df is not None:
                    print(f"  OK: {tf:3s} -> SUCCESS: {len(df)} rows. Range: {df['time'].iloc[0]} to {df['time'].iloc[-1]}")
                else:
                    print(f"  ERR: {tf:3s} -> FAILED (Could not retrieve data)")
                    all_ok = False
        except Exception as e:
            print(f"  ERR: Symbol {sym} failed initialization: {e}")
            all_ok = False
            
    print("\n" + "=" * 70)
    print("FINAL INTEGRATION STATUS:", "ALL PASSED!" if all_ok else "SOME FAILED!")
    print("=" * 70)

if __name__ == "__main__":
    test_all_connections()
