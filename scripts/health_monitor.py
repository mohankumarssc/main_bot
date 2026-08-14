# C:\Users\sanaskri\Desktop\main_bot\scripts\health_monitor.py
import os
import sys
import time
import psutil
import datetime
import sqlite3
import subprocess
from pathlib import Path
import MetaTrader5 as mt5

# Fix Windows console encoding for emoji log messages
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
LOG_FILE = PROJECT_ROOT / "logs" / "agent_health.log"
TRADING_LOG = PROJECT_ROOT / "logs" / "trading.log"
STDERR_LOG = PROJECT_ROOT / "logs" / "trading_stderr.log"
VENV_PYTHON = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
WATCHDOG_SCRIPT = PROJECT_ROOT / "agents" / "watchdog_healer.py"

# Account details
ACCOUNT = 279628404
PASSWORD = 'Ankit@2k21'
SERVER = 'Exness-MT5Trial8'

def log_message(msg):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] [HEALTH-MONITOR] {msg}"
    try:
        print(line)
    except Exception:
        # Fallback if print still fails
        try:
            print(line.encode('ascii', errors='replace').decode('ascii'))
        except Exception:
            pass
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        print(f"Error writing to health log: {e}")

def check_process_running(script_name):
    """Checks if any python process running the given script is active."""
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmd = proc.info['cmdline']
            if cmd and any(script_name in part for part in cmd):
                return proc.info['pid']
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return None

def start_watchdog():
    log_message("Watchdog Healer is NOT running! Spawning it now via detached WMI process call...")
    try:
        cmd_args = f"{VENV_PYTHON} {WATCHDOG_SCRIPT}"
        powershell_cmd = f"powershell.exe -Command \"Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{CommandLine = '{cmd_args}'}}\""
        subprocess.run(powershell_cmd, shell=True, check=True)
        log_message("Success: Detached spawn request sent via WMI.")
        # Wait a moment and verify it's running
        time.sleep(2)
        pid = check_process_running("watchdog_healer.py")
        if pid:
            log_message(f"Verified watchdog healer running at PID {pid}")
        else:
            log_message("Warning: Watchdog healer spawn verified failed. Checking logs...")
    except Exception as e:
        log_message(f"Error: Failed to spawn watchdog healer: {e}")

def verify_trading_activity():
    if not TRADING_LOG.exists() and not STDERR_LOG.exists():
        log_message("Warning: neither logs/trading.log nor logs/trading_stderr.log exists yet.")
        return False
        
    try:
        # Check whichever file is newer/more active since logging goes to stderr
        mtime_stdout = TRADING_LOG.stat().st_mtime if TRADING_LOG.exists() else 0
        mtime_stderr = STDERR_LOG.stat().st_mtime if STDERR_LOG.exists() else 0
        mtime = max(mtime_stdout, mtime_stderr)
        
        last_modified = datetime.datetime.fromtimestamp(mtime)
        seconds_ago = (datetime.datetime.now() - last_modified).total_seconds()
        
        # Check if modified in the last 5 minutes (300 seconds)
        if seconds_ago > 300:
            log_message(f"Warning: Trading logs haven't been written to in {seconds_ago/60:.1f} minutes! Bot might be stuck.")
            return False
        else:
            log_message(f"Success: Trading logs are active. Last write: {seconds_ago:.1f} seconds ago.")
            return True
    except Exception as e:
        log_message(f"Error checking trading logs activity: {e}")
        return False

def check_stderr():
    if STDERR_LOG.exists() and STDERR_LOG.stat().st_size > 0:
        try:
            with open(STDERR_LOG, "r", encoding="utf-8", errors="replace") as f:
                content = f.read().strip()
            # Look for traceback or error levels in logs
            if "Traceback (most recent call last):" in content or "ERROR" in content or "CRITICAL" in content:
                # Extract error lines to avoid printing the entire standard output stream
                lines = content.splitlines()
                error_lines = [l for l in lines if any(sig.lower() in l.lower() for sig in ["traceback", "error", "exception", "critical"]) or l.startswith("  File ")]
                snippet = "\n".join(error_lines[-15:])
                log_message(f"Warning: logs/trading_stderr.log contains error/traceback signatures:\n---\n{snippet}\n---")
                return True
        except Exception as e:
            log_message(f"Error reading logs/trading_stderr.log: {e}")
    return False

