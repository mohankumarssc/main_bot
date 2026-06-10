"""
============================================================
  AGENT 3: REAL-TIME RISK & SIGNAL ENGINE
  ----------------------------------------------------------
  Vectorized rule backtester, Walk-Forward validator,
  drawdown/correlation guard, and signal evaluator.
  Saves pass-results to backtest_results.csv and maps the best
  strategies to a multi-dimensional SaaS-grade configuration matrix.
============================================================
"""

import sys
import os
# Bootstrap import system to find the project root
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')) or os.path.exists(os.path.join(parent_path, 'config', 'paths.py')):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from config.paths import PATHS
import json
import logging
import numpy as np
import pandas as pd

try:
    from agents.data_feeder_agent import DataFeederAgent
except ImportError:
    from data_feeder_agent import DataFeederAgent

# Avoid any unicode emojis in log formats to prevent Windows cp1252 charmap encoding errors
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("RiskSignalAgent")

BASE_DIR = project_root
RESULTS_DIR = PATHS["backtest_results"]
os.makedirs(RESULTS_DIR, exist_ok=True)

class RiskSignalAgent:
    def __init__(self, data_dir=None):
        self.feeder = DataFeederAgent(data_dir)
        self.data_cache = {}

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standard indicator pipeline matching the Miner Agent."""
        df = df.copy()
        close = df["close"]
        volume = df["volume"] if "volume" in df.columns else pd.Series(np.ones(len(df)), index=df.index)
        
        def rsi(series, period=14):
            delta = series.diff()
            gain = delta.where(delta > 0, 0.0)
            loss = -delta.where(delta < 0, 0.0)
            avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
            avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
            rs = avg_gain / (avg_loss + 1e-9)
            return (100 - (100 / (1 + rs))).fillna(50)
            
        df["rsi_7"] = rsi(close, 7)
        df["rsi_14"] = rsi(close, 14)
        df["rsi_21"] = rsi(close, 21)
        
        ma20 = close.rolling(20).mean()
        std20 = close.rolling(20).std()
        df["bb_upper"] = ma20 + 2 * std20
        df["bb_lower"] = ma20 - 2 * std20
        df["bb_pct"] = (close - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"] + 1e-9)
        
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        df["macd_line"] = ema12 - ema26
        df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
        df["macd_hist"] = df["macd_line"] - df["macd_signal"]
        
        df["close_to_ema9"] = close / close.ewm(span=9).mean()
        df["close_to_ema21"] = close / close.ewm(span=21).mean()
        df["close_to_sma50"] = close / close.rolling(50).mean()
        df["close_to_sma200"] = close / close.rolling(200).mean()
        
        hl = df["high"] - df["low"]
        hc = np.abs(df["high"] - close.shift())
        lc = np.abs(df["low"] - close.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df["atr_14"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
        df["atr_ratio"] = df["atr_14"] / (close + 1e-9)
        
        vol_sma = volume.rolling(20).mean()
        df["volume_ratio"] = volume / (vol_sma + 1e-9)
        df["volume_change"] = volume.pct_change().fillna(0)
        df["volume_spread"] = (df["high"] - df["low"]) / (volume + 1e-9)
        
        # Clip numerical features to safe ranges for cp1252/float32
        df = df.replace([np.inf, -np.inf], np.nan).fillna(0)
        num_cols = df.select_dtypes(include=[np.number]).columns
        df[num_cols] = np.clip(df[num_cols], -1e6, 1e6)
        
        return df

    def backtest_rule(self, df: pd.DataFrame, rule: dict) -> dict:
        """Run vectorized backtesting with strict Drawdown Kill-switch & Walk-Forward guards."""
        close = df["close"].values
        high  = df["high"].values
        low   = df["low"].values
        atr   = df["atr_14"].values
        times = df["time"].astype(str).values
        n = len(df)
        
        # 1. Compile rule conditions into a single boolean mask
        signals = np.ones(n, dtype=bool)
        for cond in rule["conditions"]:
            feat = cond["feature"]
            op = cond["op"]
            val = cond["value"]
            if feat not in df.columns:
                return None
            if op == "<=": signals &= (df[feat].values <= val)
            elif op == ">": signals &= (df[feat].values > val)
            elif op == "<": signals &= (df[feat].values < val)
            elif op == ">=": signals &= (df[feat].values >= val)
            
        # 2. Simulate trades
        trades = []
        in_pos = False
        direction = rule["direction"]
        tp_mult = rule["atr_tp_mult"]
        sl_mult = rule["atr_sl_mult"]
        horizon = rule["horizon"]
        
        entry_idx = 0
        entry_p = 0.0
        sl_p = 0.0
        tp_p = 0.0
        
        atr_tp_hits = 0
        atr_sl_hits = 0
        horizon_hits = 0
        
        equity = 1000.0
        peak_equity = 1000.0
        equity_curve = [1000.0]
        killed = False
        
        current_day = ""
        day_start_equity = 1000.0
        daily_halted = False
        
        for i in range(1, n):
            bar_date = times[i].split(" ")[0]
            if bar_date != current_day:
                current_day = bar_date
                day_start_equity = equity
                daily_halted = False
                
            if not in_pos:
                if not killed and not daily_halted:
                    if signals[i] and not np.isnan(atr[i]) and atr[i] > 0:
                        in_pos = True
                        entry_idx = i
                        entry_p = close[i]
                        atr_val = atr[i]
                        
                        if direction == "LONG":
                            tp_p = entry_p + tp_mult * atr_val
                            sl_p = entry_p - sl_mult * atr_val
                        else:
                            tp_p = entry_p - tp_mult * atr_val
                            sl_p = entry_p + sl_mult * atr_val
            else:
                bars_held = i - entry_idx
                exited = False
                exit_reason = ""
                pnl = 0.0
                
                if direction == "LONG":
                    if high[i] >= tp_p and low[i] <= sl_p:
                        pnl = -sl_mult
                        exit_reason = "SL"
                        atr_sl_hits += 1
                        exited = True
                    elif high[i] >= tp_p:
                        pnl = tp_mult
                        exit_reason = "TP"
                        atr_tp_hits += 1
                        exited = True
                    elif low[i] <= sl_p:
                        pnl = -sl_mult
                        exit_reason = "SL"
                        atr_sl_hits += 1
                        exited = True
                    elif bars_held >= horizon:
                        pnl = (close[i] - entry_p) / (atr[entry_idx] + 1e-9)
                        exit_reason = "HORIZON"
                        horizon_hits += 1
                        exited = True
                else: # SHORT
                    if low[i] <= tp_p and high[i] >= sl_p:
                        pnl = -sl_mult
                        exit_reason = "SL"
                        atr_sl_hits += 1
                        exited = True
                    elif low[i] <= tp_p:
                        pnl = tp_mult
                        exit_reason = "TP"
                        atr_tp_hits += 1
                        exited = True
                    elif high[i] >= sl_p:
                        pnl = -sl_mult
                        exit_reason = "SL"
                        atr_sl_hits += 1
                        exited = True
                    elif bars_held >= horizon:
                        pnl = (entry_p - close[i]) / (atr[entry_idx] + 1e-9)
                        exit_reason = "HORIZON"
                        horizon_hits += 1
                        exited = True
                        
                if exited:
                    in_pos = False
                    
                    # Risk parameter: 2.5% trade risk multiplier
                    trade_return = 2.5 * pnl / 100
                    equity = equity * (1 + trade_return)
                    equity_curve.append(round(equity, 2))
                    
                    trades.append({
                        "pnl_pct": pnl * 1.5, # Normalized PnL estimate
                        "exit": exit_reason,
                        "bars": bars_held,
                        "time": times[i],
                        "equity": round(equity, 2)
                    })
                    
                    # Portfolio Max Drawdown Switch (Kills bot if drawdown exceeds 15%)
                    peak_equity = max(peak_equity, equity)
                    drawdown = (equity - peak_equity) / peak_equity * 100
                    if drawdown <= -15.0:
                        killed = True
                        
                    # Daily Loss Guard (Blocks further entries today if daily loss exceeds 6%)
                    daily_pnl = (equity - day_start_equity) / day_start_equity * 100
                    if daily_pnl <= -6.0:
                        daily_halted = True
                        
        tf_min_trades = {"M1": 300, "M5": 150, "M15": 100, "M30": 80, "H1": 60, "H4": 40, "D1": 30}
        rule_tf = rule.get("timeframe", "M15")
        min_required = tf_min_trades.get(rule_tf, 100)
        
        if len(trades) < min_required:
            return None
            
        df_t = pd.DataFrame(trades)
        
        # 3. Walk-Forward validation (70/30 Split)
        split = int(len(df_t) * 0.7)
        is_df = df_t.iloc[:split]
        oos_df = df_t.iloc[split:]
        
        is_pnl = is_df["pnl_pct"]
        oos_pnl = oos_df["pnl_pct"]
        
        is_sharpe = (is_pnl.mean() / (is_pnl.std() + 1e-9)) * np.sqrt(252) if len(is_pnl) > 1 else 0
        oos_sharpe = (oos_pnl.mean() / (oos_pnl.std() + 1e-9)) * np.sqrt(252) if len(oos_pnl) > 1 else 0
        
        # Overfitting Filter
        if oos_sharpe < 0:
            return None
        if oos_sharpe > 0 and is_sharpe > 3.0 * oos_sharpe:
            return None
            
        # Compute final overall statistics
        wins = df_t[df_t["pnl_pct"] > 0]
        losses = df_t[df_t["pnl_pct"] <= 0]
        win_rate = len(wins) / len(df_t) * 100
        
        final_return_pct = (equity - 1000.0) / 1000.0 * 100
        
        # Calculate maximum drawdown pct
        max_dd_pct = 0.0
        running_max = 1000.0
        for eq in equity_curve:
            running_max = max(running_max, eq)
            dd = (eq - running_max) / running_max * 100
            max_dd_pct = min(max_dd_pct, dd)
            
        pnl_series = df_t["pnl_pct"]
        sharpe = (pnl_series.mean() / (pnl_series.std() + 1e-9)) * np.sqrt(252)
        profit_factor = (wins["pnl_pct"].sum() / (abs(losses["pnl_pct"].sum()) + 1e-9)) if len(losses) > 0 else 999.0
        calmar = final_return_pct / (abs(max_dd_pct) + 1e-9)
        
        # Quality gates check (Slightly relaxed for HFT/scalping bounds to extract wider varieties)
        if sharpe <= 0.8 or profit_factor <= 1.1 or abs(max_dd_pct) >= 30.0 or win_rate <= 43.0:
            return None
            
        total_atr_hits = atr_tp_hits + atr_sl_hits
        atr_effectiveness = (total_atr_hits / len(df_t)) * 100
        
        return {
            "trades_count": len(df_t),
            "win_rate": round(win_rate, 2),
            "sharpe_ratio": round(sharpe, 3),
            "profit_factor": round(profit_factor, 2),
            "max_drawdown_pct": round(max_dd_pct, 2),
            "total_return_pct": round(final_return_pct, 2),
            "net_profit": round(equity - 1000.0, 2),
            "atr_tp_hits": atr_tp_hits,
            "atr_sl_hits": atr_sl_hits,
            "horizon_hits": horizon_hits,
            "atr_effectiveness_pct": round(atr_effectiveness, 2),
            "equity_curve": equity_curve,
            "trades_list": trades
        }

    def evaluate_and_code_production(self, active_symbols=["BTCUSD", "XAUUSD"]):
        logger.info("Executing SaaS Multi-Dimensional Strategy Matrix backtests...")
        
        rules_path = os.path.join(RESULTS_DIR, "mined_rules.json")
        if not os.path.exists(rules_path):
            logger.error("mined_rules.json not found. Run Miner Agent first.")
            return {}
            
        with open(rules_path, "r", encoding="utf-8") as f:
            rules = json.load(f)
            
        logger.info(f"Loaded {len(rules)} candidates to backtest and check...")
        
        backtest_records = []
        # Multi-dimensional structure: best_saas_matrix[symbol][style][risk_level][regime]
        best_saas_matrix = {}
        
        for rule in rules:
            sym = rule["symbol"]
            tf = rule["timeframe"]
            reg = rule.get("regime", "RANGE_LOW_VOL")
            style = rule.get("style", "DAY_TRADING")
            risk_lvl = rule.get("risk_level", "MEDIUM_RISK")
            cache_key = f"{sym}_{tf}"
            
            if sym not in active_symbols:
                continue
                
                
            # Preload clean data
            if cache_key not in self.data_cache:
                df = self.feeder.load_clean_data(sym, tf)
                if not df.empty:
                    df = self.calculate_indicators(df)
                    df = self.feeder.add_regime_columns(df)
                    self.data_cache[cache_key] = df.dropna()
                else:
                    continue
                    
            df = self.data_cache[cache_key]
            
            # Slices dataset by regime
            df_regime = df[df["regime"] == reg]
            if len(df_regime) < 150:
                continue
                
            res = self.backtest_rule(df_regime, rule)
            
            if res:
                record = {
                    "rule_name": rule["rule_name"], "symbol": sym, "timeframe": tf, "direction": rule["direction"],
                    "regime": reg, "style": style, "risk_level": risk_lvl,
                    "trades": res["trades_count"], "win_rate": res["win_rate"], "sharpe_ratio": res["sharpe_ratio"],
                    "profit_factor": res["profit_factor"], "total_return_pct": res["total_return_pct"],
                    "profit_10k": res["net_profit"], "max_drawdown_pct": res["max_drawdown_pct"],
                    "atr_effectiveness_pct": res["atr_effectiveness_pct"],
                    "atr_tp_hits": res["atr_tp_hits"], "atr_sl_hits": res["atr_sl_hits"], "horizon_hits": res["horizon_hits"]
                }
                backtest_records.append(record)
                
                # Composite score
                score = (res["sharpe_ratio"] * 0.45 + (res["win_rate"]/100) * 0.25 + 
                         (res["total_return_pct"]/100) * 0.15 - (abs(res["max_drawdown_pct"])/100) * 0.15)
                         
                if sym not in best_saas_matrix:
                    best_saas_matrix[sym] = {}
                if style not in best_saas_matrix[sym]:
                    best_saas_matrix[sym][style] = {}
                if risk_lvl not in best_saas_matrix[sym][style]:
                    best_saas_matrix[sym][style][risk_lvl] = {}
                    
                if reg not in best_saas_matrix[sym][style][risk_lvl] or score > best_saas_matrix[sym][style][risk_lvl][reg]["score"]:
                    best_saas_matrix[sym][style][risk_lvl][reg] = {
                        "score": score,
                        "config": {
                            "symbol": sym,
                            "rule_name": rule["rule_name"],
                            "timeframe": tf,
                            "direction": rule["direction"],
                            "conditions": rule["conditions"],
                            "atr_tp_mult": rule["atr_tp_mult"],
                            "atr_sl_mult": rule["atr_sl_mult"],
                            "horizon": rule["horizon"],
                            "regime": reg,
                            "style": style,
                            "risk_level": risk_lvl,
                            "metrics": record
                        },
                        "detail": {
                            "rule_name": rule["rule_name"], "symbol": sym, "timeframe": tf, "direction": rule["direction"],
                            "conditions": rule["conditions"], "atr_tp_mult": rule["atr_tp_mult"], "atr_sl_mult": rule["atr_sl_mult"],
                            "horizon": rule["horizon"], "regime": reg, "style": style, "risk_level": risk_lvl,
                            "metrics": record, "equity_curve": res["equity_curve"], "trades_list": res["trades_list"]
                        }
                    }
                    
        # 1. Save overall backtest results
        if backtest_records:
            df_res = pd.DataFrame(backtest_records)
            df_res = df_res.sort_values("sharpe_ratio", ascending=False).reset_index(drop=True)
            out_csv = os.path.join(RESULTS_DIR, "backtest_results.csv")
            df_res.to_csv(out_csv, index=False)
            logger.info(f"Backtest results saved -> {out_csv}")
            
        # 1b. De-duplication Guard: Clear duplicate rules across risk levels, keeping only LOW_RISK
        flat_configs = []
        for sym in best_saas_matrix:
            for style in best_saas_matrix[sym]:
                for risk_lvl in best_saas_matrix[sym][style]:
                    for reg in best_saas_matrix[sym][style][risk_lvl]:
                        flat_configs.append({
                            "sym": sym, "style": style, "risk_lvl": risk_lvl, "reg": reg,
                            "conds_hash": json.dumps(best_saas_matrix[sym][style][risk_lvl][reg]["config"]["conditions"], sort_keys=True)
                        })

        duplicates = {}
        for item in flat_configs:
            sym_key = item["sym"]
            h = item["conds_hash"]
            if h == "[]":
                continue
            key = (sym_key, h)
            if key not in duplicates:
                duplicates[key] = []
            duplicates[key].append(item)

        for key, items in duplicates.items():
            if len(items) > 1:
                low_risk_item = None
                for it in items:
                    if it["risk_lvl"] == "LOW_RISK":
                        low_risk_item = it
                        break
                if not low_risk_item:
                    low_risk_item = items[0]

                for it in items:
                    if it != low_risk_item:
                        sym, style, risk_lvl, reg = it["sym"], it["style"], it["risk_lvl"], it["reg"]
                        if sym in best_saas_matrix and style in best_saas_matrix[sym] and risk_lvl in best_saas_matrix[sym][style] and reg in best_saas_matrix[sym][style][risk_lvl]:
                            del best_saas_matrix[sym][style][risk_lvl][reg]
                            logger.info(f"🚫 DE-DUPLICATION: Removed duplicate identical rules variant [{sym} {style} {risk_lvl} {reg}] to prevent duplicate risk exposure.")

        # 2. Extract final optimized config
        optimized_config = {}
        for sym in best_saas_matrix:
            optimized_config[sym] = {}
            for style in best_saas_matrix[sym]:
                optimized_config[sym][style] = {}
                for risk_lvl in best_saas_matrix[sym][style]:
                    optimized_config[sym][style][risk_lvl] = {}
                    for reg, item in best_saas_matrix[sym][style][risk_lvl].items():
                        optimized_config[sym][style][risk_lvl][reg] = item["config"]
                        
                        # Save details for dashboards
                        out_detail = os.path.join(RESULTS_DIR, f"top_strategy_detail_{sym}_{style}_{risk_lvl}_{reg}.json")
                        with open(out_detail, "w", encoding="utf-8") as f:
                            json.dump(item["detail"], f, indent=2, ensure_ascii=False)
                        logger.info(f"[{sym} {style} {risk_lvl} {reg}] Top strategy detail saved -> {out_detail}")
                        
        # 3. Save master optimized config
        out_config = PATHS["optimized_config"]
        with open(out_config, "w", encoding="utf-8") as f:
            json.dump(optimized_config, f, indent=2, ensure_ascii=False)
            
        # 4. Save flat top strategy detail matching old visualizer contract for compat
        if best_saas_matrix:
            flat_list = []
            for sym in best_saas_matrix:
                for style in best_saas_matrix[sym]:
                    for risk_lvl in best_saas_matrix[sym][style]:
                        for reg in best_saas_matrix[sym][style][risk_lvl]:
                            flat_list.append(best_saas_matrix[sym][style][risk_lvl][reg])
            if flat_list:
                global_best = max(flat_list, key=lambda x: x["score"])
                out_master_detail = os.path.join(RESULTS_DIR, "top_strategy_detail.json")
                with open(out_master_detail, "w", encoding="utf-8") as f:
                    json.dump(global_best["detail"], f, indent=2, ensure_ascii=False)
                
        logger.info(f"SaaS Multi-Dimensional Strategy Matrix configurations successfully saved -> {out_config}")
        return optimized_config

def run():
    agent = RiskSignalAgent()
    agent.evaluate_and_code_production()

if __name__ == "__main__":
    run()
