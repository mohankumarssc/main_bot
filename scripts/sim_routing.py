"""
Simulate the load_live_strategies routing for XAUUSD and BTCUSD.
This script tells us exactly which JSON engine strategies will fire.
"""
import json

with open('data/live/optimized_config.json') as f:
    data = json.load(f)

for symbol in ['XAUUSD', 'BTCUSD']:
    print(f"=== {symbol} Strategy Routing Simulation ===")
    sym_config = data.get(symbol, {})
    global_regime = sym_config.get('gemini_regime', 'RANGE')
    global_risk   = sym_config.get('gemini_risk_level', 'LOW_RISK')
    symbol_route  = sym_config
    
    print(f"  gemini_regime : {global_regime}")
    print(f"  gemini_risk   : {global_risk}")
    
    matched = []
    for style, style_group in sym_config.items():
        if not isinstance(style_group, dict):
            continue
        tier_name = 'SWING'
        if style == 'SCALPING':   tier_name = 'SCALPING'
        elif style == 'DAY_TRADING': tier_name = 'DAY_TRADING'
        
        active_regime = symbol_route.get(f'{tier_name}_regime', global_regime)
        active_risk   = symbol_route.get(f'{tier_name}_risk', global_risk)
        
        risk_key = 'LOW_RISK'
        if 'MEDIUM' in active_risk.upper() or 'MID' in active_risk.upper():
            risk_key = 'MEDIUM_RISK'
        elif 'HIGH' in active_risk.upper():
            risk_key = 'HIGH_RISK'
        
        risk_group = style_group.get(risk_key, {})
        if isinstance(risk_group, dict):
            for regime_key, strategy in risk_group.items():
                if active_regime.upper() in regime_key.upper():
                    if isinstance(strategy, dict) and 'rule_name' in strategy:
                        matched.append({
                            'style': style,
                            'risk': risk_key,
                            'regime_key': regime_key,
                            'rule_name': strategy.get('rule_name'),
                            'direction': strategy.get('direction'),
                            'atr_sl_mult': strategy.get('atr_sl_mult', 'N/A'),
                            'atr_tp_mult': strategy.get('atr_tp_mult', 'N/A'),
                            'conditions': len(strategy.get('conditions', [])),
                        })
    
    print(f"\n  ACTIVE REGIME: {global_regime} | ACTIVE RISK: {global_risk}")
    print(f"  STRATEGIES THAT WILL FIRE: {len(matched)}")
    if matched:
        for m in matched:
            print(f"    {m['style']:14} | {m['risk']:12} | DIR={m['direction']:5} | SL={m['atr_sl_mult']} | TP={m['atr_tp_mult']} | Conds={m['conditions']} | {m['rule_name']}")
    else:
        print("    *** NO STRATEGIES MATCHED! THIS IS WHY IT IS NOT TRADING ***")
    print()
