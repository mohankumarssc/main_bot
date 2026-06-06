import json
import os

config_path = r"C:\Users\sanaskri\Desktop\main_bot\AI agents\trading_agents\results\optimized_config.json"

if not os.path.exists(config_path):
    print("Config file not found!")
    exit(1)

with open(config_path, "r") as f:
    config = json.load(f)

strategies = []
symbols_count = {"BTCUSD": 0, "XAUUSD": 0, "DXY": 0}

for symbol, styles in config.items():
    if not isinstance(styles, dict):
        continue
    for style, risks in styles.items():
        if not isinstance(risks, dict):
            continue
        for risk, regimes in risks.items():
            if not isinstance(regimes, dict):
                continue
            for regime, details in regimes.items():
                if not isinstance(details, dict):
                    continue
                rule_name = details.get("rule_name", "")
                timeframe = details.get("timeframe", "")
                direction = details.get("direction", "")
                
                # Format conditions
                conds = details.get("conditions", [])
                cond_strs = []
                for c in conds:
                    cond_strs.append(f"{c['feature']} {c['op']} {c['value']}")
                cond_text = " AND ".join(cond_strs)
                
                # SL/TP ATR multipliers
                tp_mult = details.get("atr_tp_mult", 0.0)
                sl_mult = details.get("atr_sl_mult", 0.0)
                tp_sl = f"TP: {tp_mult}x, SL: {sl_mult}x"
                
                # Metrics
                metrics = details.get("metrics", {})
                win_rate = metrics.get("win_rate", 0.0)
                sharpe = metrics.get("sharpe_ratio", 0.0)
                trades = metrics.get("trades", 0)
                max_dd = metrics.get("max_drawdown_pct", 0.0)
                
                strategies.append({
                    "name": rule_name,
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "direction": direction,
                    "conditions": cond_text,
                    "tp_sl": tp_sl,
                    "win_rate": f"{win_rate}%",
                    "sharpe": sharpe,
                    "trades": trades,
                    "drawdown": f"{max_dd}%"
                })
                
                if symbol in symbols_count:
                    symbols_count[symbol] += 1

print(f"Total strategies parsed: {len(strategies)}")
print(f"Symbols Count: {symbols_count}")

# Print formatted table rows in Markdown style
print("\n| Symbol | Strategy Name | TF | Direction | Entry Conditions | TP & SL | Win Rate | Sharpe | Trades | Max DD |")
print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
for s in strategies:
    print(f"| {s['symbol']} | `{s['name']}` | {s['timeframe']} | {s['direction']} | `{s['conditions']}` | {s['tp_sl']} | {s['win_rate']} | {s['sharpe']} | {s['trades']} | {s['drawdown']} |")
