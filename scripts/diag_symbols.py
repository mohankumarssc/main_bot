"""Diagnostic: check which symbols have strategy rules and what regime/risk they use."""
import json, os

cfg = 'C:/Users/sanaskri/Desktop/main_bot/data/live/optimized_config.json'
with open(cfg) as f:
    data = json.load(f)

print("=== Regime & Risk per symbol ===")
for sym in data:
    r = data[sym]
    regime = r.get("gemini_regime", "MISSING")
    risk   = r.get("gemini_risk_level", "MISSING")
    print(f"  {sym}: regime={regime} | risk={risk}")

print()
print("=== Strategy rule_name count per symbol ===")

def count_rules(sym_data):
    rules = []
    for style, sg in sym_data.items():
        if not isinstance(sg, dict):
            continue
        for risk_key, rg in sg.items():
            if not isinstance(rg, dict):
                continue
            for reg_key, strat in rg.items():
                if isinstance(strat, dict) and "rule_name" in strat:
                    rules.append((style, risk_key, reg_key, strat["rule_name"]))
    return rules

for sym in data:
    rules = count_rules(data[sym])
    print(f"  {sym}: {len(rules)} rules")
    for r in rules[:3]:
        print(f"      {r}")
    if len(rules) > 3:
        print(f"      ... and {len(rules)-3} more")

# 2. Check what the bot would load for each forex pair given current regime
print()
print("=== Simulating load_live_strategies for each symbol ===")
for sym in data:
    r = data[sym]
    global_regime = r.get("gemini_regime", "RANGE")
    global_risk   = r.get("gemini_risk_level", "LOW_RISK")
    matched = []
    for style, sg in r.items():
        if not isinstance(sg, dict):
            continue
        # Normalize risk
        risk_key = "LOW_RISK"
        if "MEDIUM" in global_risk.upper() or "MID" in global_risk.upper():
            risk_key = "MEDIUM_RISK"
        elif "HIGH" in global_risk.upper():
            risk_key = "HIGH_RISK"
        rg = sg.get(risk_key, {})
        if not isinstance(rg, dict):
            continue
        for reg_key, strat in rg.items():
            if isinstance(strat, dict) and "rule_name" in strat:
                if global_regime.upper() in reg_key.upper():
                    matched.append(strat["rule_name"])
    
    status = "OK" if matched else "NO STRATEGIES MATCHED"
    print(f"  {sym} | regime={global_regime} risk={global_risk} -> matched {len(matched)} strategies  [{status}]")
    for m in matched:
        print(f"      rule: {m}")
