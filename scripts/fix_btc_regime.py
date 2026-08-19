"""Fix BTCUSD regime/risk mismatch in optimized_config.json."""
import json

cfg = 'C:/Users/sanaskri/Desktop/main_bot/data/live/optimized_config.json'
with open(cfg) as f:
    data = json.load(f)

# BTCUSD: regime='TREND' never matches 'TREND_LOW_VOL' or 'TREND_HIGH_VOL'
# Fix: set to TREND_LOW_VOL (matches 2 strategies in SCALPING + DAY_TRADING)
data['BTCUSD']['gemini_regime'] = 'TREND_LOW_VOL'
# Risk 'MEDIUM' causes normaliser to look for 'MEDIUM_RISK' bucket which has 0 strategies
# Fix: set to LOW_RISK (all BTCUSD strategies are under LOW_RISK)
data['BTCUSD']['gemini_risk_level'] = 'LOW_RISK'

print("BTCUSD fixed => regime=TREND_LOW_VOL | risk=LOW_RISK")
print("Strategies that will now match:")
for style, sg in data['BTCUSD'].items():
    if not isinstance(sg, dict):
        continue
    rg = sg.get('LOW_RISK', {})
    if not isinstance(rg, dict):
        continue
    for reg_k, strat in rg.items():
        if isinstance(strat, dict) and 'rule_name' in strat:
            if 'TREND_LOW_VOL' in reg_k.upper():
                rn = strat['rule_name']
                print(f"  OK: {style} | LOW_RISK | {reg_k} => {rn}")

with open(cfg, 'w') as f:
    json.dump(data, f, indent=2)
print("\nConfig saved successfully.")
