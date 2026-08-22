import json

with open('data/live/optimized_config.json') as f:
    data = json.load(f)

for sym in ['BTCUSD', 'XAUUSD']:
    print(f"=== {sym} ===")
    reg = data[sym].get("gemini_regime")
    risk = data[sym].get("gemini_risk_level")
    print(f"  gemini_regime   : {reg}")
    print(f"  gemini_risk     : {risk}")
    for style, sg in data[sym].items():
        if not isinstance(sg, dict):
            continue
        for risk_k, rg in sg.items():
            if not isinstance(rg, dict):
                continue
            for regime_k, strat in rg.items():
                d = strat.get("direction", "?")
                rn = strat.get("rule_name", "?")
                ic = strat.get("is_custom_plugin", False)
                has_conds = "conditions" in strat
                cond_count = len(strat.get("conditions", [])) if has_conds else 0
                print(f"  {style:14} | {risk_k:12} | {regime_k:35} | DIR={d:5} | custom={ic} | conds={cond_count} | {rn}")
    print()
