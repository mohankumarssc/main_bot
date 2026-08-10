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

# Fix Windows console encoding for emoji log messages
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import os
import re
import json
import sqlite3
import pandas as pd
from typing import List, Dict

# Paths
BASE_DIR = project_root
HISTORICAL_DIR = PATHS["historical_data"]
CONFIG_PATH = PATHS["optimized_config"]
MAIN_BOT_PATH = os.path.join(project_root, "core", "main_bot.py")
REPORT_PATH = os.path.join(project_root, "scratch", "diagnostics_report.md")

# ── New: known-bad patterns for SL/BE constants (financial logic bugs) ──────
SL_PARAM_CHECKS = {
    "ATR_MULT_BREAK_EVEN": {"max_safe": 0.8, "recommended": 1.2,
        "reason": "Value below 0.8x ATR triggers breakeven too early, causing 0.00-profit exits on normal pullbacks."},
    "ATR_MULT_TRAIL":      {"max_safe": 1.2, "recommended": 2.0,
        "reason": "Value below 1.2x ATR places trailing SL too close to price; hit instantly on first retracement."},
}

class DiagnosticsAgent:
    def __init__(self):
        self.issues_found = []
        self.repairs_made = []

    def log_issue(self, category: str, description: str, severity: str = "WARNING"):
        self.issues_found.append({
            "category": category,
            "description": description,
            "severity": severity
        })

    def log_repair(self, description: str):
        self.repairs_made.append(description)

    def run_diagnostics(self):
        print("🔍 Running Diagnostics Agent...")
        self.check_files_and_directories()
        self.check_database_schemas()
        self.check_indicator_calculation_compatibility()
        self.check_deprecated_code_patterns()
        self.check_sl_management_constants()           # NEW — detects breakeven/trail parameter bugs
        self.audit_trade_performance_patterns()        # NEW — detects profit-reversal patterns in live DB
        self.generate_report()
        print(f"✅ Diagnostics completed. Found {len(self.issues_found)} issues. Applied {len(self.repairs_made)} repairs.")

    def check_files_and_directories(self):
        print("  - Checking directories and config files...")
        # Check historical data directory
        if not os.path.exists(HISTORICAL_DIR):
            self.log_issue("Data Folder", f"Historical data directory not found at {HISTORICAL_DIR}", "CRITICAL")
        else:
            files = os.listdir(HISTORICAL_DIR)
            btcusd_files = [f for f in files if "btcusd" in f.lower()]
            xauusd_files = [f for f in files if "xauusd" in f.lower()]
            
            if not btcusd_files:
                self.log_issue("Data Folder", "No BTCUSD CSV data files found in historical_data", "CRITICAL")
            if not xauusd_files:
                self.log_issue("Data Folder", "No XAUUSD CSV data files found in historical_data", "CRITICAL")

        # Check strategy configurations catalog
        if not os.path.exists(CONFIG_PATH):
            self.log_issue("Configuration", f"optimized_config.json not found at {CONFIG_PATH}", "CRITICAL")
        else:
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    json.load(f)
            except json.JSONDecodeError as e:
                self.log_issue("Configuration", f"optimized_config.json is corrupted: {e}", "CRITICAL")

    def check_database_schemas(self):
        print("  - Checking SQLite database schemas...")
        symbols = ["BTCUSD", "XAUUSD", "DXY"]
        for sym in symbols:
            db_path = PATHS.get(f"{sym.lower().replace('usd', '')}_db")
            if not os.path.exists(db_path):
                self.log_issue("Database", f"Database file not found: trading_bot_data_{sym}.db (Will be created automatically on run)", "INFO")
                continue

            try:
                conn = sqlite3.connect(db_path)
                tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                
                if "trades" not in tables:
                    self.log_issue("Database", f"Table 'trades' missing in trading_bot_data_{sym}.db", "CRITICAL")
                else:
                    cols = [c[1] for c in conn.execute("PRAGMA table_info(trades)").fetchall()]
                    required_cols = ["timestamp", "signal", "entry_price", "stop_loss", "take_profit", "lot_size"]
                    missing_cols = [c for c in required_cols if c not in cols]
                    if missing_cols:
                        self.log_issue("Database", f"Database {sym} trades table is missing columns: {missing_cols}", "CRITICAL")
                conn.close()
            except Exception as e:
                self.log_issue("Database", f"Could not read database for {sym}: {e}", "CRITICAL")

    def check_indicator_calculation_compatibility(self):
        print("  - Verifying indicator coverage in main_bot.py vs optimized_config.json...")
        if not os.path.exists(CONFIG_PATH) or not os.path.exists(MAIN_BOT_PATH):
            return

        # Load main_bot calculate_indicators_dynamic output columns
        try:
            with open(MAIN_BOT_PATH, "r", encoding="utf-8") as f:
                bot_code = f.read()

            # Find all df["column_name"] definitions inside calculate_indicators_dynamic
            indicators_func = re.search(r"def calculate_indicators_dynamic\(self, df\):(.*?)def check_signal_proximity", bot_code, re.DOTALL)
            calculated_features = set()
            if indicators_func:
                content = indicators_func.group(1)
                matches = re.findall(r'df\["([^"]+)"\]', content)
                calculated_features.update(matches)
                # Also include close, high, low, open, volume columns
                calculated_features.update(["close", "high", "low", "open", "volume"])

            # Load configuration strategy conditions
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)

            missing_features = {}
            for sym, sym_group in config.items():
                if not isinstance(sym_group, dict): continue
                for style, style_group in sym_group.items():
                    if not isinstance(style_group, dict): continue
                    for risk, risk_group in style_group.items():
                        if not isinstance(risk_group, dict): continue
                        for regime, strategy in risk_group.items():
                            if not isinstance(strategy, dict): continue
                            for cond in strategy.get("conditions", []):
                                feat = cond.get("feature")
                                if feat and feat not in calculated_features:
                                    if feat not in missing_features:
                                        missing_features[feat] = []
                                    missing_features[feat].append(strategy.get("rule_name"))

            for feat, rules in missing_features.items():
                self.log_issue("Indicator Bug", f"Feature '{feat}' is required by strategies {rules} but is NOT calculated in main_bot.py!", "CRITICAL")

        except Exception as e:
            self.log_issue("Diagnostics Code", f"Failed to complete indicators compatibility check: {e}", "WARNING")

    def check_deprecated_code_patterns(self):
        print("  - Inspecting main_bot.py for deprecated code/patterns...")
        if not os.path.exists(MAIN_BOT_PATH):
            return

        try:
            with open(MAIN_BOT_PATH, "r", encoding="utf-8") as f:
                code = f.read()

            # 1. Check for deprecated pandas fillna(method='backfill')
            if "fillna(method='backfill')" in code:
                self.log_issue("Code Bug", "Found deprecated pandas pattern: fillna(method='backfill'). This causes errors in pandas 2.0+.", "WARNING")
                # Auto-repair
                new_code = code.replace("fillna(method='backfill')", "bfill()")
                with open(MAIN_BOT_PATH, "w", encoding="utf-8") as f:
                    f.write(new_code)
                self.log_repair("Replaced deprecated `fillna(method='backfill')` with `.bfill()` in main_bot.py")

            # 2. Check for Sunday block UTC day logic
            if "datetime.datetime.utcnow().weekday() == 6" in code:
                # utcnow is deprecated in python 3.12+
                self.log_issue("Code Warning", "Found deprecated UTC datetime pattern: `utcnow()`. (utcnow is deprecated since Python 3.12, use timezone-aware datetime or UTC zone instead).", "INFO")

        except Exception as e:
            self.log_issue("Diagnostics Code", f"Failed to run code patterns check: {e}", "WARNING")

    # ─────────────────────────────────────────────────────────────────────────
    # NEW: Check SL/Breakeven management constants in main_bot.py
    # ─────────────────────────────────────────────────────────────────────────
    def check_sl_management_constants(self):
        """Reads ATR multiplier constants directly from main_bot.py source and
        flags values that are known to cause profit-reversal / 0.0-profit exits."""
        print("  - Auditing SL/breakeven management constants in main_bot.py...")
        if not os.path.exists(MAIN_BOT_PATH):
            return
        try:
            with open(MAIN_BOT_PATH, "r", encoding="utf-8") as f:
                code = f.read()

            for const_name, spec in SL_PARAM_CHECKS.items():
                # Extract the numeric value assigned to this constant
                match = re.search(rf"^{const_name}\s*=\s*([\d.]+)", code, re.MULTILINE)
                if not match:
                    self.log_issue(
                        "SL Parameter",
                        f"Constant '{const_name}' not found in main_bot.py.",
                        "WARNING"
                    )
                    continue
                current_val = float(match.group(1))
                if current_val < spec["max_safe"]:
                    # Auto-repair: replace the bad value with recommended
                    old_line = match.group(0)
                    new_line = old_line.replace(str(current_val), str(spec["recommended"]))
                    code = code.replace(old_line, new_line, 1)
                    self.log_issue(
                        "SL Parameter (AUTO-FIXED)",
                        f"{const_name} was {current_val} (unsafe, < {spec['max_safe']}). "
                        f"Auto-corrected to {spec['recommended']}. Reason: {spec['reason']}",
                        "CRITICAL"
                    )
                    self.log_repair(
                        f"Auto-corrected {const_name}: {current_val} -> {spec['recommended']}"
                    )

            # Write corrected file back
            if self.repairs_made:
                with open(MAIN_BOT_PATH, "w", encoding="utf-8") as f:
                    f.write(code)
                print("  - SL constant auto-repair applied and saved to main_bot.py")

        except Exception as e:
            self.log_issue("SL Parameter Audit", f"Failed to audit SL constants: {e}", "WARNING")

    # ─────────────────────────────────────────────────────────────────────────
    # NEW: Audit live trade DB for profit-reversal patterns
    # ─────────────────────────────────────────────────────────────────────────
    def audit_trade_performance_patterns(self):
        """Queries the live SQLite trade databases for statistical patterns
        that reveal the breakeven/trailing-stop bugs:
          - High percentage of trades closing at exactly 0 profit
          - WIN rate is high but average profit-per-WIN is near zero
          - LOSS rate spikes after trades were initially in profit
        Reports these as CRITICAL issues with recommended constant changes.
        """
        print("  - Auditing live trade performance patterns (profit-reversal detection)...")

        symbols = [("BTCUSD", PATHS.get("btc_db") or ""), ("XAUUSD", PATHS.get("xau_db") or "")]
        for sym, db_path in symbols:
            if not db_path or not os.path.exists(db_path):
                continue
            try:
                conn = sqlite3.connect(db_path)
                rows = conn.execute(
                    "SELECT profit, result FROM trades WHERE result IN ('WIN','LOSS') ORDER BY timestamp DESC LIMIT 200"
                ).fetchall()
                conn.close()
                if not rows:
                    continue

                total         = len(rows)
                wins          = [r for r in rows if r[1] == "WIN"]
                near_zero_wins = [r for r in wins if r[0] is not None and abs(r[0]) < 2.0]

                win_rate       = len(wins) / total * 100
                avg_win_profit = sum(r[0] for r in wins if r[0] is not None) / len(wins) if wins else 0
                near_zero_pct  = len(near_zero_wins) / len(wins) * 100 if wins else 0

                # Pattern 1: Many winning trades closing at near-zero profit (BE bug)
                if near_zero_pct > 25:
                    self.log_issue(
                        f"Performance Pattern [{sym}]",
                        f"{near_zero_pct:.0f}% of winning trades closed with profit < $2.00. "
                        f"Root cause: ATR_MULT_BREAK_EVEN is too small — SL is moved to entry too "
                        f"early and price normal pullback stops out at 0.0. "
                        f"Recommended: Increase ATR_MULT_BREAK_EVEN to 1.2+.",
                        "CRITICAL"
                    )

                # Pattern 2: High win rate but low average win (trail too tight)
                if win_rate > 65 and avg_win_profit < 10.0 and total >= 30:
                    self.log_issue(
                        f"Performance Pattern [{sym}]",
                        f"Win rate is high ({win_rate:.1f}%) but avg profit/WIN is only ${avg_win_profit:.2f}. "
                        f"Root cause: ATR_MULT_TRAIL is too tight — trailing stop cuts winners short. "
                        f"Recommended: Increase ATR_MULT_TRAIL to 2.0+.",
                        "CRITICAL"
                    )

                print(f"    [{sym}] {total} trades | WR={win_rate:.1f}% | Avg WIN=${avg_win_profit:.2f} | Near-zero exits={near_zero_pct:.1f}%")

            except Exception as e:
                self.log_issue(f"Trade Audit [{sym}]", f"Could not query trade DB: {e}", "WARNING")

    def generate_report(self):
        report_md = f"""# Trading Bot Diagnostics Report
*Generated on: {pd.Timestamp.now().isoformat()}*

## Summary
* **Issues Found:** {len(self.issues_found)}
* **Repairs Automatically Made:** {len(self.repairs_made)}

---

## 🛠️ Automatically Applied Repairs
"""
        if not self.repairs_made:
            report_md += "*No automatic repairs were required.*\n"
        else:
            for rep in self.repairs_made:
                report_md += f"- [x] {rep}\n"

        report_md += "\n## ⚠️ Issues Requiring Action\n"
        if not self.issues_found:
            report_md += "🎉 **No issues found! All systems are operating cleanly.**\n"
        else:
            # Sort by severity
            sev_map = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
            sorted_issues = sorted(self.issues_found, key=lambda x: sev_map.get(x["severity"], 3))
            
            report_md += "| Category | Severity | Description |\n|---|---|---|\n"
            for iss in sorted_issues:
                sev_icon = "🔴" if iss["severity"] == "CRITICAL" else "🟡" if iss["severity"] == "WARNING" else "🔵"
                report_md += f"| {iss['category']} | {sev_icon} **{iss['severity']}** | {iss['description']} |\n"

        report_md += """
---
*Note: Keep this script under the `scratch/` directory. You can run it locally in your terminal using:*
```bash
python scratch/diagnostics_agent.py
```
"""
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(report_md)

if __name__ == "__main__":
    agent = DiagnosticsAgent()
    agent.run_diagnostics()
