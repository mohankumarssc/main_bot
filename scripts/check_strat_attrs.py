import json

with open('data/live/optimized_config.json') as f:
    data = json.load(f)

for sym in ['USDJPY', 'USDCHF', 'NZDUSD', 'EURUSD']:
    print('=== Symbol:', sym)
    for style, sg in data[sym].items():
        if not isinstance(sg, dict):
            continue
        for risk, rg in sg.items():
            if not isinstance(rg, dict):
                continue
            for reg, strat in rg.items():
                rule_name = strat.get("rule_name")
                is_custom = strat.get("is_custom_plugin")
                has_conds = "conditions" in strat
                print(f"  {style} | {risk} | {reg}: {rule_name} | is_custom={is_custom} | has_conditions={has_conds}")
