# C:\Users\sanaskri\Desktop\main_bot\agents\code_debugger.py
# Agent 2: Code Debugger

import os
import sys
import ast
import logging
import datetime
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [CODE-DEBUGGER] - %(levelname)s - %(message)s')
logger = logging.getLogger("CodeDebugger")

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
HEALING_LOG = PROJECT_ROOT / "logs" / "healing_log.txt"

class CodeDebugger:
    def __init__(self):
        self.log_file = HEALING_LOG
        self._ensure_log_dir()

    def _ensure_log_dir(self):
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def write_healing_log(self, file_path: str, action_type: str, before: str, after: str):
        """Appends a before/after change log entry to healing_log.txt."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"""
================================================================================
[{timestamp}] HEALING ACTION: {action_type}
File: {file_path}
--------------------------------------------------------------------------------
BEFORE:
{before}
--------------------------------------------------------------------------------
AFTER:
{after}
================================================================================
"""
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(entry)

    def scan_and_debug_file(self, file_path: Path) -> bool:
        """Audits a single python file for bugs and auto-fixes them."""
        rel_path = os.path.relpath(str(file_path), str(PROJECT_ROOT))
        logger.info(f"Auditing file: {rel_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
            # Verify basic syntax first
            ast.parse(code, filename=rel_path)
        except SyntaxError as se:
            logger.error(f"❌ Syntax Error found in {rel_path} (Line {se.lineno}): {se.msg}")
            # Try to fix basic indentation or trailing character issues if applicable
            return False
        except Exception as e:
            logger.error(f"❌ Read Error in {rel_path}: {e}")
            return False

        # Run replacement audits
        modified = False
        new_code = code

        # 1. Fix deprecated pandas fillna methods
        if "fillna(method='backfill')" in new_code:
            before = "fillna(method='backfill')"
            after = "bfill()"
            new_code = new_code.replace(before, after)
            self.write_healing_log(rel_path, "FIX PANDAS BACKFILL DEPRECATION", before, after)
            logger.info(f"🩹 Patched backfill deprecation in {rel_path}")
            modified = True

        if "fillna(method='ffill')" in new_code:
            before = "fillna(method='ffill')"
            after = "ffill()"
            new_code = new_code.replace(before, after)
            self.write_healing_log(rel_path, "FIX PANDAS FFILL DEPRECATION", before, after)
            logger.info(f"🩹 Patched ffill deprecation in {rel_path}")
            modified = True

        # 2. Fix utcnow deprecation warnings
        if ".utcnow()" in new_code:
            # We replace utcnow() with timezone-aware UTC datetime
            before = ".utcnow()"
            after = ".now(datetime.timezone.utc)"
            # Ensure datetime is imported or check if timezone can be resolved
            if "import datetime" in new_code or "from datetime" in new_code:
                new_code = new_code.replace(before, after)
                self.write_healing_log(rel_path, "FIX UTCNOW PYTHON 3.12+ DEPRECATION", before, after)
                logger.info(f"🩹 Patched utcnow deprecation in {rel_path}")
                modified = True

        # Write code back if modified
        if modified:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(new_code)
                logger.info(f"✅ Successfully healed {rel_path} and saved changes.")
                return True
            except Exception as e:
                logger.error(f"❌ Failed to write patches to {rel_path}: {e}")
                return False

        return False

    def run_debugger(self) -> int:
        """Scans the entire codebase for compatibility bugs."""
        logger.info("🔍 Starting codebase compatibility scan...")
        scan_folders = ["core", "agents", "strategies", "scripts", "config"]
        fixed_count = 0

        for folder in scan_folders:
            folder_path = PROJECT_ROOT / folder
            if not folder_path.exists():
                continue
            
            for root, _, files in os.walk(folder_path):
                if "__pycache__" in root:
                    continue
                for file in files:
                    if file.endswith(".py"):
                        full_path = Path(root) / file
                        if self.scan_and_debug_file(full_path):
                            fixed_count += 1

        logger.info(f"🔍 Scan complete. Auto-healed {fixed_count} file(s).")
        return fixed_count

if __name__ == "__main__":
    dbg = CodeDebugger()
    dbg.run_debugger()
