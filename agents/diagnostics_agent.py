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
Diagnostics & Auto-Repair Agent
=================================
Automated diagnostic tool that scans files, databases, configurations, 
and code patterns to identify bugs and database/data feeder issues.
"""

import os
import re
import json
import sqlite3
import pandas as pd
from typing import List, Dict

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORICAL_DIR = r"PATHS["historical_data"]"
RESULTS_DIR = os.path.join(BASE_DIR, "trading_agents", "results")
CONFIG_PATH = os.path.join(RESULTS_DIR, "optimized_config.json")
MAIN_BOT_PATH = os.path.join(BASE_DIR, "main_bot.py")
REPORT_PATH = os.path.join(BASE_DIR, "scratch", "diagnostics_report.md")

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
            db_path = os.path.join(BASE_DIR, f"trading_bot_data_{sym}.db")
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
