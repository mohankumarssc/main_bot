import os
import sys
import shutil
import glob
import re

ROOT_DIR = r"C:\Users\sanaskri\Desktop\main_bot"
MIGRATION_LOG = os.path.join(ROOT_DIR, "logs", "migration_log.txt")
PATH_FIXES_LOG = os.path.join(ROOT_DIR, "logs", "path_fixes.log")

DIRS_TO_CREATE = [
    "core", "agents", "strategies/deployed", "strategies/testing", 
    "strategies/rejected", "strategies/backtest_results", "data/historical", 
    "data/live", "data/databases", "models", "account", 
    "reports/daily", "reports/backtest", "reports/analysis", "logs", 
    "config", "scripts", "saas", "scratch"
]

def ensure_dirs():
    for d in DIRS_TO_CREATE:
        path = os.path.join(ROOT_DIR, d.replace("/", os.sep))
        os.makedirs(path, exist_ok=True)
        print(f"[DIR] Created/Verified: {d}")

def migrate_files():
    # Setup migration logger
    os.makedirs(os.path.join(ROOT_DIR, "logs"), exist_ok=True)
    f_log = open(MIGRATION_LOG, "w", encoding="utf-8")
    
    def move_file(src, dst):
        if not os.path.exists(src):
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            shutil.move(src, dst)
            msg = f"[MOVE] {os.path.relpath(src, ROOT_DIR)} -> {os.path.relpath(dst, ROOT_DIR)}"
            print(msg)
            f_log.write(msg + "\n")
        except Exception as e:
            msg = f"[ERROR] Failed to move {src} -> {dst}: {e}"
            print(msg)
            f_log.write(msg + "\n")

    # 1. Databases (.db)
    for db in glob.glob(os.path.join(ROOT_DIR, "AI agents", "*.db")):
        move_file(db, os.path.join(ROOT_DIR, "data", "databases", os.path.basename(db)))
        
    # 2. Historical Price Data (.csv)
    for csv in glob.glob(os.path.join(ROOT_DIR, "historical_data", "*.csv")):
        move_file(csv, os.path.join(ROOT_DIR, "data", "historical", os.path.basename(csv)))

    # 3. Backtest Results (Excel, CSV summaries)
    for xlsx in glob.glob(os.path.join(ROOT_DIR, "AI agents", "*.xlsx")):
        move_file(xlsx, os.path.join(ROOT_DIR, "strategies", "backtest_results", os.path.basename(xlsx)))
    for xlsx in glob.glob(os.path.join(ROOT_DIR, "*.xlsx")):
        move_file(xlsx, os.path.join(ROOT_DIR, "strategies", "backtest_results", os.path.basename(xlsx)))
    for csv in glob.glob(os.path.join(ROOT_DIR, "AI agents", "*Trades.csv")):
        move_file(csv, os.path.join(ROOT_DIR, "strategies", "backtest_results", os.path.basename(csv)))
    for csv in glob.glob(os.path.join(ROOT_DIR, "AI agents", "*_Trades.csv")):
        move_file(csv, os.path.join(ROOT_DIR, "strategies", "backtest_results", os.path.basename(csv)))

    # 4. Core live trading bot code
    move_file(os.path.join(ROOT_DIR, "AI agents", "main_bot.py"), os.path.join(ROOT_DIR, "core", "main_bot.py"))

    # 5. Core agents
    agent_src_dir = os.path.join(ROOT_DIR, "AI agents", "trading_agents", "agents")
    if os.path.exists(agent_src_dir):
        for py in glob.glob(os.path.join(agent_src_dir, "*.py")):
            basename = os.path.basename(py)
            if basename == "live_dashboard_agent.py":
                dst_name = "dashboard_agent.py"
            elif basename == "groq_regime_router.py":
                dst_name = "regime_router.py"
                move_file(py, os.path.join(ROOT_DIR, "core", dst_name))
                continue
            else:
                dst_name = basename
            move_file(py, os.path.join(ROOT_DIR, "agents", dst_name))
    move_file(os.path.join(ROOT_DIR, "AI agents", "scratch", "diagnostics_agent.py"), os.path.join(ROOT_DIR, "agents", "diagnostics_agent.py"))

    # 6. Account data folders
    for acc in ["account_data_BTCUSD", "account_data_XAUUSD"]:
        src_dir = os.path.join(ROOT_DIR, "AI agents", acc)
        if os.path.exists(src_dir):
            for file in glob.glob(os.path.join(src_dir, "*")):
                basename = os.path.basename(file)
                # Suffix model configs to prevent collisions in target folder
                if "trading_model" in basename:
                    basename = f"trading_model_{acc.split('_')[-1]}.json"
                move_file(file, os.path.join(ROOT_DIR, "account", "account_279628404", basename))

    # 7. Reports & Analysis documents
    move_file(os.path.join(ROOT_DIR, "AI agents", "db_trade_analysis_report.md"), os.path.join(ROOT_DIR, "reports", "analysis", "db_trade_analysis_report.md"))
    for md in glob.glob(os.path.join(ROOT_DIR, "AI agents", "scratch", "*.md")):
        move_file(md, os.path.join(ROOT_DIR, "reports", "analysis", os.path.basename(md)))
    
    # 8. Scripts / Utilities
    move_file(os.path.join(ROOT_DIR, "AI agents", "check_db.py"), os.path.join(ROOT_DIR, "scripts", "check_db.py"))
    move_file(os.path.join(ROOT_DIR, "AI agents", "test_gemini.py"), os.path.join(ROOT_DIR, "scripts", "test_gemini.py"))
    
    scratch_src_dir = os.path.join(ROOT_DIR, "AI agents", "scratch")
    if os.path.exists(scratch_src_dir):
        for py in glob.glob(os.path.join(scratch_src_dir, "*.py")):
            move_file(py, os.path.join(ROOT_DIR, "scripts", os.path.basename(py)))
        for ps1 in glob.glob(os.path.join(scratch_src_dir, "*.ps1")):
            move_file(ps1, os.path.join(ROOT_DIR, "scripts", os.path.basename(ps1)))
    
    for f in ["backtest_for_ai.py", "optimizer.py", "ml_trade_logger.py"]:
        move_file(os.path.join(ROOT_DIR, f), os.path.join(ROOT_DIR, "scripts", f))
        
    # Multi-agent orchestrator files
    ta_dir = os.path.join(ROOT_DIR, "AI agents", "trading_agents")
    if os.path.exists(ta_dir):
        for py in glob.glob(os.path.join(ta_dir, "*.py")):
            move_file(py, os.path.join(ROOT_DIR, "scripts", os.path.basename(py)))

    # 9. Config files
    move_file(os.path.join(ROOT_DIR, "AI agents", "trading_agents", "results", "news_sentiment.json"), os.path.join(ROOT_DIR, "data", "live", "news_sentiment.json"))
    move_file(os.path.join(ROOT_DIR, "AI agents", "trading_agents", "results", "optimized_config.json"), os.path.join(ROOT_DIR, "data", "live", "optimized_config.json"))
    move_file(os.path.join(ROOT_DIR, "AI agents", "trading_agents", "data", "optimized_config.json"), os.path.join(ROOT_DIR, "config", "optimized_config.json"))
    move_file(os.path.join(ROOT_DIR, "AI agents", ".env"), os.path.join(ROOT_DIR, ".env")) # Env stays in root

    # 10. Legacy bot code
    move_file(os.path.join(ROOT_DIR, "main_bot.py"), os.path.join(ROOT_DIR, "scratch", "legacy_main_bot_root.py"))

    # Cleanup empty source folders (except scratch)
    for folder in ["historical_data", "AI agents/trading_agents/agents", "AI agents/trading_agents/data", "AI agents/trading_agents/results", "AI agents/trading_agents", "AI agents/scratch/visual_reports", "AI agents/scratch/expanded_xlsx", "AI agents/scratch", "AI agents"]:
        path = os.path.join(ROOT_DIR, folder.replace("/", os.sep))
        if os.path.exists(path) and os.path.isdir(path) and not os.listdir(path):
            try:
                os.rmdir(path)
                print(f"[CLEANUP] Removed empty folder: {folder}")
            except Exception as e:
                print(f"[CLEANUP] Could not remove empty folder {folder}: {e}")

    f_log.close()

