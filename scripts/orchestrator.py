"""
============================================================
  ORCHESTRATOR
  Runs all 5 trading agents in the redesigned pipeline sequence:
    1. Researcher Agent (Scans data)
    2. Strategy Finder Agent (Mines ML patterns using LightGBM)
    3. Backtester Agent (Vectorized backtesting of rules)
    4. Coder Agent (Extracts optimal configurations)
    5. Visualizer Agent (Generates premium dark-themed charts)
  Logs full progress to trading_agents/results/run_log.txt.
============================================================
"""

import os, sys, time

# Ensure the trading_agents directory is the working root
ORCHESTRATOR_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ORCHESTRATOR_DIR)

RESULTS_DIR = os.path.join(ORCHESTRATOR_DIR, "results")
CHARTS_DIR  = os.path.join(RESULTS_DIR, "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)

LOG_FILE = os.path.join(RESULTS_DIR, "run_log.txt")

# --- Institutional Risk Guards ---
MAX_DAILY_LOSS = 0.06

def log(message):
    print(message)

def check_daily_loss_guard(account_balance, start_of_day_balance):
    daily_pnl_pct = (account_balance - start_of_day_balance) / start_of_day_balance
    if daily_pnl_pct <= -MAX_DAILY_LOSS:
        log("DAILY LOSS GUARD TRIGGERED — no new trades today")
        return False  # block all new entries
    return True


# ── Tee logger: prints to console AND writes to log file ──
class TeeLogger:
    def __init__(self, log_path):
        self.terminal = sys.stdout
        self.log = open(log_path, "w", encoding="utf-8", errors="replace")

    def write(self, message):
        self.terminal.write(message)
        self.log.write(message)
        self.log.flush()

    def flush(self):
        self.terminal.flush()
        self.log.flush()

    def close(self):
        self.log.close()


def run_agent(name, module_func):
    """Run a single agent and time it."""
    print(f"\n{'#'*62}")
    print(f"  STARTING: {name}")
    print(f"{'#'*62}")
    t0 = time.time()
    try:
        module_func()
        elapsed = time.time() - t0
        print(f"\n  COMPLETED: {name} in {elapsed:.1f}s")
    except Exception as e:
        elapsed = time.time() - t0
        print(f"\n  FAILED: {name} after {elapsed:.1f}s")
        print(f"  ERROR: {e}")
        import traceback
        traceback.print_exc()


def main():
    tee = TeeLogger(LOG_FILE)
    sys.stdout = tee

    total_start = time.time()

    print("="*62)
    print("  MULTI-AGENT TRADING PIPELINE — ORCHESTRATOR v2.0 (LightGBM)")
    print(f"  Started at: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*62)

    # ── Agent 1: Researcher (Scans and indexes CSV data) ──
    from agents.researcher_agent import run as run_researcher
    run_agent("Agent 1: Researcher", run_researcher)

    # ── Agent 2: Strategy Finder / Miner (Uses LightGBM + Decision Tree) ──
    from agents.strategy_agent import run as run_strategy
    run_agent("Agent 2: Strategy Miner (LightGBM)", run_strategy)

    # ── Agent 3: Backtester (Runs dynamic vectorized backtests on mined rules) ──
    from agents.tester_agent import run as run_tester
    run_agent("Agent 3: Backtester", run_tester)

    # ── Agent 4: Coder (Selects top strategies and updates config.json) ──
    from agents.coder_agent import run as run_coder
    run_agent("Agent 4: Coder", run_coder)

    # ── Agent 5: Visualizer (Generates premium dark-themed dashboards) ──
    from agents.visualizer_agent import run as run_visualizer
    run_agent("Agent 5: Visualizer", run_visualizer)

    total_elapsed = time.time() - total_start

    print("\n" + "="*62)
    print("  PIPELINE COMPLETE")
    print(f"  Total elapsed: {total_elapsed:.1f}s")
    print(f"  Log saved -> {LOG_FILE}")
    print("="*62)

    print("\n  Output files generated in results/:")
    for root, dirs, files in os.walk(RESULTS_DIR):
        level = root.replace(RESULTS_DIR, "").count(os.sep)
        indent = "    " + "  " * level
        print(f"{indent}{os.path.basename(root)}/")
        sub_indent = "    " + "  " * (level + 1)
        for f in sorted(files):
            fpath = os.path.join(root, f)
            size_kb = os.path.getsize(fpath) / 1024
            print(f"{sub_indent}{f}  ({size_kb:.1f} KB)")

    sys.stdout = tee.terminal
    tee.close()
    print(f"\nFull log written to: {LOG_FILE}")


if __name__ == "__main__":
    main()
