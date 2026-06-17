# C:\Users\sanaskri\Desktop\main_bot\agents\watchdog_healer.py
# Agent 3: Watchdog Healer

import os
import sys
import time
import subprocess
import logging
import datetime
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [WATCHDOG-HEALER] - %(levelname)s - %(message)s')
logger = logging.getLogger("WatchdogHealer")

# Fix Windows console encoding for emoji log messages and standard outputs
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
if sys.stderr.encoding and sys.stderr.encoding.lower() != 'utf-8':
    try:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
HEALING_LOG = PROJECT_ROOT / "logs" / "healing_log.txt"
VENV_PYTHON = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
MAIN_BOT_SCRIPT = PROJECT_ROOT / "core" / "main_bot.py"
GITHUB_AGENT = PROJECT_ROOT / "scripts" / "github_agent.py"

class WatchdogHealer:
    def __init__(self):
        self.log_file = HEALING_LOG
        self._ensure_log_dir()

    def _ensure_log_dir(self):
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def write_healing_log(self, status: str, details: str):
        """Logs watchdog status events."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"\n[{timestamp}] [WATCHDOG] Status: {status} | Details: {details}\n"
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(entry)

    def auto_push_to_github(self):
        """Pushes working changes to GitHub using the existing github_agent.py."""
        logger.info("[PUSH] Bot stabilized. Triggering automated push to GitHub...")
        self.write_healing_log("GITHUB-PUSH", "Running github_agent.py to commit and push working patches.")
        try:
            # We run python scripts/github_agent.py --yes
            cmd = [str(VENV_PYTHON), str(GITHUB_AGENT), "--yes"]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                logger.info("[PUSH] GitHub push completed successfully.")
                self.write_healing_log("GITHUB-PUSH", "Success: Working patches pushed to remote repository.")
            else:
                logger.warning(f"[WARNING] GitHub push exited with code {res.returncode}: {res.stderr}")
                self.write_healing_log("GITHUB-PUSH", f"Warning: Push failed. Exit code {res.returncode}. Output: {res.stderr}")
        except Exception as e:
            logger.error(f"[ERROR] Failed to execute GitHub push: {e}")
            self.write_healing_log("GITHUB-PUSH", f"Error: Failed to execute push command: {e}")

    def analyze_crash_logs(self, error_output: str):
        """Inspects crash stack trace and triggers corresponding recovery agent."""
        logger.info("[WATCHDOG] Analyzing stack trace for recovery options...")
        self.write_healing_log("CRASH-DETECTED", "Analyzing crash traceback.")

        # 1. Check for Missing Dependencies
        if "ModuleNotFoundError" in error_output or "ImportError" in error_output:
            logger.info("[HEALING] Crash caused by missing package/dependency. Invoking Environment Doctor...")
            self.write_healing_log("HEALING-TRIGGERED", "Invoking Environment Doctor to install dependencies.")
            try:
                from agents.environment_doctor import EnvironmentDoctor
                doc = EnvironmentDoctor()
                doc.run_doctor()
            except ImportError:
                # Fallback CLI launch
                subprocess.run([str(VENV_PYTHON), "-m", "agents.environment_doctor"])
            return True

        # 2. Check for Syntax or Deprecation Bugs
        if "SyntaxError" in error_output or "AttributeError" in error_output or "ValueError" in error_output or "fillna" in error_output:
            logger.info("[HEALING] Crash caused by syntax, attribute, or deprecation error. Invoking Code Debugger...")
            self.write_healing_log("HEALING-TRIGGERED", "Invoking Code Debugger to fix codebase.")
            try:
                from agents.code_debugger import CodeDebugger
                dbg = CodeDebugger()
                dbg.run_debugger()
            except ImportError:
                # Fallback CLI launch
                subprocess.run([str(VENV_PYTHON), "-m", "agents.code_debugger"])
            return True

        logger.warning("[WARNING] No specific auto-healing rule matched the crash trace.")
        self.write_healing_log("UNRESOLVED-CRASH", "Traceback did not match any auto-healing rules.")
        return False

    def monitor_and_run(self):
        """Continuously spawns, monitors, and auto-heals the trading bot executable."""
        logger.info(f"[WATCHDOG] Starting Watchdog Healer. Monitoring script: {MAIN_BOT_SCRIPT}")
        self.write_healing_log("WATCHDOG-START", "Initialized trading bot monitoring loop.")

        # Clean up any existing main_bot.py processes to avoid port/execution conflicts
        try:
            import psutil
            current_pid = os.getpid()
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmd = proc.info['cmdline']
                    if cmd and any("main_bot.py" in part for part in cmd) and proc.info['pid'] != current_pid:
                        logger.info(f"[WATCHDOG] Found existing main_bot.py process (PID {proc.info['pid']}). Terminating it...")
                        proc.terminate()
                        proc.wait(timeout=5)
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"[WARNING] Failed to clean up existing processes: {e}")

        consecutive_crashes = 0
        stdout_log = PROJECT_ROOT / "logs" / "trading.log"
        stderr_log = PROJECT_ROOT / "logs" / "trading_stderr.log"
        
        while True:
            logger.info("[WATCHDOG] Launching trading bot engine...")
            
            # Start process
            start_time = time.time()
            try:
                with open(stdout_log, "a", encoding="utf-8") as out_f, open(stderr_log, "w", encoding="utf-8") as err_f:
                    # Run main_bot.py with "-u" for unbuffered output to ensure real-time log writes
                    process = subprocess.Popen(
                        [str(VENV_PYTHON), "-u", str(MAIN_BOT_SCRIPT), "--symbol", "BOTH", "--mode", "continuous"],
                        stdout=out_f,
                        stderr=err_f,
                        text=True
                    )
                # Wait for completion
                exit_code = process.wait()
            except Exception as e:
                logger.error(f"[ERROR] Failed to start/wait for bot process: {e}")
                exit_code = -1
                
            run_duration = time.time() - start_time

            # Read stderr log
            stderr = ""
            if stderr_log.exists():
                try:
                    with open(stderr_log, "r", encoding="utf-8", errors="replace") as f:
                        stderr = f.read()
                except Exception as e:
                    logger.error(f"[ERROR] Error reading stderr log: {e}")

            if exit_code == 0:
                logger.info("[OK] Bot run exited cleanly.")
                self.write_healing_log("BOT-EXIT", "Clean exit with code 0.")
                consecutive_crashes = 0
                time.sleep(30)  # Wait before restart
            else:
                logger.error(f"[ERROR] Trading bot crashed! Exit code: {exit_code}")
                if stderr:
                    logger.error(f"Traceback:\n{stderr}")
                
                # Try healing the crash
                fixed = self.analyze_crash_logs(stderr)
                consecutive_crashes += 1

                # If the bot was running fine for more than 60 seconds and now crashes,
                # or if the fix stabilized it, trigger a push.
                if fixed and run_duration > 60:
                    self.auto_push_to_github()

                # Exponential backoff on persistent crashes to avoid CPU thrashing
                delay = min(300, 5 * (2 ** consecutive_crashes))
                logger.info(f"[WAIT] Sleeping for {delay} seconds before restarting...")
                time.sleep(delay)

if __name__ == "__main__":
    healer = WatchdogHealer()
    healer.monitor_and_run()