def fix_python_paths():
    """Scan all .py files recursively and replace hardcoded path strings with PATHS lookup."""
    f_fixes = open(PATH_FIXES_LOG, "w", encoding="utf-8")
    
    # Robust header block to dynamically resolve the project root and load paths
    header_block = (
        "import sys\n"
        "import os\n"
        "# Bootstrap import system to find the project root\n"
        "curr_path = os.path.abspath(__file__)\n"
        "project_root = None\n"
        "while True:\n"
        "    parent_path = os.path.dirname(curr_path)\n"
        "    if parent_path == curr_path:\n"
        "        project_root = os.path.dirname(os.path.abspath(__file__))\n"
        "        break\n"
        "    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')) or os.path.exists(os.path.join(parent_path, 'config', 'paths.py')):\n"
        "        project_root = parent_path\n"
        "        break\n"
        "    curr_path = parent_path\n"
        "if project_root not in sys.path:\n"
        "    sys.path.insert(0, project_root)\n"
        "from config.paths import PATHS\n\n"
    )

    py_pattern = os.path.join(ROOT_DIR, "**", "*.py")
    for filepath in glob.glob(py_pattern, recursive=True):
        if "path_manager.py" in filepath or "paths.py" in filepath or ".git" in filepath or "venv" in filepath:
            continue
            
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Create backup
        backup_path = filepath + ".bak"
        with open(backup_path, "w", encoding="utf-8") as f_bak:
            f_bak.write(content)

        changes = 0

        # Replace standard hardcoded paths
        replacements = [
            (r'C:\Users\sanaskri\Desktop\main_bot\historical_data', 'PATHS["historical_data"]'),
            (r'C:\\Users\\sanaskri\\Desktop\\main_bot\\historical_data', 'PATHS["historical_data"]'),
            (r'C:/Users/sanaskri/Desktop/main_bot/historical_data', 'PATHS["historical_data"]'),
            (r'trading_agents/data/optimized_config.json', 'PATHS["optimized_config_router"]'),
            (r'trading_agents/results/optimized_config.json', 'PATHS["optimized_config"]'),
            (r'trading_agents/results/news_sentiment.json', 'PATHS["news_sentiment"]'),
            (r'trading_bot_data_BTCUSD.db', 'PATHS["btc_db"]'),
            (r'trading_bot_data_XAUUSD.db', 'PATHS["xau_db"]'),
            (r'trading_bot_data_DXY.db', 'PATHS["dxy_db"]'),
            (r'account_data_BTCUSD', 'os.path.join(PATHS["databases"], "..", "account", "account_279628404")'),
            (r'account_data_XAUUSD', 'os.path.join(PATHS["databases"], "..", "account", "account_279628404")'),
        ]

        new_content = content
        for pattern, replacement in replacements:
            if pattern in new_content:
                new_content = new_content.replace(pattern, replacement)
                changes += 1

        # Adjust DB file initializations (e.g. self.DB_FILE = f"trading_bot_data_{self.symbol}.db")
        db_init_pat = r'self\.DB_FILE\s*=\s*f?["\']trading_bot_data_\{\s*self\.symbol\s*\}\.db["\']'
        if re.search(db_init_pat, new_content):
            new_content = re.sub(db_init_pat, 'self.DB_FILE = os.path.join(PATHS["databases"], f"trading_bot_data_{self.symbol}.db")', new_content)
            changes += 1

        # Adjust Account Data Directory initializations
        acc_init_pat = r'self\.ACCOUNT_DATA_DIR\s*=\s*f?["\']account_data_\{\s*self\.symbol\s*\}\s*["\']'
        if re.search(acc_init_pat, new_content):
            new_content = re.sub(acc_init_pat, 'self.ACCOUNT_DATA_DIR = os.path.join(PATHS["databases"], "..", "account", "account_279628404")', new_content)
            changes += 1

        # Add the import and sys.path header if paths were fixed
        if changes > 0 and "from config.paths import PATHS" not in new_content:
            new_content = header_block + new_content

        if changes > 0:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            msg = f"[FIXED] {os.path.relpath(filepath, ROOT_DIR)} — changed {changes} path strings"
            print(msg)
            f_fixes.write(msg + "\n")

    f_fixes.close()

