"""
regime_router.py
================
TIERED MULTI-TIMEFRAME REGIME ROUTER
Uses Groq Cloud API (LLaMA 3.3 70B) via dual-key failover pool.

Evaluates regimes in 3 tiers based on timeframe speed:
  Tier 1 - SCALPING    → M1, M5   → every 15 minutes
  Tier 2 - DAY_TRADING → M15, M30 → every 60 minutes
  Tier 3 - SWING       → H1, H4   → every 4 hours

Each tier is evaluated independently per symbol with its own prompt
and its own schedule. Results are written to optimized_config.json
with per-tier fields while maintaining backward compatibility.
"""

import os
import sys
import json
import sqlite3
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path

# ── Bootstrap project root ────────────────────────────────────────────────────
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if (os.path.exists(os.path.join(parent_path, '.git')) or
        os.path.exists(os.path.join(parent_path, 'core')) or
        os.path.exists(os.path.join(parent_path, 'config', 'paths.py'))):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config.paths import PATHS
from core.groq_client_pool import groq_pool

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR        = Path(project_root)
CONFIG_PATH     = Path(PATHS["optimized_config"])
DECISION_LOG    = Path(project_root) / "data" / "live" / "gemini_decisions.json"
ROUTER_LOG      = Path(project_root) / "logs" / "regime_router.log"

os.makedirs(ROUTER_LOG.parent, exist_ok=True)

