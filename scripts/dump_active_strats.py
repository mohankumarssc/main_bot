"""
Full details on the active BTCUSD and XAUUSD JSON strategies:
show conditions, ATR multipliers and any flags.
"""
import json

with open('data/live/optimized_config.json') as f:
    data = json.load(f)

for symbol, active_regime_key, active_risk_key in [
    ('XAUUSD', 'TREND', 'MEDIUM'),
    ('BTCUSD', 'TREND_LOW_VOL', 'LOW_RISK'),
]:
    print(f"\n{'='*70}")
    print(f"FULL DETAILS: {symbol}")
    print(f"{'='*70}")
    sym_config = data.get(symbol, {})
    
    for style, style_group in sym_config.items():
        if not isinstance(style_group, dict):
            continue
        
        risk_key = 'LOW_RISK' if 'LOW' in active_risk_key.upper() else 'MEDIUM_RISK'
        risk_group = style_group.get(risk_key, {})
        if not isinstance(risk_group, dict):
            continue
        
        for regime_key, strategy in risk_group.items():
            if active_regime_key.upper() not in regime_key.upper():
                continue
            if not isinstance(strategy, dict) or 'rule_name' not in strategy:
                continue
            
            print(f"\n  Strategy: {strategy['rule_name']}")
            print(f"  Direction   : {strategy.get('direction')}")
            print(f"  Timeframe   : {strategy.get('timeframe')}")
            print(f"  ATR SL mult : {strategy.get('atr_sl_mult')}")
            print(f"  ATR TP mult : {strategy.get('atr_tp_mult')}")
            print(f"  H4 Filter   : {strategy.get('h4_filter', False)}")
            print(f"  H1 Filter   : {strategy.get('h1_filter', False)}")
            print(f"  M30 Filter  : {strategy.get('m30_filter', False)}")
            print(f"  Conditions  :")
            for cond in strategy.get('conditions', []):
                print(f"    {cond['feature']:<30} {cond['op']:3} {cond['value']}")
            
            metrics = strategy.get('metrics', {})
            if metrics:
                print(f"  Backtest WR : {metrics.get('win_rate','?')}%")
                print(f"  Backtest PF : {metrics.get('profit_factor','?')}")