def check_mt5():
    log_message("Connecting to MetaTrader 5 to check account health...")
    if not mt5.initialize():
        log_message("Error: Failed to initialize MT5 terminal.")
        return
        
    if not mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
        log_message(f"Error: Failed to login to MT5 server {SERVER} for account {ACCOUNT}: {mt5.last_error()}")
        mt5.shutdown()
        return
        
    acc_info = mt5.account_info()
    if acc_info is not None:
        log_message(f"Success: MT5 Connected | Balance: {acc_info.balance:.2f} USD | Equity: {acc_info.equity:.2f} USD | Profit: {acc_info.profit:.2f} USD")
    else:
        log_message("Error: Failed to query MT5 account info.")
        
    positions = mt5.positions_get()
    if positions is not None:
        log_message(f"Info: Open Positions count: {len(positions)}")
        for pos in positions:
            log_message(f"   Position: {pos.ticket} | Symbol: {pos.symbol} | Type: {'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL'} | Vol: {pos.volume} | Profit: {pos.profit:.2f} USD")
    else:
        log_message("Info: No open positions.")
        
    mt5.shutdown()

def check_db_trade_freshness():
    """Alert if no new trades have been recorded in the database in the past 24 hours."""
    dbs = {
        'BTCUSD': PROJECT_ROOT / "data" / "databases" / "trading_bot_data_BTCUSD.db",
        'XAUUSD': PROJECT_ROOT / "data" / "databases" / "trading_bot_data_XAUUSD.db",
    }
    now = datetime.datetime.utcnow()
    for sym, db_path in dbs.items():
        if not db_path.exists():
            continue
        try:
            conn = sqlite3.connect(str(db_path))
            c = conn.cursor()
            c.execute("SELECT timestamp FROM trades ORDER BY id DESC LIMIT 1")
            row = c.fetchone()
            conn.close()
            if row and row[0]:
                last_time_str = str(row[0]).split('_')[0]
                try:
                    last_time = datetime.datetime.fromisoformat(last_time_str)
                except Exception:
                    last_time = datetime.datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S")
                hours_ago = (now - last_time).total_seconds() / 3600.0
                if hours_ago > 24.0:
                    log_message(f"⚠️ WARNING [{sym}]: Zero new trades in DB for {hours_ago:.1f} hours! Last trade: {row[0]}")
                else:
                    log_message(f"Success [{sym}]: Last trade was {hours_ago:.1f} hours ago ({row[0]})")
            else:
                log_message(f"Info [{sym}]: No trades recorded in DB yet.")
        except Exception as e:
            log_message(f"Error checking DB trade freshness for {sym}: {e}")

def run_health_checks():
    log_message("--- Starting Autonomous Health Checks ---")
    
    # 1. Check Watchdog Healer process
    watchdog_pid = check_process_running("watchdog_healer.py")
    if watchdog_pid:
        log_message(f"Success: Watchdog Healer is RUNNING (PID: {watchdog_pid})")
    else:
        log_message("Error: Watchdog Healer is NOT running.")
        start_watchdog()
        
    # 2. Check main_bot.py process
    bot_pid = check_process_running("main_bot.py")
    if bot_pid:
        log_message(f"Success: Main Bot process is RUNNING (PID: {bot_pid})")
    else:
        log_message("Warning: Main Bot process is NOT running.")
        
    # 3. Verify file updates and logs
    verify_trading_activity()
    check_stderr()
    check_db_trade_freshness()
    
    # 4. Check MT5 connection and trades
    try:
        check_mt5()
    except Exception as e:
        log_message(f"Error checking MT5: {e}")
        
    log_message("--- Health Checks Complete ---")

if __name__ == "__main__":
    run_health_checks()
