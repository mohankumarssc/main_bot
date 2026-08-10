"""
============================================================
  CONTINUOUS 24x7 AUTONOMOUS ORCHESTRATOR
  ----------------------------------------------------------
  Runs the full, resilient multi-agent pipeline in an infinite loop:
    1. Agent 1: Data Feeder & Quality Guard
    2. Agent 2: Adaptive ML Strategy Miner (Offline)
    3. Agent 3: Real-Time Risk & Signal Engine (Regime Routed)
    4. Agent 4: Auto-Healer, Limit Recovery & Failover
    5. Agent 5: Live Executive Dashboard Visualizer
  
  Integrates a 30-day Walk-Forward online retraining schedule
  to prevent overfitting and ensure transparent explicit rules adapt
  continuously to the latest market regime.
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

import time
import json
from datetime import datetime, timedelta

# Set paths using the central paths configuration
RESULTS_DIR = PATHS["backtest_results"]
CHARTS_DIR  = os.path.join(RESULTS_DIR, "charts")
HISTORY_DIR = os.path.join(RESULTS_DIR, "history")
os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(HISTORY_DIR, exist_ok=True)

LOG_FILE = os.path.join(project_root, "logs", "continuous_run_log.txt")

# --- Configuration ---
CYCLE_WAIT_SECONDS = 300  # 5 minutes between cycles
MAX_CYCLES = 0  # 0 = infinite

# --- Tiered Regime Router ---
# Tier intervals are managed internally by the TieredRegimeRouter class
# SCALPING: 15min | DAY_TRADING: 60min | SWING: 4h

# --- Institutional Risk Guards ---
MAX_DAILY_LOSS = 0.06

def log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8", errors="replace") as f:
            f.write(line + "\n")
    except:
        pass

def check_daily_loss_guard(account_balance, start_of_day_balance):
    daily_pnl_pct = (account_balance - start_of_day_balance) / start_of_day_balance
    if daily_pnl_pct <= -MAX_DAILY_LOSS:
        log("DAILY LOSS GUARD TRIGGERED -- no new trades today")
        return False  # block all new entries
    return True


class TeeLogger:
    def __init__(self, log_path):
        self.terminal = sys.stdout
        self.log = open(log_path, "a", encoding="utf-8", errors="replace")

    def write(self, message):
        try:
            self.terminal.write(message)
        except UnicodeEncodeError:
            # Fallback: encode to terminal's encoding with replace
            safe = message.encode(self.terminal.encoding or "ascii", errors="replace").decode(self.terminal.encoding or "ascii")
            self.terminal.write(safe)
        self.log.write(message)
        self.log.flush()

    def flush(self):
        self.terminal.flush()
        self.log.flush()

    def close(self):
        self.log.close()


# ── Progress tracking ────────────────────────────────────────────────────────
_step_total   = 7   # Total agents per cycle (includes Diagnostics pre-flight)
_step_current = 0   # Current step being run

def progress_bar(step, total, label, status="...", elapsed=None):
    """Print a clean progress line to console."""
    pct   = int((step / total) * 20)           # 20-char wide bar
    bar   = "=" * pct + "-" * (20 - pct)
    time_str = f" {elapsed:.1f}s" if elapsed is not None else ""
    line  = f"  [{bar}] Step {step}/{total}  {status:8s}  {label}{time_str}"
    # Print with carriage return so it updates in-place on the same line
    try:
        print(f"\r{line}", end="", flush=True)
    except Exception:
        pass

def run_agent(name, module_func, step=None):
    """Run a single agent with live progress display."""
    global _step_current
    if step is not None:
        _step_current = step

    # Show STARTING status
    progress_bar(_step_current, _step_total, name, status="RUNNING")
    log(f"  >> STEP {_step_current}/{_step_total}: {name}")
    t0 = time.time()
    try:
        result  = module_func()
        elapsed = time.time() - t0
        progress_bar(_step_current, _step_total, name, status="DONE", elapsed=elapsed)
        print()  # newline after in-place update
        log(f"     PASS [{elapsed:.1f}s] {name}")
        return result
    except Exception as e:
        elapsed = time.time() - t0
        progress_bar(_step_current, _step_total, name, status="FAILED", elapsed=elapsed)
        print()
        log(f"     FAIL [{elapsed:.1f}s] {name} -- {e}")
        import traceback
        traceback.print_exc()
        return None


def save_cycle_history(cycle_num, cycle_results):
    """Save each cycle's results to a timestamped history file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    history_file = os.path.join(HISTORY_DIR, f"cycle_{cycle_num:04d}_{timestamp}.json")
    try:
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump(cycle_results, f, indent=2, ensure_ascii=False)
        log(f"  Cycle history saved => {history_file}")
    except Exception as e:
        log(f"  WARNING: Failed to save cycle history: {e}")


