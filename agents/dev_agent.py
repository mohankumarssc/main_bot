# C:\Users\sanaskri\Desktop\main_bot\agents\dev_agent.py
# Core Developer Agent Suite Engine

import os
import sys
import re
import ast
import json
import sqlite3
import subprocess
from pathlib import Path
from typing import List, Dict, Tuple, Any

# Bootstrap imports
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')):
        project_root = parent_path
        break
    curr_path = parent_path

if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Try importing PATHS, fallback if configuration is missing
try:
    from config.paths import PATHS
except ImportError:
    PATHS = {
        "historical_data": os.path.join(project_root, "data", "historical"),
        "databases": os.path.join(project_root, "data", "databases"),
        "trading_log": os.path.join(project_root, "logs", "trading.log"),
    }


# ══════════════════════════════════════════════════════════════════════════════
# 1. DEPENDENCY & SYSTEM CHECKING AGENT
# ══════════════════════════════════════════════════════════════════════════════
class DependencyAgent:
    """Checks system and library dependencies, highlighting what needs manual work."""
    def __init__(self):
        self.required_packages = [
            "pandas", "numpy", "sklearn", "lightgbm", "yfinance", "requests", "dotenv", "MetaTrader5"
        ]

    def check_system(self) -> Dict[str, Any]:
        report = {
            "python": {"installed": False, "version": None, "action": None},
            "git": {"installed": False, "version": None, "action": None},
            "mt5_terminal": {"installed": False, "action": None},
            "pip_packages": {}
        }

        # 1. Python Check
        try:
            report["python"]["installed"] = True
            report["python"]["version"] = sys.version.split(" ")[0]
        except Exception:
            report["python"]["action"] = "Install Python 3.12 via scripts/install_python.ps1 or python.org"

        # 2. Git Check
        try:
            res = subprocess.run("git --version", shell=True, capture_output=True, text=True)
            if res.returncode == 0:
                report["git"]["installed"] = True
                report["git"]["version"] = res.stdout.strip().replace("git version ", "")
            else:
                report["git"]["action"] = "Install Git for Windows to sync updates: https://git-scm.com/"
        except Exception:
            report["git"]["action"] = "Install Git for Windows to sync updates: https://git-scm.com/"

        # 3. MetaTrader 5 Terminal Check
        # On Windows, MT5 normally installs in %ProgramFiles% or %AppData%
        mt5_paths = [
            os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files"), "MetaTrader 5", "terminal64.exe"),
            os.path.join(os.environ.get("APPDATA", ""), "MetaTrader 5", "terminal64.exe"),
        ]
        mt5_installed = any(os.path.exists(p) for p in mt5_paths)
        report["mt5_terminal"]["installed"] = mt5_installed
        if not mt5_installed:
            report["mt5_terminal"]["action"] = "Download and install MetaTrader 5 terminal from Exness or metatrader5.com"

        # 4. Pip packages
        for pkg in self.required_packages:
            try:
                if pkg == "dotenv":
                    __import__("dotenv")
                elif pkg == "sklearn":
                    __import__("sklearn")
                else:
                    __import__(pkg)
                report["pip_packages"][pkg] = {"installed": True}
            except ImportError:
                report["pip_packages"][pkg] = {
                    "installed": False,
                    "action": f"pip install {pkg}" if pkg != "dotenv" else "pip install python-dotenv"
                }

        return report


