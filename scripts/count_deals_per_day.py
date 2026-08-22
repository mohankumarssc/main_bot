import MetaTrader5 as mt5
import datetime
from collections import Counter

# Exness Account Details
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

utc_to = datetime.datetime.now(datetime.timezone.utc)
utc_from = utc_to - datetime.timedelta(days=10)

deals = mt5.history_deals_get(utc_from, utc_to)
print(f"Total deals: {len(deals) if deals else 0}")
if deals:
    dates = []
    for d in deals:
        dt = datetime.datetime.fromtimestamp(d.time, datetime.timezone.utc)
        dates.append(dt.strftime("%Y-%m-%d"))
    counts = Counter(dates)
    print("\nDeals per day:")
    for date, count in sorted(counts.items()):
        print(f"  {date}: {count} deals")
else:
    print("No deals found.")

mt5.shutdown()