def load_best_strategies():
    """Load best strategies from previous runs for comparison."""
    config_path = os.path.join(RESULTS_DIR, "optimized_config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {}


def run_cycle(cycle_num):
    """Execute one full pipeline cycle with live progress display."""
    global _step_current
    _step_current = 0
    cycle_start = time.time()
    cycle_results = {
        "cycle":     cycle_num,
        "timestamp": datetime.now().isoformat(),
        "agents":    {},
        "winners":   {},
        "status":    "RUNNING"
    }

    print(f"\n{'='*62}")
    print(f"  CYCLE {cycle_num} | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 6 Agents")
    print(f"{'='*62}")
    log(f"\n{'#'*62}")
    log(f"  CYCLE {cycle_num} -- {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"{'#'*62}")

    # Remember previous best strategies for comparison
    prev_best = load_best_strategies()

    # -- Agent 0: Diagnostics Pre-Flight (runs EVERY cycle) --
    from agents.diagnostics_agent import DiagnosticsAgent
    def _run_diagnostics():
        agent = DiagnosticsAgent()
        agent.run_diagnostics()
        return {"issues": len(agent.issues_found), "repairs": len(agent.repairs_made)}
    diag_result = run_agent("Agent 0: Diagnostics Pre-Flight", _run_diagnostics, step=1)
    if diag_result:
        cycle_results["agents"]["diagnostics"] = (
            f"OK ({diag_result.get('issues', 0)} issues, {diag_result.get('repairs', 0)} auto-repairs)"
        )
    else:
        cycle_results["agents"]["diagnostics"] = "FAILED"

    # -- Agent 1: Data Feeder --
    from agents.data_feeder_agent import run as run_feeder
    result_feeder = run_agent("Agent 1: Data Feeder & Quality Guard", run_feeder, step=2)
    cycle_results["agents"]["data_feeder"] = "OK" if result_feeder else "FAILED"

    # -- Check Walk-Forward Retraining Schedule (30-day Retrain Interval) --
    retrain_needed = True
    last_retrain_file = os.path.join(RESULTS_DIR, "last_retrain_time.json")
    if os.path.exists(last_retrain_file):
        try:
            with open(last_retrain_file, "r") as f:
                last_time_str = json.load(f).get("last_retrain_time")
            last_time = datetime.fromisoformat(last_time_str)
            if (datetime.now() - last_time).days < 30:
                retrain_needed = False
                log(f"  [Online Retraining] Mined rules are fresh. Last trained: {last_time.date()}. Retraining skipped this cycle.")
        except Exception as e:
            log(f"  [Online Retraining] Error loading last retrain time: {e}. Defaulting to retraining.")

    # -- Agent 2 & 3: Retraining phase or load cached strategies --
    if retrain_needed:
        # -- Agent 2: Adaptive ML Strategy Miner --
        from agents.adaptive_miner_agent import run as run_miner
        result_miner = run_agent("Agent 2: Strategy Miner (30-day retrain)", run_miner, step=3)
        rules_count = len(result_miner) if result_miner else 0
        cycle_results["agents"]["strategy_miner"] = f"OK ({rules_count} rules)"

        # -- Agent 3: Real-Time Risk & Signal Engine --
        from agents.risk_signal_agent import run as run_risk
        config = run_agent("Agent 3: Risk & Signal Engine", run_risk, step=4)

        # Save timestamp
        try:
            with open(last_retrain_file, "w") as f:
                json.dump({"last_retrain_time": datetime.now().isoformat()}, f)
            log("  [Online Retraining] Walk-Forward retraining cycle successfully recorded.")
        except Exception as e:
            log(f"  WARNING: Failed to save retraining time: {e}")
    else:
        last_date = datetime.fromisoformat(json.load(open(last_retrain_file))["last_retrain_time"]).strftime("%Y-%m-%d") if os.path.exists(last_retrain_file) else "unknown"
        print(f"  [====================] Step 2/6  SKIPPED   Agent 2: Miner (fresh, trained {last_date}, next in {30 - (datetime.now() - datetime.fromisoformat(json.load(open(last_retrain_file)).get('last_retrain_time', datetime.now().isoformat()))).days}d)")
        print(f"  [====================] Step 3/6  SKIPPED   Agent 3: Risk Engine (using cached strategies)")
        config = prev_best
        cycle_results["agents"]["strategy_miner"] = f"SKIPPED (trained {last_date})"
        cycle_results["agents"]["risk_signal"]    = "SKIPPED (cached)"

    # Check if any strategies passed
    csv_path = os.path.join(RESULTS_DIR, "backtest_results.csv")
    passed_count = 0
    if os.path.exists(csv_path):
        try:
            import pandas as pd
            df = pd.read_csv(csv_path)
            passed_count = len(df)
        except:
            pass
    cycle_results["agents"]["risk_signal_evaluation"] = f"OK ({passed_count} passed)"
    cycle_results["agents"]["coder"] = "OK" if config else "NO WINNERS"

    # -- Agent 4: Auto-Healer & Failover --
    from agents.healer_agent import run as run_healer
    run_agent("Agent 4: Healer & Failover", run_healer, step=5)
    cycle_results["agents"]["healer"] = "OK"

    # -- Agent 5: Live Dashboard Visualizer --
    from agents.dashboard_agent import run as run_dashboard
    run_agent("Agent 5: Dashboard Visualizer", run_dashboard, step=6)
    cycle_results["agents"]["visualizer"] = "OK"

    # -- Agent 6: Tiered Regime Router (dual-key failover, multi-timeframe) --
    try:
        from core.regime_router import run as run_router
        router_result = run_agent("Agent 6: Tiered Regime Router", run_router, step=7)
        if router_result:
            evaluated = router_result.get('tiers_evaluated', [])
            skipped   = router_result.get('tiers_skipped', [])
            decisions = router_result.get('decisions', {})
            status    = router_result.get('status', 'unknown')
            cycle_results["agents"]["gemini_router"] = f"OK — {status} | {len(evaluated)} tiers evaluated, {len(skipped)} skipped"
            for sym, tier_decs in decisions.items():
                for tier, dec in tier_decs.items():
                    print(f"     >> {sym}|{tier}: {dec.get('regime','?')} | Risk={dec.get('risk_level','?')} | Conf={dec.get('confidence','?')}")
                    log(f"  [Router] {sym}|{tier}: Regime={dec.get('regime','?')} | Risk={dec.get('risk_level','?')} | Conf={dec.get('confidence','?')}")
        else:
            cycle_results["agents"]["gemini_router"] = "FAILED: No result returned"
    except Exception as e:
        log(f"  WARNING: Tiered Regime Router failed: {e}")
        cycle_results["agents"]["gemini_router"] = f"FAILED: {e}"

    # -- Compare with previous best --
    new_best = load_best_strategies()
    for sym in ("BTCUSD", "XAUUSD"):
        if sym in new_best:
            log(f"  {sym} Active Strategy Catalog successfully loaded for dynamic Regime Routing.")

    cycle_elapsed = time.time() - cycle_start
    cycle_results["elapsed_seconds"] = round(cycle_elapsed, 1)
    cycle_results["status"] = "COMPLETE"

    # Save cycle history
    save_cycle_history(cycle_num, cycle_results)

    # -- Print cycle summary table --
    print(f"\n  {'='*58}")
    print(f"  CYCLE {cycle_num} SUMMARY  |  Total time: {cycle_elapsed:.1f}s  |  {datetime.now().strftime('%H:%M:%S')}")
    print(f"  {'-'*58}")
    print(f"  {'AGENT':<38} {'STATUS'}")
    print(f"  {'-'*58}")
    agent_labels = {
        "diagnostics":           "Agent 0  Diagnostics Pre-Flight",
        "data_feeder":           "Agent 1  Data Feeder",
        "strategy_miner":        "Agent 2  Strategy Miner",
        "risk_signal":           "Agent 3  Risk Engine",
        "healer":                "Agent 4  Healer",
        "visualizer":            "Agent 5  Dashboard",
        "gemini_router":         "Agent 6  Tiered Router",
    }
    for key, label in agent_labels.items():
        status = cycle_results["agents"].get(key, "---")
        icon = "[OK]" if status.startswith("OK") else ("[--]" if "SKIP" in status else "[!!]")
        print(f"  {icon}  {label:<34} {status}")
    print(f"  {'-'*58}")
    print(f"  Strategies in production : {passed_count}")
    print(f"  Next cycle in            : {CYCLE_WAIT_SECONDS}s  ({datetime.fromtimestamp(time.time() + CYCLE_WAIT_SECONDS).strftime('%H:%M:%S')})")
    print(f"  {'='*58}\n")

    log(f"\n  CYCLE {cycle_num} COMPLETE in {cycle_elapsed:.1f}s | {passed_count} strategies active")
    return cycle_results


def main():
    """Main continuous loop."""
    tee = TeeLogger(LOG_FILE)
    sys.stdout = tee

    log("="*62)
    log("  24x7 AUTONOMOUS TRADING AGENT SYSTEM -- CONTINUOUS MODE")
    log(f"  Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"  Cycle interval: {CYCLE_WAIT_SECONDS}s")
    log(f"  Max cycles: {'INFINITE' if MAX_CYCLES == 0 else MAX_CYCLES}")
    log("="*62)

    cycle_num = 0
    total_start = time.time()

    try:
        while True:
            cycle_num += 1

            # Check max cycles
            if MAX_CYCLES > 0 and cycle_num > MAX_CYCLES:
                log(f"\n  Reached max cycles ({MAX_CYCLES}). Stopping.")
                break

            # Run one full cycle
            try:
                cycle_results = run_cycle(cycle_num)
            except Exception as e:
                log(f"\n  CYCLE {cycle_num} CRASHED: {e}")
                import traceback
                traceback.print_exc()

            # Wait before next cycle
            log(f"\n  Waiting {CYCLE_WAIT_SECONDS}s before next cycle...")
            log(f"  Next cycle at: {datetime.fromtimestamp(time.time() + CYCLE_WAIT_SECONDS).strftime('%H:%M:%S')}")
            time.sleep(CYCLE_WAIT_SECONDS)

    except KeyboardInterrupt:
        total_elapsed = time.time() - total_start
        log(f"\n  STOPPED by user after {cycle_num} cycles ({total_elapsed:.0f}s total)")
    finally:
        sys.stdout = tee.terminal
        tee.close()
        print(f"\nFull log written to: {LOG_FILE}")


if __name__ == "__main__":
    main()
