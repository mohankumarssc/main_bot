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
        logger.info("🚀 Bot stabilized. Triggering automated push to GitHub...")
        self.write_healing_log("GITHUB-PUSH", "Running github_agent.py to commit and push working patches.")
        try:
            # We run python scripts/github_agent.py --yes
            cmd = [str(VENV_PYTHON), str(GITHUB_AGENT), "--yes"]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                logger.info("🚀 GitHub push completed successfully.")
                self.write_healing_log("GITHUB-PUSH", "Success: Working patches pushed to remote repository.")
            else:
                logger.warning(f"⚠️ GitHub push exited with code {res.returncode}: {res.stderr}")
                self.write_healing_log("GITHUB-PUSH", f"Warning: Push failed. Exit code {res.returncode}. Output: {res.stderr}")
        except Exception as e:
            logger.error(f"❌ Failed to execute GitHub push: {e}")
            self.write_healing_log("GITHUB-PUSH", f"Error: Failed to execute push command: {e}")

    def analyze_crash_logs(self, error_output: str):
        """Inspects crash stack trace and triggers corresponding recovery agent."""
        logger.info("🕵️ Analyzing stack trace for recovery options...")
        self.write_healing_log("CRASH-DETECTED", "Analyzing crash traceback.")

        # 1. Check for Missing Dependencies
        if "ModuleNotFoundError" in error_output or "ImportError" in error_output:
            logger.info("🚨 Crash caused by missing package/dependency. Invoking Environment Doctor...")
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
            logger.info("🚨 Crash caused by syntax, attribute, or deprecation error. Invoking Code Debugger...")
            self.write_healing_log("HEALING-TRIGGERED", "Invoking Code Debugger to fix codebase.")
            try:
                from agents.code_debugger import CodeDebugger
                dbg = CodeDebugger()
                dbg.run_debugger()
            except ImportError:
                # Fallback CLI launch
                subprocess.run([str(VENV_PYTHON), "-m", "agents.code_debugger"])
            return True

        logger.warning("⚠️ No specific auto-healing rule matched the crash trace.")
        self.write_healing_log("UNRESOLVED-CRASH", "Traceback did not match any auto-healing rules.")
        return False

    def monitor_and_run(self):
        """Continuously spawns, monitors, and auto-heals the trading bot executable."""
        logger.info(f"🐕 Starting Watchdog Healer. Monitoring script: {MAIN_BOT_SCRIPT}")
        self.write_healing_log("WATCHDOG-START", "Initialized trading bot monitoring loop.")

        consecutive_crashes = 0
        
        while True:
            logger.info("🔄 Launching trading bot engine...")
            
            # Start process
            start_time = time.time()
            process = subprocess.Popen(
                [str(VENV_PYTHON), str(MAIN_BOT_SCRIPT)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            # Wait for completion or monitor output
            stdout, stderr = process.communicate()
            exit_code = process.returncode
            run_duration = time.time() - start_time

            if exit_code == 0:
                logger.info("✅ Bot run exited cleanly.")
                self.write_healing_log("BOT-EXIT", "Clean exit with code 0.")
                consecutive_crashes = 0
                time.sleep(30)  # Wait before restart
            else:
                logger.error(f"❌ Trading bot crashed! Exit code: {exit_code}")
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
                logger.info(f"⏳ Sleeping for {delay} seconds before restarting...")
                time.sleep(delay)

if __name__ == "__main__":
    healer = WatchdogHealer()
    healer.monitor_and_run()
