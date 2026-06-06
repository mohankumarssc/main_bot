import json
import os

path = r"c:\Users\sanaskri\Desktop\main_bot\AI agents\trading_agents\results\mined_rules.json"
with open(path, "r") as f:
    rules = json.load(f)

# Group rules by (symbol, timeframe)
grouped = {}
for rule in rules:
    sym = rule.get("symbol")
    tf = rule.get("timeframe")
    key = (sym, tf)
    if key not in grouped:
        grouped[key] = []
    grouped[key].append(rule)

for key, r_list in sorted(grouped.items()):
    sym, tf = key
    if tf not in ["M5", "M15"]:
        continue
    print(f"Symbol: {sym} | Timeframe: {tf} | Total Rules: {len(r_list)}")
    # Sort by support
    sorted_r = sorted(r_list, key=lambda x: x.get("support", 0), reverse=True)
    print("  Top 5 rules by Support:")
    for r in sorted_r[:5]:
        print(f"    - Name: {r['rule_name']}")
        print(f"      Win Rate Est: {r['win_rate_estimate']}% | Support: {r.get('support')} | Risk: {r.get('risk_level')} | Direction: {r['direction']}")
        print(f"      Conditions: {r['conditions']}")
        print(f"      ATR TP: {r.get('atr_tp_mult')} | ATR SL: {r.get('atr_sl_mult')} | Horizon: {r.get('horizon')}")
