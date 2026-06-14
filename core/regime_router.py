"""
groq_regime_router.py
=====================
GROQ CLOUD REGIME ROUTER AGENT
Runs every cycle (5 minutes) or daily. Reads trade performance telemetry 
AND dynamic market indicators to make preventative regime KEEP/SWITCH decisions.

Uses: Groq Cloud API
Model: llama-3.3-70b-versatile
"""

import os
import json
import sqlite3
import logging
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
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

from pathlib import Path
from dotenv import load_dotenv

# ── Load API key from .env ────────────────────────────────────────────────────
load_dotenv(os.path.join(project_root, ".env"))
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ── Groq settings (OpenAI-compatible chat completions) ────────────────────────
GROQ_MODEL   = "llama-3.3-70b-versatile"
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR        = Path(project_root)
CONFIG_PATH     = Path(PATHS["optimized_config"])
DECISION_LOG    = Path(project_root) / "data" / "live" / "gemini_decisions.json"
ROUTER_LOG      = Path(project_root) / "logs" / "regime_router.log"

logging.basicConfig(
    filename=str(ROUTER_LOG),
    level=logging.INFO,
    format="%(asctime)s [GROQ-ROUTER] %(levelname)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger("GroqRegimeRouter")


# ══════════════════════════════════════════════════════════════════════════════
# 1. DYNAMIC PREVENTATIVE INDICATORS ENGINE
# ══════════════════════════════════════════════════════════════════════════════
def load_historical_data_for_indicators(symbol: str) -> dict:
    """
    Reads the latest market indicators (M5 & H4) to feed the router
    with preventative data (volatility, macro trend).
    """
    symbol_lower = symbol.lower()
    data_dir = Path(PATHS["historical_data"])
    
    metrics = {
        "h4_trend": "UNKNOWN",
        "m5_volatility": "NORMAL",
        "latest_price": 0.0,
        "atr_ratio": 0.0
    }
    
    # 1. Fetch H4 trend direction (EMA50 vs EMA200)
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

    # 2. Fetch M5 volatility regime (ATR Ratio relative to moving average)
    m5_pattern = f"*{symbol_lower}-m5-*.csv"
    m5_files = list(data_dir.glob(m5_pattern))
    if m5_files:
        try:
            df_m5 = pd.read_csv(m5_files[0])
            df_m5.columns = [c.strip().lower() for c in df_m5.columns]
            close = df_m5['close'].copy()
            
            # Simple ATR-14 computation
            hl = df_m5['high'] - df_m5['low']
            hc = (df_m5['high'] - close.shift(1)).abs()
            lc = (df_m5['low'] - close.shift(1)).abs()
            tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
            atr = tr.rolling(14).mean()
            atr_ratio = atr / close
            
            # Check current vs 20-period MA of ATR ratio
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
# 2. COLLECT PERFORMANCE SNAPSHOT FROM DATABASE
# ══════════════════════════════════════════════════════════════════════════════
def collect_performance_snapshot(symbols: list) -> dict:
    """Read last 24h trade results from all DBs and summarise."""
    snapshot = {}
    cutoff = datetime.utcnow() - timedelta(hours=24)
    for symbol in symbols:
        db_path = Path(PATHS[f"{symbol.lower().replace('usd', '')}_db"])
        if not db_path.exists():
            log.warning(f"DB not found for {symbol}: {db_path}")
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

            total_trades  = len(trades_data)
            winning       = [t for t in trades_data if t.get("profit", 0) > 0]
            losing        = [t for t in trades_data if t.get("profit", 0) <= 0]
            total_pnl     = sum(t.get("profit", 0) for t in trades_data)
            win_rate      = (len(winning) / total_trades * 100) if total_trades > 0 else 0
            avg_win       = (sum(t["profit"] for t in winning) / len(winning)) if winning else 0
            avg_loss      = (sum(t["profit"] for t in losing) / len(losing)) if losing else 0

            snapshot[symbol] = {
                "total_trades_24h": total_trades,
                "win_rate_pct":     round(win_rate, 1),
                "total_pnl_usd":    round(total_pnl, 2),
                "avg_win_usd":      round(avg_win, 2),
                "avg_loss_usd":     round(avg_loss, 2),
            }

        except Exception as e:
            log.error(f"Error reading DB for {symbol}: {e}")
            snapshot[symbol] = {"error": str(e)}

    return snapshot


# ══════════════════════════════════════════════════════════════════════════════
# 3. LOAD CURRENT STRATEGY CONFIG
# ══════════════════════════════════════════════════════════════════════════════
def load_current_config() -> dict:
    """Load the current optimized_config.json."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception as e:
            log.error(f"Could not load config: {e}")
    return {}


# ══════════════════════════════════════════════════════════════════════════════
# 4. ASK GROQ FOR REGIME DECISION (Llama 3.3 70B)
# ══════════════════════════════════════════════════════════════════════════════
def ask_groq_router(performance_snapshot: dict, current_config: dict, market_metrics: dict) -> dict:
    """
    Compact Groq API request utilizing Llama-3.3-70b-versatile.
    Fuses trade database PnL (feedback loop) and live market indicators (preventative).
    """
    if not GROQ_API_KEY or GROQ_API_KEY in ("PASTE_YOUR_KEY_HERE", ""):
        log.warning("No valid Groq API key found in .env — skipping AI decision.")
        return {"status": "no_api_key", "decisions": {}}

    # Fuses performance data and preventative market metrics into an ultra-compact string
    perf_lines = []
    for sym in ["BTCUSD", "XAUUSD"]:
        d = performance_snapshot.get(sym, {})
        m = market_metrics.get(sym, {})
        perf_lines.append(
            f"{sym}:t={d.get('total_trades_24h',0)},"
            f"pnl={d.get('total_pnl_usd',0)},"
            f"trend={m.get('h4_trend','UNKNOWN')},"
            f"vol={m.get('m5_volatility','NORMAL')}"
        )
    perf_summary = "|".join(perf_lines)

    # Compact preventative prompt instructing AI to adapt regimes immediately
    prompt = (
        f"Data: {perf_summary}. "
        f"If vol=HIGH or trend=BULLISH/BEARISH, switch RANGE -> TREND (or CHOPPY). "
        f"If pnl<-50, switch + risk=LOW. "
        f"Output JSON only: "
        f'{{"XAUUSD":{{"action":"KEEP","regime":"TREND","risk_level":"MEDIUM"}},'
        f'"BTCUSD":{{"action":"KEEP","regime":"RANGE","risk_level":"LOW"}}}}'
    )

    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROQ_API_KEY}"
        }
        body = {
            "model": GROQ_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,
            "max_tokens": 120,
            "response_format": {"type": "json_object"}
        }

        MAX_RETRIES = 3
        for attempt in range(1, MAX_RETRIES + 1):
            resp = requests.post(GROQ_URL, headers=headers, json=body, timeout=30)
            if resp.status_code == 200:
                break
            elif resp.status_code in (429, 503):
                wait = 10 * attempt
                log.warning(f"Groq {resp.status_code} (attempt {attempt}/{MAX_RETRIES}) — retrying in {wait}s...")
                if attempt < MAX_RETRIES:
                    import time
                    time.sleep(wait)
            else:
                resp.raise_for_status()

        resp.raise_for_status()

        raw_text = (resp.json()
                    .get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "{}"))

        raw_text = raw_text.strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]

        raw_decisions = json.loads(raw_text)

        # Normalize short values/keys
        key_map = {"XAU": "XAUUSD", "BTC": "BTCUSD", "XAUUSD": "XAUUSD", "BTCUSD": "BTCUSD"}
        field_map = {"a": "action", "r": "regime", "rl": "risk_level"}
        decisions = {}
        
        for key in ["XAUUSD", "BTCUSD"]:
            src = raw_decisions.get(key) or raw_decisions.get(key[:3], {})
            normalized_src = {}
            for k, v in src.items():
                norm_k = field_map.get(k, k)
                normalized_src[norm_k] = v
            
            val_map = {"S": "SWITCH", "K": "KEEP", "T": "TREND", "R": "RANGE", "C": "CHOPPY", "L": "LOW", "M": "MEDIUM", "H": "HIGH"}
            normalized_src["action"] = val_map.get(normalized_src.get("action"), normalized_src.get("action", "KEEP"))
            normalized_src["regime"] = val_map.get(normalized_src.get("regime"), normalized_src.get("regime", "TREND"))
            normalized_src["risk_level"] = val_map.get(normalized_src.get("risk_level"), normalized_src.get("risk_level", "MEDIUM"))
            
            decisions[key] = normalized_src
            decisions[key].setdefault("reason", "auto")

        log.info(f"Groq Cloud decisions successfully updated: {json.dumps(decisions)}")
        return {"status": "success", "decisions": decisions}

    except Exception as e:
        log.error(f"Groq Cloud API connection failed: {e}")
        return {"status": "error", "decisions": {}, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════════════
# 5. APPLY GROQ ROUTER'S DECISIONS TO CONFIG
# ══════════════════════════════════════════════════════════════════════════════
def apply_decisions(current_config: dict, decisions: dict) -> dict:
    """Update optimized_config.json based on Groq Cloud selections."""
    updated = current_config.copy()

    for symbol, decision in decisions.items():
        if symbol not in updated:
            updated[symbol] = {}

        action     = decision.get("action", "KEEP")
        regime     = decision.get("regime", "TREND")
        risk       = decision.get("risk_level", "MEDIUM")
        reason     = decision.get("reason", "")

        updated[symbol]["gemini_regime"]     = regime
        updated[symbol]["gemini_risk_level"] = risk
        updated[symbol]["gemini_reason"]     = reason
        updated[symbol]["gemini_action"]     = action
        updated[symbol]["last_ai_review"]    = datetime.utcnow().isoformat()

        if action == "SWITCH":
            updated[symbol]["needs_strategy_refresh"] = True
            log.info(f"[{symbol}] SWITCH flagged — Regime: {regime}, Risk: {risk}")
        else:
            updated[symbol]["needs_strategy_refresh"] = False
            log.info(f"[{symbol}] KEEP — Regime: {regime}, Risk: {risk}")

    return updated


def save_decision_log(snapshot: dict, result: dict):
    """Append today's decision to gemini_decisions.json."""
    DECISION_LOG.parent.mkdir(parents=True, exist_ok=True)
    history = []
    if DECISION_LOG.exists():
        try:
            with open(DECISION_LOG, "r") as f:
                history = json.load(f)
        except Exception:
            history = []

    history.append({
        "timestamp":   datetime.utcnow().isoformat(),
        "performance": snapshot,
        "decisions":   result.get("decisions", {}),
        "api_status":  result.get("status", "unknown")
    })
    history = history[-30:]

    with open(DECISION_LOG, "w") as f:
        json.dump(history, f, indent=2)


# ══════════════════════════════════════════════════════════════════════════════
# 6. MAIN ROUTER PIPELINE
# ══════════════════════════════════════════════════════════════════════════════
def run():
    log.info("═" * 60)
    log.info("GROQ CLOUD REGIME ROUTER — Preventative Check Cycle Started")

    symbols = ["XAUUSD", "BTCUSD"]

    # Step 1: Collect 24h database performance PnL
    snapshot = collect_performance_snapshot(symbols)
    log.info(f"PnL Telemetry Snapshot: {json.dumps(snapshot)}")

    # Step 2: Load preventative dynamic market indicators
    log.info("Step 2: Loading dynamic preventative indicators...")
    market_metrics = {}
    for sym in symbols:
        market_metrics[sym] = load_historical_data_for_indicators(sym)
    log.info(f"Preventative Indicators: {json.dumps(market_metrics)}")

    # Step 3: Load current active configurations
    current_config = load_current_config()

    # Step 4: Ask Groq Llama 3.3 for decision (Preventative fusion)
    log.info("Step 4: Requesting decision from Groq Cloud Llama-3.3-70b-versatile...")
    result = ask_groq_router(snapshot, current_config, market_metrics)

    # Step 5: Save configurations
    if result.get("decisions"):
        updated_config = apply_decisions(current_config, result["decisions"])
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            json.dump(updated_config, f, indent=2)
        log.info(f"Optimized dynamic config updated -> {CONFIG_PATH}")
    else:
        log.warning("No router decisions retrieved — config unchanged.")

    # Step 6: Log history snapshot
    save_decision_log(snapshot, result)

    log.info("GROQ CLOUD REGIME ROUTER — Cycle execution complete.")
    log.info("═" * 60)

    return result

if __name__ == "__main__":
    run()