def verify_system():
    print("\n=== STARTING VERIFICATION REPORT ===")
    
    # 1. Import Test
    sys.path.insert(0, ROOT_DIR)
    import_pass = "FAIL"
    try:
        from core import main_bot
        from config.paths import PATHS
        print("[VERIFY] core/main_bot.py compiled successfully")
        import_pass = "PASS"
    except Exception as e:
        print(f"[VERIFY] Imports FAILED: {e}")

    # 2. Database Test
    db_pass = "FAIL"
    try:
        import sqlite3
        from config.paths import PATHS
        conn = sqlite3.connect(PATHS["btc_db"])
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print(f"[VERIFY] SQLite DB connected successfully. Found {len(tables)} tables.")
        conn.close()
        db_pass = "PASS"
    except Exception as e:
        print(f"[VERIFY] SQLite DB FAILED: {e}")

    # 3. CSV File Test
    csv_pass = "FAIL"
    try:
        from config.paths import PATHS
        csv_files = glob.glob(os.path.join(PATHS["historical_data"], "*.csv"))
        if len(csv_files) > 0:
            print(f"[VERIFY] Price CSVs found in data/historical/: {len(csv_files)} files.")
            csv_pass = "PASS"
        else:
            print("[VERIFY] No price CSVs found in data/historical/")
    except Exception as e:
        print(f"[VERIFY] Price CSV validation FAILED: {e}")

    # 4. Config Loader Test
    config_pass = "FAIL"
    try:
        from config.paths import PATHS
        import json
        with open(PATHS["optimized_config"], "r") as f:
            data = json.load(f)
            print(f"[VERIFY] optimized_config.json loaded successfully. Risk keys for BTCUSD: {list(data.get('BTCUSD', {}).keys())}")
            config_pass = "PASS"
    except Exception as e:
        print(f"[VERIFY] Config load FAILED: {e}")

    print("\n=== PATH MANAGER REPORT ===")
    print(f"Import tests:    {import_pass}")
    print(f"Database found:  {db_pass}")
    print(f"CSV data found:  {csv_pass}")
    print(f"Config loaded:   {config_pass}")
    print("===========================\n")

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["dry-run", "full"], default="full")
    args = parser.parse_args()

    if args.mode == "full":
        print("Starting professional migration...")
        ensure_dirs()
        migrate_files()
        fix_python_paths()
        verify_system()
    else:
        print("Dry run requested. No changes will be applied.")

if __name__ == "__main__":
    main()