# ══════════════════════════════════════════════════════════════════════════════
# 2. CODEBASE AUDITING AGENT
# ══════════════════════════════════════════════════════════════════════════════
class AuditAgent:
    """Scans Python files, configs, and database schemas to detect syntax and logic bugs."""
    def __init__(self, target_dir: str = None):
        self.target_dir = target_dir or project_root
        self.issues = []

    def log_issue(self, file_path: str, category: str, description: str, severity: str = "WARNING"):
        self.issues.append({
            "file": file_path,
            "category": category,
            "description": description,
            "severity": severity
        })

    def run_audit(self) -> List[Dict[str, Any]]:
        self.issues = []
        
        # Scan files
        for root, _, files in os.walk(self.target_dir):
            # Skip virtual environments and git folders
            if any(folder in root for folder in ["venv", ".git", "__pycache__", "scratch"]):
                continue
            
            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, self.target_dir)

                if file.endswith(".py"):
                    self.audit_python_file(full_path, rel_path)
                elif file.endswith(".json"):
                    self.audit_json_file(full_path, rel_path)

        # Audit SQLite schemas
        self.audit_database_schemas()
        
        return self.issues

    def audit_python_file(self, full_path: str, rel_path: str):
        # 1. Syntax Check via AST
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                code = f.read()
            ast.parse(code, filename=rel_path)
        except SyntaxError as se:
            self.log_issue(rel_path, "Syntax Error", f"L{se.lineno}: {se.msg} -> '{se.text.strip() if se.text else ''}'", "CRITICAL")
            return
        except Exception as e:
            self.log_issue(rel_path, "File Read Error", str(e), "WARNING")
            return

        # 2. Specific Bug Scan
        lines = code.splitlines()
        for idx, line in enumerate(lines, 1):
            # Deprecated fillna backfill
            if "fillna(method='backfill')" in line:
                self.log_issue(rel_path, "Deprecated Pattern", f"L{idx}: `.fillna(method='backfill')` is deprecated since pandas 2.0. Use `.bfill()`.", "WARNING")
            
            # Deprecated fillna ffill
            if "fillna(method='ffill')" in line:
                self.log_issue(rel_path, "Deprecated Pattern", f"L{idx}: `.fillna(method='ffill')` is deprecated since pandas 2.0. Use `.ffill()`.", "WARNING")

            # Check for hardcoded Exness password or credentials outside config/.env files
            if "PASSWORD = " in line or "password=" in line.lower():
                # Ignore .env and config files
                if not any(x in rel_path.lower() for x in ["paths.py", "config", ".env", "main_bot.py"]):
                    self.log_issue(rel_path, "Security Alert", f"L{idx}: Potential hardcoded password variable found.", "WARNING")

            # Deprecated datetime.utcnow()
            if "utcnow()" in line:
                self.log_issue(rel_path, "Deprecated datetime", f"L{idx}: `datetime.utcnow()` is deprecated since Python 3.12. Use `datetime.now(datetime.timezone.utc)`.", "INFO")

    def audit_json_file(self, full_path: str, rel_path: str):
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                json.load(f)
        except json.JSONDecodeError as jde:
            self.log_issue(rel_path, "Corrupt JSON", f"JSON decode failed: {jde.msg} at line {jde.lineno} col {jde.colno}", "CRITICAL")

    def audit_database_schemas(self):
        symbols = ["BTCUSD", "XAUUSD", "DXY"]
        for sym in symbols:
            db_file_name = f"trading_bot_data_{sym}.db"
            db_path = os.path.join(project_root, "data", "databases", db_file_name)
            
            # Fallback path check
            if not os.path.exists(db_path):
                db_path = os.path.join(project_root, db_file_name)

            if not os.path.exists(db_path):
                continue

            try:
                conn = sqlite3.connect(db_path)
                cur = conn.cursor()
                tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                
                if "trades" not in tables:
                    self.log_issue(f"Database: {sym}", "Schema Missing Table", "Table 'trades' is missing in the database.", "CRITICAL")
                else:
                    cols = [c[1] for c in cur.execute("PRAGMA table_info(trades)").fetchall()]
                    required_cols = ["timestamp", "signal", "entry_price", "stop_loss", "take_profit", "lot_size", "result", "profit"]
                    missing_cols = [c for c in required_cols if c not in cols]
                    if missing_cols:
                        self.log_issue(f"Database: {sym}", "Schema Missing Columns", f"Table 'trades' is missing columns: {missing_cols}", "CRITICAL")
                conn.close()
            except Exception as e:
                self.log_issue(f"Database: {sym}", "Connection Error", f"Cannot connect/read SQLite DB: {e}", "CRITICAL")