logging.basicConfig(
    filename=str(ROUTER_LOG),
    level=logging.INFO,
    format="%(asctime)s [TIERED-ROUTER] %(levelname)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger("TieredRegimeRouter")

# ── Symbols ────────────────────────────────────────────────────────────────────
SYMBOLS = ["XAUUSD", "BTCUSD"]

# ══════════════════════════════════════════════════════════════════════════════
# TIER CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════
TIERS = {
    "SCALPING": {
        "timeframes":     ["M1", "M5"],
        "interval_minutes": 15,
        "style_keys":     ["SCALPING"],
    },
    "DAY_TRADING": {
        "timeframes":     ["M15", "M30"],
        "interval_minutes": 60,
        "style_keys":     ["DAY_TRADING"],
    },
    "SWING": {
        "timeframes":     ["H1", "H4"],
        "interval_minutes": 240,   # 4 hours
        "style_keys":     ["SWING_TRADING"],
    },
}

# Valid regime and risk values for strict validation
VALID_REGIMES = {"TREND", "RANGE", "CHOPPY"}
VALID_RISK_LEVELS = {"LOW", "MEDIUM", "HIGH"}

# Global tier that sets the backward-compat gemini_regime/gemini_risk_level
GLOBAL_TIER = "SWING"


# ══════════════════════════════════════════════════════════════════════════════
# 1. COLLECT PERFORMANCE SNAPSHOT FROM DATABASE
# ══════════════════════════════════════════════════════════════════════════════
def collect_performance_snapshot(symbols: list) -> dict:
    """Read last 24h trade results from all DBs and summarise."""
    snapshot = {}
    cutoff = datetime.utcnow() - timedelta(hours=24)
    for symbol in symbols:
        db_path = Path(PATHS.get(f"{symbol.lower().replace('usd', '')}_db", ""))
        if not db_path.exists():
            log.warning(f"DB not found for {symbol}: {db_path}")
            snapshot[symbol] = {"total_trades_24h": 0, "win_rate_pct": 0, "total_pnl_usd": 0}
            continue

        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            tables = [r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()]

            trades_data = []
            if "trades" in tables:
                rows = cur.execute("""
                    SELECT profit, result, volatility_regime
                    FROM trades
                    WHERE timestamp > ?
                """, (cutoff.isoformat(),)).fetchall()
                trades_data = [
                    {"profit": r[0], "result": r[1], "volatility_regime": r[2]}
                    for r in rows
                ]

            conn.close()

            total_trades = len(trades_data)
            winning      = [t for t in trades_data if t.get("profit", 0) > 0]
            losing       = [t for t in trades_data if t.get("profit", 0) <= 0]
            total_pnl    = sum(t.get("profit", 0) for t in trades_data)
            win_rate     = (len(winning) / total_trades * 100) if total_trades > 0 else 0

            snapshot[symbol] = {
                "total_trades_24h": total_trades,
                "win_rate_pct":     round(win_rate, 1),
                "total_pnl_usd":    round(total_pnl, 2),
            }

        except Exception as e:
            log.error(f"Error reading DB for {symbol}: {e}")
            snapshot[symbol] = {"total_trades_24h": 0, "win_rate_pct": 0, "total_pnl_usd": 0, "error": str(e)}

    return snapshot


# ══════════════════════════════════════════════════════════════════════════════
# 2. LOAD MARKET INDICATORS
# ══════════════════════════════════════════════════════════════════════════════
def load_market_indicators(symbol: str) -> dict:
    """Read latest market indicators for preventative routing context."""
    symbol_lower = symbol.lower()
    data_dir = Path(PATHS["historical_data"])

    metrics = {
        "h4_trend": "UNKNOWN",
        "m5_volatility": "NORMAL",
        "latest_price": 0.0,
        "atr_ratio": 0.0
    }

    # H4 trend direction (EMA50 vs EMA200)
    h4_pattern = f"*{symbol_lower}-h4-*.csv"
    h4_files = list(data_dir.glob(h4_pattern))
    if h4_files:
        try:
            df_h4 = pd.read_csv(h4_files[0])
            df_h4.columns = [c.strip().lower() for c in df_h4.columns]
            close = df_h4['close'].copy()
            ema50 = close.ewm(span=50, adjust=False).mean().iloc[-1]
            ema200 = close.ewm(span=200, adjust=False).mean().iloc[-1]
            metrics["h4_trend"] = "BULLISH" if ema50 > ema200 else "BEARISH"
            metrics["latest_price"] = float(close.iloc[-1])
        except Exception as e:
            log.warning(f"Error computing H4 trend for {symbol}: {e}")

    # M5 volatility regime
    m5_pattern = f"*{symbol_lower}-m5-*.csv"
    m5_files = list(data_dir.glob(m5_pattern))
    if m5_files:
        try:
            df_m5 = pd.read_csv(m5_files[0])
            df_m5.columns = [c.strip().lower() for c in df_m5.columns]
            close = df_m5['close'].copy()
            hl = df_m5['high'] - df_m5['low']
            hc = (df_m5['high'] - close.shift(1)).abs()
            lc = (df_m5['low'] - close.shift(1)).abs()
            tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
            atr = tr.rolling(14).mean()
            atr_ratio = atr / close
            curr_ratio = atr_ratio.iloc[-1]
            ma_ratio = atr_ratio.rolling(20).mean().iloc[-1]
            metrics["atr_ratio"] = float(curr_ratio)
            if curr_ratio > (1.2 * ma_ratio):
                metrics["m5_volatility"] = "HIGH"
            elif curr_ratio < (0.8 * ma_ratio):
                metrics["m5_volatility"] = "LOW"
            else:
                metrics["m5_volatility"] = "NORMAL"
        except Exception as e:
            log.warning(f"Error computing M5 volatility for {symbol}: {e}")

    return metrics


# ══════════════════════════════════════════════════════════════════════════════
# 3. EXTRACT STRATEGY NAMES PER TIER FROM CONFIG
# ══════════════════════════════════════════════════════════════════════════════
def get_strategies_for_tier(config: dict, symbol: str, tier_name: str) -> list:
    """
    Extract strategy names from optimized_config.json that belong to a specific tier.
    Maps tier to style keys and timeframes to find matching strategies.
    """
    tier_info = TIERS[tier_name]
    valid_timeframes = set(tf.upper() for tf in tier_info["timeframes"])
    style_keys = tier_info["style_keys"]
    
    symbol_config = config.get(symbol, {})
    strategy_names = []

    for style_key in style_keys:
        style_group = symbol_config.get(style_key, {})
        if not isinstance(style_group, dict):
            continue
        # Iterate through risk levels
        for risk_level, risk_group in style_group.items():
            if not isinstance(risk_group, dict):
                continue
            # Iterate through regime keys
            for regime_key, strategy in risk_group.items():
                if isinstance(strategy, dict) and "rule_name" in strategy:
                    tf = strategy.get("timeframe", "").upper()
                    if tf in valid_timeframes:
                        strategy_names.append(strategy["rule_name"])

    return strategy_names


# ══════════════════════════════════════════════════════════════════════════════
# 4. VALIDATE GROQ RESPONSE (STRICT)
# ══════════════════════════════════════════════════════════════════════════════
def validate_groq_response(response: dict) -> bool:
    """
    Strictly validate a Groq regime decision.
    Returns True only if all required fields are present and valid.
    """
    if not isinstance(response, dict):
        log.warning(f"Validation failed: response is not a dict: {type(response)}")
        return False

    regime = response.get("regime", "").upper()
    risk   = response.get("risk_level", "").upper()

    if regime not in VALID_REGIMES:
        log.warning(f"Validation failed: regime '{regime}' not in {VALID_REGIMES}")
        return False
    if risk not in VALID_RISK_LEVELS:
        log.warning(f"Validation failed: risk_level '{risk}' not in {VALID_RISK_LEVELS}")
        return False

    # Confidence must be 0.0-1.0 (optional but validate if present)
    confidence = response.get("confidence")
    if confidence is not None:
        try:
            conf_val = float(confidence)
            if not (0.0 <= conf_val <= 1.0):
                log.warning(f"Validation failed: confidence {conf_val} out of range [0,1]")
                return False
        except (TypeError, ValueError):
            log.warning(f"Validation failed: confidence '{confidence}' is not a number")
            return False

    return True


# ══════════════════════════════════════════════════════════════════════════════
# 5. ASK GROQ FOR A SINGLE TIER+SYMBOL DECISION
# ══════════════════════════════════════════════════════════════════════════════
def ask_groq_for_tier(symbol: str, tier_name: str, perf_snapshot: dict,
                      market_metrics: dict, strategy_names: list) -> dict | None:
    """
    Build a focused prompt for one tier+symbol and call Groq via the pool.
    Returns validated response dict or None on failure/validation error.
    """
    tier_info = TIERS[tier_name]
    timeframes_str = ", ".join(tier_info["timeframes"])
    
    # Performance data for this symbol
    perf = perf_snapshot.get(symbol, {})
    metrics = market_metrics.get(symbol, {})
    
    # Build compact strategy list
    strat_list = ", ".join(strategy_names[:10]) if strategy_names else "none"
    if len(strategy_names) > 10:
        strat_list += f" (+{len(strategy_names)-10} more)"

    prompt = (
        f"You are a market regime classifier for {symbol} on timeframes [{timeframes_str}].\n"
        f"Tier: {tier_name}\n"
        f"24h stats: trades={perf.get('total_trades_24h',0)}, "
        f"pnl=${perf.get('total_pnl_usd',0)}, "
        f"win_rate={perf.get('win_rate_pct',0)}%\n"
        f"Market: trend={metrics.get('h4_trend','UNKNOWN')}, "
        f"volatility={metrics.get('m5_volatility','NORMAL')}, "
        f"atr_ratio={metrics.get('atr_ratio',0):.4f}\n"
        f"Active strategies: {strat_list}\n\n"
        f"Classify the current market regime and risk level. "
        f"If losing (pnl<-50), set risk=LOW. "
        f"If high volatility + clear trend, prefer TREND. "
        f"If choppy with whipsaws, use CHOPPY.\n\n"
        f"Respond with ONLY valid JSON (no markdown, no explanation):\n"
        f'{{"regime": "TREND"|"RANGE"|"CHOPPY", '
        f'"risk_level": "LOW"|"MEDIUM"|"HIGH", '
        f'"confidence": 0.0-1.0, '
        f'"reasoning": "one sentence max", '
        f'"recommended_active_strategies": ["name1", "name2"]}}'
    )

    messages = [{"role": "user", "content": prompt}]
    
    result = groq_pool.call(
        messages=messages,
        max_tokens=300,
        temperature=0.1,
        response_format={"type": "json_object"}
    )

    if result is None:
        log.warning(f"[{tier_name}|{symbol}] Groq pool returned None — keeping existing config")
        return None

    # Normalize casing
    if "regime" in result:
        result["regime"] = result["regime"].upper()
    if "risk_level" in result:
        result["risk_level"] = result["risk_level"].upper()

    # Validate
    if not validate_groq_response(result):
        log.warning(f"[{tier_name}|{symbol}] Validation failed for response: {json.dumps(result)}")
        return None

    log.info(f"[{tier_name}|{symbol}] ✅ Regime={result['regime']}, Risk={result['risk_level']}, "
             f"Confidence={result.get('confidence', 'N/A')}")
    return result


# ══════════════════════════════════════════════════════════════════════════════
# 6. TIERED REGIME ROUTER CLASS
# ══════════════════════════════════════════════════════════════════════════════
class TieredRegimeRouter:
    """
    Multi-timeframe regime router with independent tier schedules.
    
    Usage:
        from core.regime_router import tiered_router
        result = tiered_router.run_all()
    """

    def __init__(self):
        # Track last run time per (tier, symbol) pair
        self._last_run = {}  # key: "TIER|SYMBOL" -> datetime
        
    def _should_run_tier(self, tier_name: str, symbol: str) -> bool:
        """Check if a tier+symbol combination is due for re-evaluation."""
        key = f"{tier_name}|{symbol}"
        interval_minutes = TIERS[tier_name]["interval_minutes"]
        last = self._last_run.get(key)
        
        if last is None:
            return True
        
        elapsed = (datetime.now() - last).total_seconds() / 60.0
        return elapsed >= interval_minutes

    def _mark_run(self, tier_name: str, symbol: str):
        """Record that a tier+symbol was just evaluated."""
        key = f"{tier_name}|{symbol}"
        self._last_run[key] = datetime.now()

    def run_all(self) -> dict:
        """
        Run all due tier+symbol evaluations.
        
        Called by the orchestrator every cycle (5 minutes).
        Internally checks which tiers are due based on their intervals.
        
        Returns:
            dict with status and per-tier decisions for logging
        """
        log.info("═" * 60)
        log.info("TIERED REGIME ROUTER — Evaluation Cycle Started")
        
        # Step 1: Collect 24h performance snapshot
        perf_snapshot = collect_performance_snapshot(SYMBOLS)
        log.info(f"PnL Snapshot: {json.dumps(perf_snapshot)}")

        # Step 2: Load market indicators per symbol
        market_metrics = {}
        for sym in SYMBOLS:
            market_metrics[sym] = load_market_indicators(sym)
        
        # Step 3: Load current config
        current_config = load_current_config()
        
        # Step 4: Evaluate each due tier+symbol
        results = {
            "status": "success",
            "tiers_evaluated": [],
            "tiers_skipped": [],
            "decisions": {},
        }
        
        any_updated = False
        
        for tier_name in TIERS:
            for symbol in SYMBOLS:
                tier_key = f"{tier_name}|{symbol}"
                
                if not self._should_run_tier(tier_name, symbol):
                    # Calculate time until next run
                    last = self._last_run.get(tier_key)
                    interval = TIERS[tier_name]["interval_minutes"]
                    if last:
                        next_run = last + timedelta(minutes=interval)
                        mins_left = max(0, (next_run - datetime.now()).total_seconds() / 60)
                        results["tiers_skipped"].append(
                            f"{tier_name}|{symbol} (next in {mins_left:.0f}m)"
                        )
                    log.info(f"[{tier_name}|{symbol}] ⏭️ Skipped — not due yet")
                    continue
                
                # Get strategy names for this tier
                strategy_names = get_strategies_for_tier(current_config, symbol, tier_name)
                
                log.info(f"[{tier_name}|{symbol}] 🔄 Evaluating ({len(strategy_names)} strategies)")
                
                # Ask Groq
                decision = ask_groq_for_tier(
                    symbol, tier_name, perf_snapshot, market_metrics, strategy_names
                )
                
                if decision is not None:
                    # Apply to config
                    apply_tier_decision(current_config, symbol, tier_name, decision)
                    self._mark_run(tier_name, symbol)
                    any_updated = True
                    
                    results["tiers_evaluated"].append(f"{tier_name}|{symbol}")
                    if symbol not in results["decisions"]:
                        results["decisions"][symbol] = {}
                    results["decisions"][symbol][tier_name] = {
                        "regime": decision["regime"],
                        "risk_level": decision["risk_level"],
                        "confidence": decision.get("confidence", "N/A"),
                        "reasoning": decision.get("reasoning", ""),
                    }
                else:
                    # Groq failed or validation failed — mark as run to avoid hammering
                    self._mark_run(tier_name, symbol)
                    results["tiers_skipped"].append(f"{tier_name}|{symbol} (API/validation failure)")
                    log.warning(f"[{tier_name}|{symbol}] ⚠️ No valid decision — config unchanged")

        # Step 5: Save updated config if any changes were made
        if any_updated:
            save_config(current_config)
            save_decision_log(perf_snapshot, results)

        # Log summary
        evaluated_count = len(results["tiers_evaluated"])
        skipped_count = len(results["tiers_skipped"])
        log.info(f"Cycle complete: {evaluated_count} evaluated, {skipped_count} skipped")
        log.info("═" * 60)

        return results


# ══════════════════════════════════════════════════════════════════════════════
# 7. APPLY TIER DECISIONS TO CONFIG
# ══════════════════════════════════════════════════════════════════════════════
def apply_tier_decision(config: dict, symbol: str, tier_name: str, decision: dict):
    """
    Write a single tier's decision into optimized_config.json.
    Adds per-tier fields and updates the global gemini_regime/gemini_risk_level
    for backward compatibility.
    """
    if symbol not in config:
        config[symbol] = {}

    # Write per-tier fields
    config[symbol][f"{tier_name}_regime"]        = decision["regime"]
    config[symbol][f"{tier_name}_risk"]          = decision["risk_level"]
    config[symbol][f"{tier_name}_confidence"]    = decision.get("confidence", 0.0)
    config[symbol][f"{tier_name}_last_review"]   = datetime.utcnow().isoformat()
    config[symbol][f"{tier_name}_active_strats"] = decision.get("recommended_active_strategies", [])
    config[symbol][f"{tier_name}_reasoning"]     = decision.get("reasoning", "")

    # Update global backward-compat fields using the GLOBAL_TIER
    if tier_name == GLOBAL_TIER:
        config[symbol]["gemini_regime"]     = decision["regime"]
        config[symbol]["gemini_risk_level"] = decision["risk_level"]
        config[symbol]["gemini_reason"]     = decision.get("reasoning", "auto")
        config[symbol]["gemini_action"]     = "SWITCH" if decision["regime"] != config[symbol].get("gemini_regime") else "KEEP"
        config[symbol]["last_ai_review"]    = datetime.utcnow().isoformat()
        config[symbol]["needs_strategy_refresh"] = True
        log.info(f"[{symbol}] Global regime updated (from {tier_name}): "
                 f"regime={decision['regime']}, risk={decision['risk_level']}")


# ══════════════════════════════════════════════════════════════════════════════
# 8. CONFIG I/O
# ══════════════════════════════════════════════════════════════════════════════
def load_current_config() -> dict:
    """Load the current optimized_config.json."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log.error(f"Could not load config: {e}")
    return {}


def save_config(config: dict):
    """Save updated config to optimized_config.json."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        log.info(f"Config saved → {CONFIG_PATH}")
    except Exception as e:
        log.error(f"Failed to save config: {e}")


def save_decision_log(snapshot: dict, result: dict):
    """Append decision history to gemini_decisions.json."""
    DECISION_LOG.parent.mkdir(parents=True, exist_ok=True)
    history = []
    if DECISION_LOG.exists():
        try:
            with open(DECISION_LOG, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    history.append({
        "timestamp":       datetime.utcnow().isoformat(),
        "performance":     snapshot,
        "tiers_evaluated": result.get("tiers_evaluated", []),
        "decisions":       result.get("decisions", {}),
        "api_status":      result.get("status", "unknown")
    })
    history = history[-50:]  # Keep last 50 entries

    try:
        with open(DECISION_LOG, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log.error(f"Failed to save decision log: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# SINGLETON + BACKWARD-COMPAT run() FUNCTION
# ══════════════════════════════════════════════════════════════════════════════
tiered_router = TieredRegimeRouter()


def run():
    """
    Backward-compatible entry point for continuous_orchestrator.py.
    Delegates to the tiered router.
    """
    return tiered_router.run_all()


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, indent=2))
