"""Script to fetch MT5 deal history and perform MAE/MFE (excursion) analysis for recent trades only (since Aug 17)."""
import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import datetime
import warnings

warnings.filterwarnings('ignore')

# Exness Account Details
ACCOUNT = 279628404
PASSWORD = 'Ankit@2k21'
SERVER = 'Exness-MT5Trial8'

def main():
    if not mt5.initialize():
        print("MT5 Initialization failed:", mt5.last_error())
        return

    if not mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
        print("Failed login:", mt5.last_error())
        mt5.shutdown()
        return

    print("Connected to MT5 successfully")

    # Fetch history since August 17
    utc_to = datetime.datetime.now(datetime.timezone.utc)
    utc_from = datetime.datetime(2026, 8, 17, 0, 0, 0, tzinfo=datetime.timezone.utc)
    
    deals = mt5.history_deals_get(utc_from, utc_to)
    if not deals:
        print("No deals found since August 17.")
        mt5.shutdown()
        return

    print(f"Retrieved {len(deals)} deals from history since August 17.")

    # Group deals by Position ID
    positions_history = {}
    for d in deals:
        pos_id = d.position_id
        if pos_id not in positions_history:
            positions_history[pos_id] = []
        positions_history[pos_id].append(d)

    completed_trades = []

    for pos_id, pos_deals in positions_history.items():
        if len(pos_deals) < 2:
            continue
        
        pos_deals.sort(key=lambda x: x.time)
        entry_deal = pos_deals[0]
        exit_deal = pos_deals[-1]
        
        # We want completed trades (entry IN and exit OUT)
        if entry_deal.entry != mt5.DEAL_ENTRY_IN or exit_deal.entry != mt5.DEAL_ENTRY_OUT:
            continue

        symbol = entry_deal.symbol
        direction = "BUY" if entry_deal.type == mt5.DEAL_TYPE_BUY else "SELL"
        lots = entry_deal.volume
        entry_time = datetime.datetime.fromtimestamp(entry_deal.time, datetime.timezone.utc)
        exit_time = datetime.datetime.fromtimestamp(exit_deal.time, datetime.timezone.utc)
        entry_price = entry_deal.price
        exit_price = exit_deal.price
        
        profit = sum(d.profit for d in pos_deals)
        commission = sum(d.commission for d in pos_deals)
        swap = sum(d.swap for d in pos_deals)
        comment = entry_deal.comment

        completed_trades.append({
            "pos_id": pos_id,
            "symbol": symbol,
            "direction": direction,
            "lots": lots,
            "entry_time": entry_time,
            "exit_time": exit_time,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "profit": profit,
            "commission": commission,
            "swap": swap,
            "comment": comment
        })

    # Sort trades by entry time descending
    completed_trades.sort(key=lambda x: x["entry_time"], reverse=True)
    print(f"Grouped into {len(completed_trades)} completed trades.\n")

    print("Analyzing each trade's price excursion (MFE / MAE) during its lifetime...")
    analyzed_trades = []

    for t in completed_trades:
        symbol = t["symbol"]
        entry_time = t["entry_time"]
        exit_time = t["exit_time"]
        direction = t["direction"]
        entry_price = t["entry_price"]
        exit_price = t["exit_price"]

        # Request M1 rates for exact price action during trade duration
        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, entry_time - datetime.timedelta(minutes=1), exit_time + datetime.timedelta(minutes=1))
        
        mfe_price = entry_price
        mae_price = entry_price
        mfe_pips = 0.0
        mae_pips = 0.0

        if rates is not None and len(rates) > 0:
            df_rates = pd.DataFrame(rates)
            df_rates['time'] = pd.to_datetime(df_rates['time'], unit='s', utc=True)
            
            df_trade_life = df_rates[(df_rates['time'] >= entry_time) & (df_rates['time'] <= exit_time)]
            
            if len(df_trade_life) > 0:
                highs = df_trade_life['high'].values
                lows = df_trade_life['low'].values
                
                if direction == "BUY":
                    mfe_price = np.max(highs)
                    mae_price = np.min(lows)
                    mfe_dist = mfe_price - entry_price
                    mae_dist = entry_price - mae_price
                else:
                    mfe_price = np.min(lows)
                    mae_price = np.max(highs)
                    mfe_dist = entry_price - mfe_price
                    mae_dist = mae_price - entry_price

                if "JPY" in symbol:
                    pip_size = 0.01
                elif symbol == "XAUUSD":
                    pip_size = 0.1
                else:
                    pip_size = 0.0001

                mfe_pips = mfe_dist / pip_size
                mae_pips = mae_dist / pip_size
        
        t["mfe_pips"] = mfe_pips
        t["mae_pips"] = mae_pips
        analyzed_trades.append(t)

    # Output analysis in a markdown table format
    print("\n=== MAE / MFE EXCURSION REPORT ===")
    print("| Symbol | Dir | Lots | Entry Time (UTC) | Exit Time (UTC) | Entry Px | Exit Px | Net PnL ($) | MFE (pips) | MAE (pips) | Commission ($) | Comment |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for t in analyzed_trades:
        net_pnl = t["profit"] + t["commission"] + t["swap"]
        print(f"| {t['symbol']} | {t['direction']} | {t['lots']:.2f} | {t['entry_time'].strftime('%m-%d %H:%M')} | {t['exit_time'].strftime('%m-%d %H:%M')} | {t['entry_price']:.5f} | {t['exit_price']:.5f} | {net_pnl:.2f} | {t['mfe_pips']:.1f} | {t['mae_pips']:.1f} | {t['commission']:.2f} | {t['comment']} |")

    mt5.shutdown()

if __name__ == "__main__":
    main()
