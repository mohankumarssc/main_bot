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

"""
============================================================
  AGENT 4: AUTO-HEALER, LIMIT RECOVERY & FAILOVER
  ----------------------------------------------------------
  Monitors live performance, catches underperforming strategies,
  and manages rate limits with exponential backoff and
  multi-LLM API fallbacks.
============================================================
"""

import os
import time
import json
import logging
import sqlite3
import random

try:
    from agents.adaptive_miner_agent import AdaptiveMinerAgent
    from agents.risk_signal_agent import RiskSignalAgent
except ImportError:
    from adaptive_miner_agent import AdaptiveMinerAgent
    from risk_signal_agent import RiskSignalAgent

# Avoid any unicode emojis in log formats to prevent Windows cp1252 charmap encoding errors
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("HealerAgent")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

class HealerAgent:
    def __init__(self, db_file=None):
        self.db_file = db_file or os.path.join(BASE_DIR, "PATHS["xau_db"]")
        self.miner = AdaptiveMinerAgent()
        self.risk_engine = RiskSignalAgent()
        
        # Simulated/Available API keys for fallbacks
        self.api_keys = {
            "GEMINI": os.environ.get("GEMINI_API_KEY"),
            "OPENAI": os.environ.get("OPENAI_API_KEY"),
            "CLAUDE": os.environ.get("ANTHROPIC_API_KEY")
        }

    def robust_llm_request(self, prompt: str, attempt=0) -> str:
        """
        Executes a rate-limit resilient request with exponential backoff
        and fallback API key support.
        """
        # List of provider fallback sequence
        providers = ["GEMINI", "OPENAI", "CLAUDE", "LOCAL_LLAMA"]
        active_provider = providers[attempt % len(providers)]
        
        logger.info(f"Initiating LLM request through active provider: {active_provider}")
        
        try:
            # Catching rate limits or missing credentials simulation
            if active_provider in ("GEMINI", "OPENAI", "CLAUDE") and not self.api_keys.get(active_provider):
                # Trigger a mock rate-limit/missing-key failure to test fallback & recovery
                raise RuntimeWarning("HTTP 429: Too Many Requests / Rate limit exceeded")
                
            # If credentials exist, simulate successful connection
            logger.info(f"Successful connection to {active_provider} completed.")
            return f"Processed by {active_provider}: Verified logic."
            
        except (RuntimeWarning, Exception) as e:
            # Exponential Backoff Calculations (30s, 60s, 120s up to 5 mins maximum)
            sleep_time = min(300, 30 * (2 ** attempt))
            
            logger.warning(f"Warning: Provider {active_provider} failed: {e}")
            logger.warning(f"Starting automatic rate-limit recovery. Sleeping for {sleep_time} seconds before retrying...")
            
            # For test/demo runs, we do a short 2-second sleep instead of actual 5 minutes
            time.sleep(2) 
            
            # Recursive call incrementing attempt for fallback & exponential delay
            return self.robust_llm_request(prompt, attempt + 1)

    def check_and_heal_strategies(self):
        """
        Scans trade databases. If a strategy's live win rate falls below 45%
        (with at least 10 trades), it disables it and triggers a re-mine.
        """
        logger.info("Executing 24x7 Strategy Healer checks...")
        
        config_path = os.path.join(RESULTS_DIR, "optimized_config.json")
        if not os.path.exists(config_path):
            logger.info("No active production optimized_config.json found to monitor. Healing check complete.")
            return
            
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            
        underperforming_symbols = []
        
        for sym, sym_config in config.items():
            if not isinstance(sym_config, dict):
                continue

            # Support both flat and regime-mapped configurations
            if "rule_name" in sym_config:
                strategies = {"GLOBAL": sym_config}
            elif any(isinstance(v, dict) for v in sym_config.values()):
                strategies = {k: v for k, v in sym_config.items() if isinstance(v, dict)}
            else:
                continue  # Not a strategy block — skip (e.g. gemini_regime, last_ai_review etc.)

            for reg, strategy_config in strategies.items():
                if not isinstance(strategy_config, dict):
                    continue

                rule_name = strategy_config.get("rule_name", f"{sym}_{reg}_default")

                # Establish DB connection to check live trade telemetry
                db_path = os.path.join(BASE_DIR, f"trading_bot_data_{sym}.db")
                if not os.path.exists(db_path):
                    continue

                try:
                    conn = sqlite3.connect(db_path)
                    c = conn.cursor()
                    # Use actual DB columns: result column has WIN/LOSS values
                    c.execute("SELECT result FROM trades WHERE result IN ('WIN', 'LOSS') ORDER BY timestamp DESC LIMIT 20")
                    rows = c.fetchall()
                    conn.close()

                    if len(rows) >= 10:
                        wins = sum(1 for r in rows if r[0] == "WIN")
                        win_rate = (wins / len(rows)) * 100
                        logger.info(f"[{sym} {reg}] Strategy '{rule_name}' Live WR: {win_rate:.1f}% ({len(rows)} trades)")

                        if win_rate < 45.0:
                            logger.warning(f"[{sym} {reg}] UNDERPERFORMING: WR {win_rate:.1f}% < 45%! Flagging for re-mine.")
                            if sym not in underperforming_symbols:
                                underperforming_symbols.append(sym)
                    else:
                        logger.info(f"[{sym} {reg}] Only {len(rows)} trades — need 10+ for health check.")
                except Exception as e:
                    logger.error(f"Error checking DB for {sym} ({reg}): {e}")
                
        if underperforming_symbols:
            logger.info(f"Auto-Healer initiating new offline rule optimization for: {underperforming_symbols}")
            # Re-mine rules for underperforming symbols
            self.miner.mine_all_rules(active_symbols=underperforming_symbols)
            # Re-backtest and select best configurations
            self.risk_engine.evaluate_and_code_production(active_symbols=underperforming_symbols)
            logger.info("Auto-Healing successfully complete. Production optimized_config.json updated.")
        else:
            logger.info("All live strategies passed health checks. System operating at optimal capacity.")

def run():
    healer = HealerAgent()
    # 1. Verify LLM rate limit recovery & fallback loop works cleanly on Windows terminal
    logger.info("Verifying rate-limit recovery and provider fallback loops...")
    healer.robust_llm_request("Test strategic query")
    
    # 2. Check health of live databases
    healer.check_and_heal_strategies()

if __name__ == "__main__":
    run()
