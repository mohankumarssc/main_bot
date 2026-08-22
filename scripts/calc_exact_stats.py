import MetaTrader5 as mt5
import datetime

ACCOUNT = 279628404
PASSWORD = 'Ankit@2k21'
SERVER = 'Exness-MT5Trial8'

if not mt5.initialize():
    print("MT5 Init failed")
    exit()

mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER)

utc_to = datetime.datetime.now(datetime.timezone.utc)
utc_from = datetime.datetime(2026, 8, 17, 0, 0, 0, tzinfo=datetime.timezone.utc)
deals = mt5.history_deals_get(utc_from, utc_to)

positions = {}
for d in deals:
    pid = d.position_id
    if pid not in positions:
        positions[pid] = []
    positions[pid].append(d)

completed = []
for pid, pdeals in positions.items():
    if len(pdeals) >= 2:
        pdeals.sort(key=lambda x: x.time)
        if pdeals[0].entry == mt5.DEAL_ENTRY_IN and pdeals[-1].entry == mt5.DEAL_ENTRY_OUT:
            profit = sum(d.profit for d in pdeals)
            comm = sum(d.commission for d in pdeals)
            swap = sum(d.swap for d in pdeals)
            net = profit + comm + swap
            completed.append(net)

wins = [n for n in completed if n > 0]
losses = [n for n in completed if n <= 0]

print(f"Total trades since Aug 17: {len(completed)}")
print(f"Wins count: {len(wins)}")
if wins:
    print(f"Avg Win: {sum(wins)/len(wins):.4f} USD")
    print(f"Max Win: {max(wins):.4f} USD")
print(f"Losses count: {len(losses)}")
if losses:
    print(f"Avg Loss: {sum(losses)/len(losses):.4f} USD")
    print(f"Max Loss: {min(losses):.4f} USD")
print(f"Total Net profit: {sum(completed):.4f} USD")

mt5.shutdown()
