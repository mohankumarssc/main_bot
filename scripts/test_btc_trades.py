import os
import sys
import datetime

# Ensure parent directory is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main_bot

def test_btc():
    print("=" * 80)
    print("BTCUSD ACTIVE STRATEGY & TRADE EVALUATION TEST")
    print("=" * 80)
    
    try:
        bot = main_bot.SmartTradingBot("BTCUSD")
        
        # 1. Load active strategies
        print("\n1. Loading Live Strategies:")
        active_strategies, active_regime, active_risk = bot.load_live_strategies()
        if not active_strategies:
            print("  No active strategies found!")
            return
        print(f"  Loaded {len(active_strategies)} dynamic strategies from optimized_config.json")
        for i, strat in enumerate(active_strategies, 1):
            print(f"    {i}. {strat.get('rule_name')} | Timeframe: {strat.get('timeframe')} | Direction: {strat.get('direction')}")
            
        # 2. Check data availability and calculate indicators
        print("\n2. Scanning timeframes for BTCUSD:")
        timeframes = list(set([strat.get("timeframe") for strat in active_strategies]))
        for tf in timeframes:
            df = bot.get_recent_data(tf)
            if df is not None:
                print(f"  - Timeframe {tf}: Successfully loaded {len(df)} bars. Last bar time: {df['time'].iloc[-1]}")
                df_ind = bot.calculate_indicators_dynamic(df)
                # Print indicator summary
                last_row = df_ind.iloc[-1]
                print(f"    Close: {last_row['close']:.2f} | RSI-14: {last_row['rsi_14']:.2f} | ATR-14: {last_row['atr_14']:.4f}")
            else:
                print(f"  - Timeframe {tf}: Failed to load data!")

        # 3. Evaluate dynamic AI signals
        print("\n3. Evaluating Dynamic AI Trade Generation:")
        trade = bot.generate_signal_with_ai()
        if trade:
            print(f"  SUCCESS: Generated dynamic signal!")
            print(f"    Signal: {trade.signal}")
            print(f"    Entry Price: {trade.entry_price:.2f}")
            print(f"    SL: {trade.stop_loss:.2f} | TP: {trade.take_profit:.2f}")
            print(f"    Sizing: {trade.lot_size} lots")
        else:
            print("  No dynamic AI trade signal generated (conditions not met, ML threshold not met, or cooldown active).")
            
        # 4. Evaluate Custom Strategy plugins
        print("\n4. Evaluating Custom Strategy Plugins:")
        print(f"  Loaded {len(bot.custom_strategies)} custom strategy plugins:")
        for cs in bot.custom_strategies:
            print(f"    - {cs.name}")
            
        custom_trade = bot.generate_signal_custom_strategies()
        if custom_trade:
            print(f"  SUCCESS: Generated custom plugin signal!")
            print(f"    Signal: {custom_trade.signal}")
            print(f"    Entry Price: {custom_trade.entry_price:.2f}")
            print(f"    SL: {custom_trade.stop_loss:.2f} | TP: {custom_trade.take_profit:.2f}")
            print(f"    Sizing: {custom_trade.lot_size} lots")
        else:
            print("  No custom strategy plugin trade signal generated.")

        print("\nVerification completed successfully!")

    except Exception as e:
        print(f"Error executing BTC check: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_btc()
