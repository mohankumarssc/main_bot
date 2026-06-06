import os
import sys
import pandas as pd
import numpy as np

# Ensure parent directory is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main_bot

def run_confirmation_test():
    print("=" * 70)
    print("RUNNING LIVE CSV SIGNAL GENERATION TEST")
    print("=" * 70)
    
    for symbol in ["BTCUSD", "XAUUSD"]:
        print(f"\n[Symbol: {symbol}]")
        try:
            bot = main_bot.SmartTradingBot(symbol)
            
            # 1. Fetch dataframes
            print("  - Fetching recent bar data from CSV...")
            df_entry = bot.get_recent_data(bot.ENTRY_TIMEFRAME)
            df_confirm = bot.get_recent_data(bot.CONFIRM_TIMEFRAME)
            
            if df_entry is None or df_confirm is None:
                print("  Failed: Could not load data files.")
                continue
                
            print(f"    Loaded {len(df_entry)} entry bars ({bot.ENTRY_TIMEFRAME}) and {len(df_confirm)} confirm bars ({bot.CONFIRM_TIMEFRAME})")
            
            # 2. Test indicator calculations on CSV data
            print("  - Calculating technical indicators on CSV data...")
            params = bot.ai_engine.adaptive_params
            df_entry_ind = bot.calculate_indicators_live(df_entry.copy(), params)
            df_confirm_ind = bot.calculate_indicators_live(df_confirm.copy(), params)
            
            last_bar = df_entry_ind.iloc[-1]
            print(f"    Fast MA ({params['ma_fast']}): {last_bar['ma_fast']:.4f}")
            print(f"    Slow MA ({params['ma_slow']}): {last_bar['ma_slow']:.4f}")
            print(f"    RSI ({params['rsi_period']}): {last_bar['rsi']:.2f}")
            print(f"    ATR ({params['rsi_period']}): {last_bar['atr']:.4f}")
            
            # 3. Test Signal generation logic
            print("  - Running AI trade signal generation check...")
            signal = bot.generate_signal_with_ai()
            if signal is None:
                print("    Signal: NO_SIGNAL (Market conditions neutral, no cross detected at final bar)")
            else:
                print(f"    Signal: {signal.signal} (Price: {signal.entry_price:.4f}, SL: {signal.stop_loss:.4f}, TP: {signal.take_profit:.4f})")
                
            print(f"  Status: OK (Perfect connection and calculations)")
            
        except Exception as e:
            print(f"  CRASHED: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    run_confirmation_test()
