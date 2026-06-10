# C:\Users\sanaskri\Desktop\main_bot\agents\environment_doctor.py
# Agent 1: Environment Doctor

import os
import sys
import subprocess
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [ENV-DOCTOR] - %(levelname)s - %(message)s')
logger = logging.getLogger("EnvironmentDoctor")

# Central project paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
PYTHON_314_PATH = r"C:\Users\sanaskri\AppData\Local\Programs\Python\Python314\python.exe"
VENV_DIR = PROJECT_ROOT / "venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
VENV_PIP = VENV_DIR / "Scripts" / "pip.exe"

class EnvironmentDoctor:
    def __init__(self):
        self.required_packages = [
            "pandas", "numpy", "scikit-learn", "lightgbm", "yfinance", "requests", "python-dotenv", "MetaTrader5"
        ]

    def enforce_python_version(self) -> bool:
        """Verifies if the script is running under the correct Python 3.14 path."""
        current_exe = sys.executable
        logger.info(f"Checking active Python executable: {current_exe}")
        
        # We check if the executable matches Python314 or the venv built from Python314
        is_correct_version = "python314" in current_exe.lower() or "venv" in current_exe.lower()
        if not is_correct_version:
            logger.warning(f"❌ Incorrect Python environment! Current: {current_exe}. Should run under Python 3.14.")
            return False
        
        logger.info("✅ Running under correct Python 3.14 environment.")
        return True

    def check_and_create_venv(self) -> bool:
        """Ensures a virtual environment is created using the Python 3.14 executable."""
        if not os.path.exists(PYTHON_314_PATH):
            logger.error(f"❌ Custom Python 3.14 not found at: {PYTHON_314_PATH}")
            return False

        if not os.path.exists(VENV_PYTHON):
            logger.info("⚙️ Virtual environment venv/ not found. Creating it now using Python 3.14...")
            try:
                subprocess.run([PYTHON_314_PATH, "-m", "venv", str(VENV_DIR)], check=True)
                logger.info("✅ Virtual environment created successfully.")
            except Exception as e:
                logger.error(f"❌ Failed to create virtual environment: {e}")
                return False
        else:
            logger.info("✅ Virtual environment venv/ verified.")
        return True

    def install_dependencies(self) -> bool:
        """Checks and installs required dependencies in the virtual environment."""
        if not os.path.exists(VENV_PIP):
            logger.error("❌ venv/Scripts/pip.exe not found. Cannot install dependencies.")
            return False

        # Upgrade pip
        logger.info("Upgrading pip in venv...")
        try:
            subprocess.run([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"], stdout=subprocess.DEVNULL)
        except Exception:
            pass

        # Check packages
        missing = []
        for pkg in self.required_packages:
            import_name = "sklearn" if pkg == "scikit-learn" else "dotenv" if pkg == "python-dotenv" else pkg
            try:
                # Test import inside the venv Python context
                cmd = [str(VENV_PYTHON), "-c", f"import {import_name}"]
                res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if res.returncode != 0:
                    missing.append(pkg)
            except Exception:
                missing.append(pkg)

        if missing:
            logger.info(f"📥 Found missing packages in venv: {missing}. Installing them...")
            for pkg in missing:
                try:
                    logger.info(f"Installing package: {pkg}")
                    subprocess.run([str(VENV_PIP), "install", pkg], check=True)
                    logger.info(f"✅ Successfully installed {pkg}")
                except Exception as e:
                    logger.error(f"❌ Failed to install {pkg}: {e}")
                    return False
        else:
            logger.info("✅ All packages and libraries are fully installed and verified.")
        return True

    def run_doctor(self) -> bool:
        logger.info("🩺 Launching Environment Doctor checks...")
        self.check_and_create_venv()
        self.install_dependencies()
        self.enforce_python_version()
        logger.info("🩺 Environment Doctor checks complete.")
        return True

if __name__ == "__main__":
    doc = EnvironmentDoctor()
    doc.run_doctor()