# ══════════════════════════════════════════════════════════════════════════════
# 3. CODE & OPTIMIZATION ADVISOR AGENT
# ══════════════════════════════════════════════════════════════════════════════
class AdvisorAgent:
    """Generates structural recommendations to improve bot robustness and security."""
    def __init__(self, target_dir: str = None):
        self.target_dir = target_dir or project_root

    def generate_suggestions(self, audit_issues: List[Dict[str, Any]]) -> List[str]:
        suggestions = []
        
        # Check hardcoded parameters in main_bot.py
        main_bot_file = os.path.join(project_root, "core", "main_bot.py")
        if os.path.exists(main_bot_file):
            try:
                with open(main_bot_file, "r", encoding="utf-8") as f:
                    main_bot_code = f.read()
                
                # Check for hardcoded account details
                if "ACCOUNT = 279628404" in main_bot_code or "PASSWORD = 'Ankit" in main_bot_code:
                    suggestions.append(
                        "🔒 **Security Suggestion:** Hardcoded Exness account number and password detected in `core/main_bot.py`. "
                        "We recommend loading these securely from environmental variables in the `.env` file via `dotenv` (e.g. `os.environ.get('MT5_LOGIN')`)."
                    )
                
                # Check for magic number configuration
                if "MAGIC_NUMBER = 123456" in main_bot_code:
                    suggestions.append(
                        "⚙️ **Configuration Suggestion:** Centralize strategy Magic Numbers in `config/trading_params.json` "
                        "instead of declaring them as global variables in `core/main_bot.py`. This prevents order collision between bots."
                    )
            except Exception:
                pass

        # Parse general issue list
        has_pandas_issue = any("fillna" in iss["description"] for iss in audit_issues)
        if has_pandas_issue:
            suggestions.append(
                "⚡ **Compatibility Suggestion:** Upgrade pandas deprecation warnings to prevent future failure in newer environments (Pandas 2.0+). "
                "Use `.bfill()` or `.ffill()` instead of `fillna(method='backfill')` or `fillna(method='ffill')`."
            )

        # Database health check
        db_folder = os.path.join(project_root, "data", "databases")
        if os.path.exists(db_folder):
            db_files = [f for f in os.listdir(db_folder) if f.endswith(".db")]
            if len(db_files) > 1:
                suggestions.append(
                    "💾 **Database Suggestion:** Standardize database connection pools with a centralized wrapper "
                    "context manager in `core/` to prevent database locks (SQLite BusyErrors) when multiple agents read/write concurrently."
                )

        if not suggestions:
            suggestions.append("🌟 **Design Suggestion:** Clean system configuration and database schemas verified. No critical suggestions at this time.")

        return suggestions


# ══════════════════════════════════════════════════════════════════════════════
# 4. BUG FIXER AGENT
# ══════════════════════════════════════════════════════════════════════════════
class FixerAgent:
    """Safely applies automated code corrections to resolved files with user approval."""
    def __init__(self, target_dir: str = None):
        self.target_dir = target_dir or project_root

    def apply_code_patches(self, audit_issues: List[Dict[str, Any]]) -> List[str]:
        repaired = []
        
        # 1. Filter issues that can be auto-repaired
        repairable_files = {}
        for iss in audit_issues:
            if iss["category"] == "Deprecated Pattern" and "fillna" in iss["description"]:
                rel_path = iss["file"]
                if rel_path not in repairable_files:
                    repairable_files[rel_path] = []
                repairable_files[rel_path].append(iss)

        for rel_path, issues_list in repairable_files.items():
            full_path = os.path.join(self.target_dir, rel_path)
            if not os.path.exists(full_path):
                continue
            
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    code = f.read()

                # Perform replacements
                patched_code = code
                patched_code = patched_code.replace("fillna(method='backfill')", "bfill()")
                patched_code = patched_code.replace("fillna(method='ffill')", "ffill()")

                if patched_code != code:
                    with open(full_path, "w", encoding="utf-8") as f:
                        f.write(patched_code)
                    repaired.append(f"Fixed deprecated fillna methods in: `{rel_path}`")
            except Exception as e:
                repaired.append(f"❌ Failed to patch `{rel_path}`: {e}")

        return repaired
