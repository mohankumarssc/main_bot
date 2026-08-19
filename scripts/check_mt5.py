"""Diagnostic: check MT5 positions and connection."""
import MetaTrader5 as mt5
import os

# --- Exness details ---
ACCOUNT = 279628404
PASSWORD = 'Ankit@2k21'
SERVER = 'Exness-MT5Trial8'

if not mt5.initialize():
    print("MT5 Initialization failed:", mt5.last_error())
    exit()

if not mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
    print("Failed login:", mt5.last_error())
    mt5.shutdown()
    exit()

print("Connected to MT5 successfully")
positions = mt5.positions_get()
print(f"Total open positions: {len(positions) if positions else 0}")
if positions:
    for p in positions:
        print(f"  Ticket: {p.ticket} | Symbol: {p.symbol} | Type: {'BUY' if p.type==0 else 'SELL'} | Lots: {p.volume} | Profit: {p.profit} USD")

# Test symbol_info and symbol_select for all symbols in main_bot config
forex_pairs = ["BTCUSD", "XAUUSD", "USDJPY", "USDCHF", "USDCAD", "GBPUSD", "AUDUSD", "NZDUSD", "EURUSD"]
print("\n=== Checking symbol availability & Market Watch status ===")
for sym in forex_pairs:
    selected = mt5.symbol_select(sym, True)
    info = mt5.symbol_info(sym)
    tick = mt5.symbol_info_tick(sym)
    bid = tick.bid if tick else "N/A"
    ask = tick.ask if tick else "N/A"
    visible = info.visible if info else "N/A"
    print(f"  {sym:8} | Select={selected} | Visible={visible} | Bid={bid} | Ask={ask}")

mt5.shutdown()
