"""
================================================================================
AI TRADING BOT ENGINE — CORE CONTEXT & WORKFLOW SUMMARY (Updated 2026-06-06)
================================================================================
We have restructured this trading system into a SaaS-ready modular layout:
  1. core/                - Holds main bot runs and regime router (this file).
  2. agents/              - Special LLM and ML agents (sentiment, blackout, etc.).
  3. config/              - Master config file paths.py and JSON parameters.
  4. data/                - Historical CSV datasets, SQLite trade databases.
  5. scripts/             - Runners, path managers, and github developer agent.

MANAGEMENT COMMANDS:
  * Run Trading Bot:      python core/main_bot.py
  * Run Orchestrator:     python scripts/continuous_orchestrator.py
  * Push updates to Dev:  python scripts/github_agent.py [--yes]
  * Stable Main Release:  python scripts/github_agent.py --release
  * Revert Last Push:     python scripts/github_agent.py --rollback
================================================================================
"""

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
# Add 'AI agents' folder to path so dynamic custom strategy plugins in 'strategies/' load successfully
ai_agents_dir = os.path.join(project_root, 'AI agents')
if ai_agents_dir not in sys.path:
    sys.path.insert(0, ai_agents_dir)
from config.paths import PATHS

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time
import json
import os
import sys
import warnings
from dataclasses import dataclass
from typing import List, Optional
import sqlite3
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import datetime
import lightgbm as lgb

warnings.filterwarnings('ignore')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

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

# Add safe LightGBM import so "lgb" is defined (or None if not installed)
try:
    import lightgbm as lgb
except Exception:
    lgb = None
    logger.warning("LightGBM not available. AI training and model persistence will be disabled.")

# News blackout guard (ForexFactory — blocks trades 30min before/after HIGH-impact events)
# Disabled per user preference to rely 100% on technical strategy indicators
NEWS_GUARD = None
logger.info("News Blackout Guard is DISABLED (relying 100% on technical indicators).")

# Custom Strategy Plugins (PPA, NY Range, Mastering Gold, MTF Trend, AMT Model 2)
try:
    from strategies import get_all_strategies
    CUSTOM_STRATEGIES = get_all_strategies()
except Exception as _e:
    CUSTOM_STRATEGIES = []
    logger.warning(f"Custom strategy plugins unavailable: {_e}. Only JSON config strategies will run.")

# --- YOUR PERSONAL DETAILS HERE ---
ACCOUNT = 279628404
PASSWORD = 'Ankit@2k21'
SERVER = 'Exness-MT5Trial8'
# ----------------------------------

SYMBOL_CONFIGS = {
    "BTCUSD": {
        "pip_value": 1.0,
        "min_lot": 0.01,
        "max_lot": 0.10,
        "decimals": 2,
        "symbol_name": "BTCUSD",
        "entry_tf": "M15",
        "confirm_tf": "H1",
        "optimal_params": {
            "ma_fast": 10, 
            "ma_slow": 30,
            "atr_multiplier": 2.0,
            "rsi_period": 14
        }
    },
    "XAUUSD": {
        "pip_value": 0.1,
        "min_lot": 0.01,
        "max_lot": 0.10,
        "decimals": 2,
        "symbol_name": "XAUUSD",
        "entry_tf": "M15",
        "confirm_tf": "H1",
        "optimal_params": {
            "ma_fast": 12,
            "ma_slow": 30,
            "atr_multiplier": 1.0,
            "rsi_period": 14
        }
    }
}

def _create_forex_config(symbol_name, pip_value=0.0001, decimals=5):
    return {
        "pip_value": pip_value,
        "min_lot": 0.01,
        "max_lot": 0.20,
        "decimals": decimals,
        "symbol_name": symbol_name,
        "entry_tf": "M15",
        "confirm_tf": "H1",
        "optimal_params": {
            "ma_fast": 12,
            "ma_slow": 30,
            "atr_multiplier": 1.5,
            "rsi_period": 14
        }
    }

SYMBOL_CONFIGS["EURUSD"] = _create_forex_config("EURUSD")
SYMBOL_CONFIGS["GBPUSD"] = _create_forex_config("GBPUSD")
SYMBOL_CONFIGS["USDJPY"] = _create_forex_config("USDJPY", pip_value=0.01, decimals=3)
SYMBOL_CONFIGS["USDCAD"] = _create_forex_config("USDCAD")
SYMBOL_CONFIGS["USDCHF"] = _create_forex_config("USDCHF")
SYMBOL_CONFIGS["AUDUSD"] = _create_forex_config("AUDUSD")
SYMBOL_CONFIGS["NZDUSD"] = _create_forex_config("NZDUSD")

SYMBOLS = list(SYMBOL_CONFIGS.keys())
MAX_RISK_PCT = 1.0
MAX_DAILY_LOSS_PCT = 15.0
MAX_OPEN_TRADES = 6
MAGIC_NUMBER = 123456
LEARNING_ENABLED = True
MIN_TRADES_FOR_LEARNING = 10
PERFORMANCE_THRESHOLD = 0.7
DB_FILE = "trading_bot_data.db"
MODEL_FILE = "trading_model.json"
ACCOUNT_DATA_DIR = "account_data"
GLOBAL_LEARNING_FILE = "global_learning_data.json"
ATR_MULT_BREAK_EVEN = 1.2      # BUG FIX: was 0.5 — was triggering BE too early, causing 0.0 exits
ATR_MULT_TRAIL = 2.0           # BUG FIX: was 1.0 — trail was too tight, hit on normal pullbacks
BREAKEVEN_BUFFER_MULT = 0.1    # NEW: adds 0.1x ATR above entry as SL to cover spread/fees
ATR_MULT_TP_MAX = 5.0
PARTIAL_CLOSE_PCT = 0.4
DAILY_PROFIT_LOCK_MULT = 0.5
DAILY_PROFIT_TARGET = 0.02
OPTIMIZATION_FREQUENCY = 15
PROXIMITY_CHECK_ENABLED = True      # Set to False to disable all proximity check log messages
PARAMETER_GRID = {
    'atr_multipliers': [0.5, 0.75, 1.0, 1.25, 1.5, 2.0],
    'lookback_periods': [10, 15, 20, 25, 30],
    'rsi_periods': [12, 14, 16, 18, 20]
}

# ─── MINIMUM PROFIT GATE SYSTEM ─────────────────────────────────────────────
# Prevents stacking multiple trades on the same pair when existing position
# has not moved far enough to justify another entry.
# Gate = max(PROFIT_GATE_EQUITY_PCT × equity,  spread_cost × PROFIT_GATE_SPREAD_MULT)
# Ensures every extra slot costs the market a real, proportional proof-of-profit.
PROFIT_GATE_EQUITY_PCT   = 0.005   # 0.5% of equity must be unrealised P&L before 2nd trade
PROFIT_GATE_SPREAD_MULT  = 3.0     # gate is at least 3× round-trip spread cost
PROFIT_GATE_ENABLED      = True    # set False to disable entirely (not recommended)

# Per-symbol override table (USD): hard floor regardless of account size.
# Values chosen to always beat 2× spread + commission on each instrument.
PROFIT_GATE_FLOOR_USD = {
    # ── Forex Majors ──────────────────────────────────────────
    "EURUSD":  3.0,
    "GBPUSD":  3.0,
    "USDJPY":  3.0,
    "USDCAD":  3.0,
    "USDCHF":  3.0,
    "AUDUSD":  3.0,
    "NZDUSD":  3.0,
    # ── Forex Crosses ─────────────────────────────────────────
    "EURGBP":  4.0,
    "EURJPY":  4.0,
    "GBPJPY":  5.0,
    "GBPCAD":  5.0,
    "AUDCAD":  4.0,
    "AUDNZD":  4.0,
    "CADJPY":  4.0,
    # ── Metals / Energy ───────────────────────────────────────
    "XAUUSD": 15.0,   # gold pip-value is large; 15 USD = ~1.5 pts movement
    "XAGUSD":  8.0,
    "XTIUSD":  5.0,   # crude oil
    "XBRUSD":  5.0,   # brent oil
    # ── Crypto ────────────────────────────────────────────────
    "BTCUSD": 10.0,
    "ETHUSD":  6.0,
    "LTCUSD":  4.0,
    # ── Indices ───────────────────────────────────────────────
    "US30":   20.0,
    "US500":  15.0,
    "NAS100": 20.0,
    "GER40":  15.0,
    "UK100":  15.0,
}
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class TradeRecord:
    timestamp: str
    account_number: Optional[str] = None
    signal: str = ''
    entry_price: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    lot_size: float = 0.0
    ma_fast: float = 0.0
    ma_slow: float = 0.0
    rsi: float = 50.0
    atr: float = 0.0
    volatility: float = 0.0
    spread: float = 0.0
    hour_of_day: int = 0
    day_of_week: int = 0
    swing_high: float = 0.0
    swing_low: float = 0.0
    rsi_divergence: bool = False
    atr_at_entry: float = 0.0
    atr_at_exit: Optional[float] = None
    atr_multiplier_used: float = 1.0
    lookback_bars: int = 15
    volatility_regime: str = "NORMAL"
    market_session: str = "UNKNOWN"
    volume_profile: float = 0.0
    price_momentum: float = 0.0
    result: Optional[str] = None
    profit: Optional[float] = None
    duration: Optional[int] = None
    # ── Strategy attribution & ML features (Phase 1) ─────────────────────────
    strategy_name: str = "UNKNOWN"
    signal_confidence: float = 0.0   # R:R ratio at entry time
    market_regime: str = "UNKNOWN"    # e.g. TREND / RANGE / VOLATILE
    trading_session: str = "UNKNOWN"  # LONDON / NY / ASIAN / OFF
    is_live: bool = True              # Distinguishes live execution from seeded/backtest data

class JSONDataManager:
    def __init__(self, account_number, data_dir=None):
        self.account_number = str(account_number)
        self.data_dir = data_dir or ACCOUNT_DATA_DIR
        self._ensure_data_dir()
        self.account_file = os.path.join(self.data_dir, f"account_{self.account_number}.json")
        self.global_file = GLOBAL_LEARNING_FILE

    def _ensure_data_dir(self):
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)

    def load_account_data(self):
        if os.path.exists(self.account_file):
            try:
                with open(self.account_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading account data JSON: {e}")
        return self.default_account_data()

    def save_account_data(self, data):
        try:
            with open(self.account_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving account data JSON: {e}")

    def default_account_data(self):
        now = datetime.datetime.utcnow().isoformat()
        return {
            "account_number": self.account_number,
            "created": now,
            "last_updated": now,
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "total_profit": 0.0,
            "best_parameters": {},
            "volatility_performance": {
                "LOW": {"trades": 0, "wins": 0, "profit": 0.0},
                "NORMAL": {"trades": 0, "wins": 0, "profit": 0.0},
                "HIGH": {"trades": 0, "wins": 0, "profit": 0.0}
            },
            "session_performance": {
                "ASIAN": {"trades": 0, "wins": 0, "profit": 0.0},
                "LONDON": {"trades": 0, "wins": 0, "profit": 0.0},
                "NY": {"trades": 0, "wins": 0, "profit": 0.0},
                "OVERLAP": {"trades": 0, "wins": 0, "profit": 0.0}
            },
            "recent_trades": []
        }

    def load_global_data(self):
        if os.path.exists(self.global_file):
            try:
                with open(self.global_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading global data JSON: {e}")
        return self.default_global_data()

    def save_global_data(self, data):
        try:
            with open(self.global_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving global data JSON: {e}")

    def default_global_data(self):
        now = datetime.datetime.utcnow().isoformat()
        return {
            "created": now,
            "last_updated": now,
            "total_trades": 0,
            "total_wins": 0,
            "total_profit": 0.0,
            "best_parameters": {},
            "market_insights": {
                "best_hours": [],
                "best_days": [],
                "best_volatility_regime": "NORMAL",
                "best_market_session": "OVERLAP"
            },
            "account_contributions": {}
        }

    def get_account_data(self):
        return self.load_account_data()

    def update_account_data_from_trade(self, trade: TradeRecord):
        data = self.load_account_data()
        data["total_trades"] = data.get("total_trades", 0) + 1
        if trade.result == "WIN":
            data["winning_trades"] = data.get("winning_trades", 0) + 1
            data["total_profit"] = data.get("total_profit", 0.0) + (trade.profit or 0.0)
        elif trade.result == "LOSS":
            data["losing_trades"] = data.get("losing_trades", 0) + 1
            data["total_profit"] = data.get("total_profit", 0.0) + (trade.profit or 0.0)
        data["last_updated"] = datetime.datetime.utcnow().isoformat()
        self.save_account_data(data)

    def reset_account_stats(self):
        data = self.load_account_data()
        data["total_trades"] = 0
        data["winning_trades"] = 0
        data["losing_trades"] = 0
        data["total_profit"] = 0.0
        data["last_updated"] = datetime.datetime.utcnow().isoformat()
        self.save_account_data(data)
        logger.info("Account statistics have been reset.")

class TradingDatabase:
    def __init__(self, db_file):
        self.db_file = db_file
        self._init_db()

    def _get_connection(self):
        """Helper to get a connection with WAL mode and timeout retry safety."""
        import contextlib
        import time
        
        @contextlib.contextmanager
        def _connection_context():
            max_retries = 5
            conn = None
            for attempt in range(max_retries):
                try:
                    # Set a longer timeout (30 seconds) to wait for lock resolution
                    conn = sqlite3.connect(self.db_file, timeout=30.0)
                    # Enable WAL (Write-Ahead Logging) for concurrent reads/writes
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA synchronous=NORMAL")
                    yield conn
                    conn.commit()  # commit changes if no exceptions occurred
                    break
                except sqlite3.OperationalError as e:
                    if conn:
                        try: conn.rollback()
                        except: pass
                    if "locked" in str(e).lower() and attempt < max_retries - 1:
                        if conn:
                            try: conn.close()
                            except: pass
                        time.sleep(0.1 * (attempt + 1))
                        continue
                    raise
                except Exception:
                    if conn:
                        try: conn.rollback()
                        except: pass
                    raise
                finally:
                    if conn:
                        try: conn.close()
                        except: pass
        return _connection_context()

    def _init_db(self):
        with self._get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    signal TEXT,
                    entry_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    lot_size REAL,
                    ma_fast REAL,
                    ma_slow REAL,
                    rsi REAL,
                    atr REAL,
                    volatility REAL,
                    spread REAL,
                    hour_of_day INTEGER,
                    day_of_week INTEGER,
                    swing_high REAL DEFAULT 0.0,
                    swing_low REAL DEFAULT 0.0,
                    rsi_divergence INTEGER DEFAULT 0,
                    atr_at_entry REAL DEFAULT 0.0,
                    atr_at_exit REAL,
                    atr_multiplier_used REAL DEFAULT 1.0,
                    lookback_bars INTEGER DEFAULT 15,
                    volatility_regime TEXT DEFAULT 'NORMAL',
                    market_session TEXT DEFAULT 'UNKNOWN',
                    volume_profile REAL DEFAULT 0.0,
                    price_momentum REAL DEFAULT 0.0,
                    result TEXT,
                    profit REAL,
                    duration INTEGER,
                    strategy_name TEXT DEFAULT 'UNKNOWN',
                    signal_confidence REAL DEFAULT 0.0,
                    market_regime TEXT DEFAULT 'UNKNOWN',
                    trading_session TEXT DEFAULT 'UNKNOWN'
                )
            ''')
            # Phase 1: Migrate existing DBs — add new columns if missing
            for col, coltype, default in [
                ("strategy_name",    "TEXT",  "'UNKNOWN'"),
                ("signal_confidence","REAL",  "0.0"),
                ("market_regime",    "TEXT",  "'UNKNOWN'"),
                ("trading_session",  "TEXT",  "'UNKNOWN'"),
                ("is_live",          "INTEGER","1"),
            ]:
                try:
                    c.execute(f"ALTER TABLE trades ADD COLUMN {col} {coltype} DEFAULT {default}")
                    logger.info(f"✅ DB migration: added column '{col}'")
                except Exception:
                    pass  # column already exists
            logger.info("✅ Database schema checked and ready")

    def save_trade(self, trade: TradeRecord):
        with self._get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                INSERT INTO trades (
                    timestamp, signal, entry_price, stop_loss, take_profit,
                    lot_size, ma_fast, ma_slow, rsi, atr,
                    volatility, spread, hour_of_day, day_of_week,
                    swing_high, swing_low, rsi_divergence, atr_at_entry,
                    atr_at_exit, atr_multiplier_used, lookback_bars,
                    volatility_regime, market_session, volume_profile, price_momentum,
                    result, profit, duration,
                    strategy_name, signal_confidence, market_regime, trading_session, is_live
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade.timestamp, trade.signal, trade.entry_price, trade.stop_loss, trade.take_profit,
                trade.lot_size, trade.ma_fast, trade.ma_slow, trade.rsi, trade.atr,
                trade.volatility, trade.spread, trade.hour_of_day, trade.day_of_week,
                trade.swing_high, trade.swing_low, int(trade.rsi_divergence), trade.atr_at_entry,
                trade.atr_at_exit, trade.atr_multiplier_used, trade.lookback_bars,
                trade.volatility_regime, trade.market_session,
                trade.volume_profile, trade.price_momentum,
                trade.result, trade.profit, trade.duration,
                getattr(trade, 'strategy_name', 'UNKNOWN'),
                getattr(trade, 'signal_confidence', 0.0),
                getattr(trade, 'market_regime', 'UNKNOWN'),
                getattr(trade, 'trading_session', 'UNKNOWN'),
                1 if getattr(trade, 'is_live', True) else 0,
            ))

    def get_all_trades(self) -> List[TradeRecord]:
        with self._get_connection() as conn:
            c = conn.cursor()
            c.execute('SELECT * FROM trades ORDER BY id')
            rows = c.fetchall()
            # Build column name → index map for forward-compatibility
            col_names = [d[0] for d in c.description]
            col_idx = {name: i for i, name in enumerate(col_names)}
            trades = []
            for r in rows:
                def _get(col, default=None):
                    i = col_idx.get(col)
                    return r[i] if i is not None else default
                try:
                    trade = TradeRecord(
                        timestamp=_get('timestamp', ''),
                        signal=_get('signal', ''),
                        entry_price=_get('entry_price', 0.0),
                        stop_loss=_get('stop_loss', 0.0),
                        take_profit=_get('take_profit', 0.0),
                        lot_size=_get('lot_size', 0.0),
                        ma_fast=_get('ma_fast', 0.0),
                        ma_slow=_get('ma_slow', 0.0),
                        rsi=_get('rsi', 50.0),
                        atr=_get('atr', 0.0),
                        volatility=_get('volatility', 0.0),
                        spread=_get('spread', 0.0),
                        hour_of_day=_get('hour_of_day', 0),
                        day_of_week=_get('day_of_week', 0),
                        swing_high=_get('swing_high', 0.0),
                        swing_low=_get('swing_low', 0.0),
                        rsi_divergence=bool(_get('rsi_divergence', 0)),
                        atr_at_entry=_get('atr_at_entry', 0.0),
                        atr_at_exit=_get('atr_at_exit'),
                        atr_multiplier_used=_get('atr_multiplier_used', 1.0),
                        lookback_bars=_get('lookback_bars', 15),
                        volatility_regime=_get('volatility_regime', 'NORMAL'),
                        market_session=_get('market_session', 'UNKNOWN'),
                        volume_profile=_get('volume_profile', 0.0),
                        price_momentum=_get('price_momentum', 0.0),
                        result=_get('result'),
                        profit=_get('profit'),
                        duration=_get('duration'),
                        strategy_name=_get('strategy_name', 'UNKNOWN'),
                        signal_confidence=_get('signal_confidence', 0.0),
                        market_regime=_get('market_regime', 'UNKNOWN'),
                        trading_session=_get('trading_session', 'UNKNOWN'),
                        is_live=bool(_get('is_live', 1)),
                    )
                    trades.append(trade)
                except Exception as e:
                    logger.warning(f"Skipping malformed trade record: {e}")
            return trades

    def delete_trades_in_range(self, start_date: str, end_date: str):
        with self._get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                DELETE FROM trades WHERE timestamp >= ? AND timestamp <= ?
            ''', (start_date, end_date))
            deleted = c.rowcount
        logger.info(f"Deleted {deleted} trades from {start_date} to {end_date}")
        return deleted

    def delete_all_trades(self):
        with self._get_connection() as conn:
            c = conn.cursor()
            c.execute('DELETE FROM trades')
            deleted = c.rowcount
        logger.info(f"Deleted all ({deleted}) trades")
        return deleted

class AITradingEngine:
    def __init__(self, db: TradingDatabase, json_mgr: JSONDataManager):
        self.db = db
        self.json_mgr = json_mgr
        # --- The model may be a LightGBM model if available ---
        self.model: Optional[object] = None  # Use a generic type to avoid evaluating lgb at annotation time
        self.scaler = StandardScaler()
        self.ai_confidence = 0.0
        self.optimization_counter = 0

        symbol = self.json_mgr.data_dir.split('_')[-1]
        default_params = SYMBOL_CONFIGS.get(symbol, {}).get("optimal_params", {
            "ma_fast": 2,
            "ma_slow": 4,
            "rsi": 14,
            "atr_multiplier": 1.0,
        })
        
        params = self.json_mgr.get_account_data().get("optimal_parameters", default_params)

        self.adaptive_params = {
            "ma_fast": params.get("ma_fast", default_params["ma_fast"]),
            "ma_slow": params.get("ma_slow", default_params["ma_slow"]),
            "rsi_period": params.get("rsi_period", 14),
            "atr_multiplier": params.get("atr_multiplier", default_params["atr_multiplier"]),
            "lookback_bars": 15,
        }
        self.load_model()

    def extract_features(self, trade: TradeRecord):
        return np.array([
            trade.ma_fast,
            trade.ma_slow,
            trade.rsi,
            trade.atr,
            trade.volatility,
            trade.spread,
            trade.hour_of_day,
            trade.day_of_week,
            1 if trade.signal == 'BUY' else 0,
            trade.ma_fast - trade.ma_slow,
            abs(trade.rsi - 50),
            trade.swing_high,
            trade.swing_low,
            int(trade.rsi_divergence),
            trade.atr_multiplier_used,
            trade.lookback_bars,
            1 if trade.volatility_regime == 'HIGH' else (0.5 if trade.volatility_regime == 'NORMAL' else 0),
            trade.volume_profile,
            trade.price_momentum,
        ]).reshape(1, -1)

    def train_model(self):
        if lgb is None:
            logger.error("LightGBM is not installed; cannot train AI model.")
            return False

        trades = self.db.get_all_trades()
        completed = [t for t in trades if t.result in ['WIN', 'LOSS']]
        if len(completed) < 10:
            logger.info("Not enough completed trades to train AI model")
            return False

        X = []
        y = []
        for t in completed:
            features = self.extract_features(t)[0]
            if not np.any(np.isnan(features)):
                X.append(features)
                y.append(1 if t.result == 'WIN' else 0)

        if len(X) < 10:
            logger.warning("Not enough valid feature samples for training")
            return False

        X = np.array(X)
        y = np.array(y)

        self.scaler.fit(X)
        X_scaled = self.scaler.transform(X)

        self.model = lgb.LGBMClassifier(
            objective='binary',          # For WIN/LOSS classification
            metric='binary_logloss',
            n_estimators=200,            # Number of "specialist" trees
            learning_rate=0.05,          # How quickly the model learns from mistakes
            num_leaves=31,               # Controls the complexity of individual trees
            max_depth=-1,                # No limit on tree depth
            random_state=42,
            n_jobs=-1,                   # Use all available CPU cores
            colsample_bytree=0.8,        # Use 80% of features for each tree
            subsample=0.8,               # Use 80% of data for each tree
            verbose=-1                   # Suppress split warnings
        )
        self.model.fit(X_scaled, y)
        # ---------------------------------

        preds = self.model.predict(X_scaled)
        self.ai_confidence = float(np.mean(preds == y))
        logger.info(f"✅ LightGBM model trained with accuracy: {self.ai_confidence:.2%}")

        self.save_model() # Make sure save/load can handle LGBM
        return True
    
    def save_model(self):
        try:
            data = {
                "adaptive_params": self.adaptive_params,
                "ai_confidence": self.ai_confidence,
                "optimization_counter": self.optimization_counter,
                "timestamp": datetime.datetime.utcnow().isoformat()
            }
            model_path = os.path.join(self.json_mgr.data_dir, "trading_model.json")
            with open(model_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving model: {e}")

            if self.model:
                model_path = os.path.join(self.json_mgr.data_dir, "trading_model.lgb")
                import lightgbm as lgb
                if isinstance(self.model, lgb.LGBMClassifier):
                    self.model.booster_.save_model(model_path)
                elif isinstance(self.model, lgb.Booster):
                    self.model.save_model(model_path)
                else:
                    logger.warning("Unknown model type; cannot save LightGBM model.")
                logger.info(f"LightGBM model saved to {model_path}")

    def load_model(self):
        if lgb is None:
            logger.warning("LightGBM not installed; skipping model load.")
            self.model = None
            return

        model_path = os.path.join(self.json_mgr.data_dir, "trading_model.lgb")
        if os.path.exists(model_path):
            try:
                self.model = lgb.Booster(model_file=model_path) # Use LightGBM's load method
                logger.info("✅ Loaded LightGBM model successfully.")
            except Exception as e:
                logger.error(f"Error loading LightGBM model: {e}")
                self.model = None

class SmartTradingBot:
    def __init__(self, symbol, bypass_sunday=False):
        if symbol not in SYMBOL_CONFIGS:
            raise ValueError(f"Symbol '{symbol}' is not in configuration.")

        self.symbol = symbol
        self.config = SYMBOL_CONFIGS[symbol]
        self.SYMBOL = self.config['symbol_name']
        self.ENTRY_TIMEFRAME = self.config['entry_tf']
        self.CONFIRM_TIMEFRAME = self.config['confirm_tf']
        self.bypass_sunday = bypass_sunday

        self.DB_FILE = os.path.join(PATHS["databases"], f"trading_bot_data_{self.symbol}.db")
        self.ACCOUNT_DATA_DIR = os.path.join(PATHS["databases"], "..", "account", "account_279628404")
        self.json_mgr = JSONDataManager(ACCOUNT, data_dir=self.ACCOUNT_DATA_DIR)

        self.db = TradingDatabase(self.DB_FILE)
        self.ai_engine = AITradingEngine(self.db, self.json_mgr) if LEARNING_ENABLED else None

        self.profit_lock_active = False
        self.last_strategy_entry_time = {}  # Tracks last trade time per strategy to enforce cooldown guardrails

        # Custom strategy plugins (loaded once at module level, shared across instances)
        self.custom_strategies = CUSTOM_STRATEGIES
        # Track partial-TP targets for open positions: {ticket: {partial_tp_price, partial_tp_pct, done}}
        self.partial_tp_tracker = {}
        logger.info(f"✅ SmartTradingBot initialized successfully for {self.SYMBOL} | {len(self.custom_strategies)} custom strategy plugins loaded")

    def connect_mt5(self):
        if not mt5.initialize():
            logger.error(f"MT5 Initialization failed: {mt5.last_error()}")
            return False
        if not mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
            logger.error(f"Failed login: {mt5.last_error()}")
            return False
        logger.info(f"✅ Connected to MT5 - Account: {ACCOUNT}, Server: {SERVER}")
        return True

    def fetch_profitable_trades(self, past_days=730):
        if not self.connect_mt5():
            logger.error("MT5 connection failed, cannot fetch trades.")
            return
        existing_ids = {t.timestamp for t in self.db.get_all_trades()}
        utc_now = datetime.datetime.utcnow()
        utc_from = utc_now - timedelta(days=past_days)
        deals = mt5.history_deals_get(utc_from, utc_now)
        if not deals:
            logger.info("No trades retrieved.")
            return
        imported = 0
        for deal in deals:
            if deal.symbol != self.SYMBOL:
                continue
            profit = getattr(deal, "profit", 0.0)
            if profit <= 0:
                continue
            dt = datetime.datetime.utcfromtimestamp(deal.time)
            unique_id = f"{dt.isoformat()}_{deal.ticket}"
            if unique_id in existing_ids:
                continue
            signal = "BUY" if deal.type in [0, 2] else "SELL" if deal.type in [1, 3] else None
            if signal is None:
                continue
            trade = TradeRecord(
                timestamp=unique_id,
                signal=signal,
                entry_price=deal.price,
                stop_loss=0.0,
                take_profit=0.0,
                lot_size=deal.volume,
                ma_fast=0.0,
                ma_slow=0.0,
                rsi=50.0,
                atr=0.0,
                volatility=0.0,
                spread=0.0,
                hour_of_day=dt.hour,
                day_of_week=dt.weekday(),
                result="WIN",
                profit=profit,
            )
            self.db.save_trade(trade)
            self.json_mgr.update_account_data_from_trade(trade)
            imported += 1
        logger.info(f"Imported {imported} profitable trades.")

    def fetch_worst_losing_trades(self, past_days=730, losing_percent=20):
        if not self.connect_mt5():
            logger.error("MT5 connection failed, cannot fetch trades.")
            return
        utc_now = datetime.datetime.utcnow()
        utc_from = utc_now - timedelta(days=past_days)
        deals = mt5.history_deals_get(utc_from, utc_now)
        if not deals:
            logger.info("No trades retrieved.")
            return
        losing_deals = [d for d in deals if getattr(d, "profit", 0) < 0 and d.symbol == self.SYMBOL]
        if not losing_deals:
            logger.info("No losing trades found.")
            return
        losing_deals.sort(key=lambda d: getattr(d, "profit", 0))
        num_to_import = max(1, int(len(losing_deals) * losing_percent / 100))
        deals_to_import = losing_deals[:num_to_import]
        existing_ids = {t.timestamp for t in self.db.get_all_trades()}
        imported = 0
        for deal in deals_to_import:
            dt = datetime.datetime.utcfromtimestamp(deal.time)
            unique_id = f"{dt.isoformat()}_{deal.ticket}"
            if unique_id in existing_ids:
                continue
            signal = "BUY" if deal.type in [0, 2] else "SELL" if deal.type in [1, 3] else None
            if signal is None:
                continue
            trade = TradeRecord(
                timestamp=unique_id,
                signal=signal,
                entry_price=deal.price,
                stop_loss=0.0,
                take_profit=0.0,
                lot_size=deal.volume,
                ma_fast=0.0,
                ma_slow=0.0,
                rsi=50.0,
                atr=0.0,
                volatility=0.0,
                spread=0.0,
                hour_of_day=dt.hour,
                day_of_week=dt.weekday(),
                result="LOSS",
                profit=getattr(deal, "profit", 0),
            )
            self.db.save_trade(trade)
            self.json_mgr.update_account_data_from_trade(trade)
            imported += 1
        logger.info(f"Imported {imported} worst losing trades (bottom {losing_percent}%).")

    def fetch_multi_timeframe_data(self):
        if not self.connect_mt5():
            logger.error("MT5 connection failed for multi-timeframe data fetch")
            return None

        data = {}
        try:
            mt5_intervals = {
                "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
                "M30": mt5.TIMEFRAME_M30, "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4
            }
            
            entry_interval_mt5 = mt5_intervals.get(self.ENTRY_TIMEFRAME)
            confirm_interval_mt5 = mt5_intervals.get(self.CONFIRM_TIMEFRAME)

            if not entry_interval_mt5 or not confirm_interval_mt5:
                logger.error(f"Invalid timeframe configuration: {self.ENTRY_TIMEFRAME} or {self.CONFIRM_TIMEFRAME}")
                return None

            data['entry'] = pd.DataFrame(mt5.copy_rates_from_pos(self.SYMBOL, entry_interval_mt5, 0, 150))
            data['confirm'] = pd.DataFrame(mt5.copy_rates_from_pos(self.SYMBOL, confirm_interval_mt5, 0, 150))
            
            for key in data:
                df = data[key]
                df['time'] = pd.to_datetime(df['time'], unit='s')
        except Exception as e:
            logger.error(f"Error fetching multi-timeframe data: {e}")
            return None
        return data

    def initialize_ai_learning(self):
        """Pre-train or bootstrap the LightGBM classifier with historical data on first run."""
        if not self.ai_engine:
            return
            
        trades = self.db.get_all_trades()
        completed = [t for t in trades if t.result in ['WIN', 'LOSS']]
        if len(completed) < 10:
            logger.info("🌱 Database empty or has insufficient trades. Seeding bootstrap trades to train the LightGBM classifier...")
            self.seed_bootstrap_trades()
            
        logger.info("🎓 Training AI model from history...")
        self.ai_engine.train_model()
        logger.info("✅ AI training completed.")

    def seed_bootstrap_trades(self, count=60):
        """Seed high-quality, representative backtest trades into SQLite to bootstrap LightGBM."""
        import random
        
        logger.info(f"Generating {count} bootstrap trades for {self.SYMBOL}...")
        
        # Win rate priors based on backtests (BTCUSD has high WR scalping, XAUUSD is around 55%)
        target_win_rate = 0.58 if self.SYMBOL == "BTCUSD" else 0.53
        
        # Standard ATR estimates
        base_atr = 80.0 if self.SYMBOL == "BTCUSD" else 3.5
        
        # Populate dynamic records
        for i in range(count):
            # Formulate realistic dates going backward
            dt = datetime.datetime.utcnow() - datetime.timedelta(days=random.randint(1, 90), hours=random.randint(0, 23))
            unique_id = f"{dt.isoformat()}_seed_{i}"
            
            signal = random.choice(["BUY", "SELL"])
            is_win = random.random() < target_win_rate
            
            # Setup realistic entry close and averages
            entry_price = 68000.0 if self.SYMBOL == "BTCUSD" else 2350.0
            entry_price += random.uniform(-2000, 2000) if self.SYMBOL == "BTCUSD" else random.uniform(-100, 100)
            
            atr = base_atr + random.uniform(-base_atr*0.2, base_atr*0.2)
            atr_mult = 0.75
            
            # Formulate SL/TP
            sl_dist = atr * atr_mult
            tp_dist = atr * 1.5
            
            sl = (entry_price - sl_dist) if signal == "BUY" else (entry_price + sl_dist)
            tp = (entry_price + tp_dist) if signal == "BUY" else (entry_price - tp_dist)
            
            result = "WIN" if is_win else "LOSS"
            profit = random.uniform(15.0, 45.0) if is_win else random.uniform(-25.0, -10.0)
            
            # Features
            close_to_ema9 = random.uniform(0.99, 1.01)
            close_to_ema21 = random.uniform(0.985, 1.015)
            rsi = random.uniform(30, 70)
            
            swing_high = entry_price + (tp_dist if (signal == "BUY" and is_win) else random.uniform(-atr, atr))
            swing_low = entry_price - (sl_dist if (signal == "BUY" and not is_win) else random.uniform(-atr, atr))
            
            trade = TradeRecord(
                timestamp=unique_id,
                signal=signal,
                entry_price=entry_price,
                stop_loss=sl,
                take_profit=tp,
                lot_size=0.1,
                ma_fast=close_to_ema9,
                ma_slow=close_to_ema21,
                rsi=rsi,
                atr=atr,
                volatility=atr / entry_price, # atr_ratio
                spread=random.uniform(0.1, 1.5) if self.SYMBOL == "XAUUSD" else random.uniform(10.0, 50.0),
                hour_of_day=dt.hour,
                day_of_week=dt.weekday(),
                swing_high=swing_high,
                swing_low=swing_low,
                rsi_divergence=random.choice([True, False]),
                atr_multiplier_used=atr_mult,
                lookback_bars=15,
                volatility_regime=random.choice(["LOW", "NORMAL", "HIGH"]),
                volume_profile=random.uniform(0.6, 1.8),
                price_momentum=random.uniform(-0.005, 0.005),
                result=result,
                profit=profit,
                duration=random.randint(10, 180)
            )
            self.db.save_trade(trade)
            self.json_mgr.update_account_data_from_trade(trade)
            
        logger.info(f"✅ Successfully seeded {count} bootstrap trades for {self.SYMBOL}!")


    def load_live_strategies(self):
        """Load the dynamically generated strategies and Groq regime/risk router choices using tiered routing and risk fallback."""
        router_config_path = PATHS.get("optimized_config")
        strategy_config_path = PATHS.get("optimized_config")
        
        global_regime = "RANGE"
        global_risk = "LOW_RISK"
        symbol_route = {}
        
        # Load active regime and risk selections from the Router's configuration
        if os.path.exists(router_config_path):
            try:
                with open(router_config_path, "r", encoding="utf-8") as f:
                    router_config = json.load(f)
                symbol_route = router_config.get(self.SYMBOL, {})
                global_regime = symbol_route.get("gemini_regime", "RANGE")
                global_risk = symbol_route.get("gemini_risk_level", "LOW_RISK")
            except Exception as e:
                logger.error(f"Error loading regime route from {router_config_path}: {e}")
        else:
            logger.warning(f"Router config not found at {router_config_path}. Using default: RANGE / LOW_RISK")
            
        if not os.path.exists(strategy_config_path):
            logger.warning(f"Strategy template catalog not found at {strategy_config_path}. Dynamic strategy matrix is empty.")
            return None, global_regime, global_risk
            
        try:
            with open(strategy_config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            
            # Extract strategy catalogs for self.SYMBOL
            symbol_config = config.get(self.SYMBOL, {})
            if not symbol_config:
                logger.warning(f"No strategy configs found in {strategy_config_path} for symbol {self.SYMBOL}")
                return None, global_regime, global_risk
                
            active_strategies = []
            
            for style, style_group in symbol_config.items():
                if isinstance(style_group, dict):
                    # 1. Determine Tier name from style
                    tier_name = "SWING"
                    if style == "SCALPING":
                        tier_name = "SCALPING"
                    elif style == "DAY_TRADING":
                        tier_name = "DAY_TRADING"
                        
                    # 2. Get Tier-specific regime and risk level (fallback to global if not present)
                    active_regime = symbol_route.get(f"{tier_name}_regime", global_regime)
                    active_risk = symbol_route.get(f"{tier_name}_risk", global_risk)
                    
                    # Normalize risk level strings
                    risk_key = "LOW_RISK"
                    if "LOW" in active_risk.upper():
                        risk_key = "LOW_RISK"
                    elif "MEDIUM" in active_risk.upper() or "MID" in active_risk.upper():
                        risk_key = "MEDIUM_RISK"
                    elif "HIGH" in active_risk.upper():
                        risk_key = "HIGH_RISK"
                        
                    # 3. Find matching strategies under the selected risk key
                    matched_for_style = []
                    target_risk = risk_key
                    
                    # Try primary target risk
                    risk_group = style_group.get(target_risk, {})
                    if isinstance(risk_group, dict):
                        for regime_key, strategy in risk_group.items():
                            if active_regime.upper() in regime_key.upper():
                                if isinstance(strategy, dict) and "rule_name" in strategy:
                                    matched_for_style.append(strategy)
                                    
                    # Fallback to LOW_RISK if target_risk was not LOW_RISK and no matched strategies were found
                    if not matched_for_style and target_risk != "LOW_RISK" and "LOW_RISK" in style_group:
                        logger.info(f"[{self.SYMBOL}] Style {style} has no {target_risk} strategies for regime {active_regime}. Falling back to LOW_RISK.")
                        risk_group = style_group.get("LOW_RISK", {})
                        if isinstance(risk_group, dict):
                            for regime_key, strategy in risk_group.items():
                                if active_regime.upper() in regime_key.upper():
                                    if isinstance(strategy, dict) and "rule_name" in strategy:
                                        matched_for_style.append(strategy)
                                        
                    active_strategies.extend(matched_for_style)
                    
            logger.info(f"Loaded active strategy configs matching Tiered Regimes and Risks for {self.SYMBOL} | Found {len(active_strategies)} strategies.")
            # Map global_risk for return compatibility
            global_risk_key = "LOW_RISK"
            if "MEDIUM" in global_risk.upper() or "MID" in global_risk.upper():
                global_risk_key = "MEDIUM_RISK"
            elif "HIGH" in global_risk.upper():
                global_risk_key = "HIGH_RISK"
            return active_strategies, global_regime, global_risk_key
        except Exception as e:
            logger.error(f"Error loading live strategies from JSON: {e}")
            return None, global_regime, global_risk

    def get_recent_data(self, timeframe):
        tf_key = timeframe.upper()
        # Initialize temp cache if not present (e.g. if called outside run_iteration)
        if not hasattr(self, 'temp_data_cache'):
            self.temp_data_cache = {}
            
        if tf_key in self.temp_data_cache:
            return self.temp_data_cache[tf_key].copy()

        # 1. Try to fetch live streaming data from MT5 first
        try:
            if mt5.initialize() and mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
                mt5_timeframes = {
                    "M1": mt5.TIMEFRAME_M1,
                    "M5": mt5.TIMEFRAME_M5,
                    "M15": mt5.TIMEFRAME_M15,
                    "M30": mt5.TIMEFRAME_M30,
                    "H1": mt5.TIMEFRAME_H1,
                    "H4": mt5.TIMEFRAME_H4,
                    "D1": mt5.TIMEFRAME_D1
                }
                tf_const = mt5_timeframes.get(timeframe.upper())
                if tf_const is not None:
                    rates = mt5.copy_rates_from_pos(self.SYMBOL, tf_const, 0, 250)
                    if rates is not None and len(rates) > 0:
                        df = pd.DataFrame(rates)
                        df['time'] = pd.to_datetime(df['time'], unit='s')
                        # Standardise column names expected by indicators
                        df = df.rename(columns={
                            'tick_volume': 'volume'
                        })
                        # Ensure columns required exist
                        required = ['time', 'open', 'high', 'low', 'close', 'volume']
                        if all(col in df.columns for col in required):
                            logger.info(f"⚡ Successfully fetched {len(df)} live streaming {timeframe} bars from MT5 for {self.SYMBOL}")
                            df_to_return = df[required].reset_index(drop=True)
                            self.temp_data_cache[tf_key] = df_to_return
                            return df_to_return.copy()
        except Exception as e:
            logger.warning(f"Failed to fetch live MT5 data for {self.SYMBOL} ({timeframe}): {e}. Falling back to historical CSVs.")

        # 2. Fallback to historical CSV replays
        import glob
        data_dir = PATHS["historical_data"]
        symbol_lower = self.SYMBOL.lower()
        if symbol_lower == "dxy":
            symbol_lower = "dollaridxusd"
        elif symbol_lower in ("de30", "ger30", "dax"):
            symbol_lower = "dax"
            
        csv_pattern = os.path.join(data_dir, f"{symbol_lower}-{timeframe.lower()}-*.csv")
        csv_files = glob.glob(csv_pattern)
        
        if not csv_files and self.SYMBOL.lower() in ("de30", "ger30", "dax"):
            csv_pattern_alt = os.path.join(data_dir, f"de30-{timeframe.lower()}-*.csv")
            csv_files = glob.glob(csv_pattern_alt)
            
        if not csv_files:
            logger.error(f"Could not find historical CSV file for {self.SYMBOL} ({timeframe}) in {data_dir}")
            return None
        
        csv_path = csv_files[0]
        try:
            df = pd.read_csv(csv_path)
            df.columns = [c.strip().lower() for c in df.columns]
            ts_col = next((c for c in df.columns if c in ("timestamp","date","datetime","time","date/time")), df.columns[0])
            if pd.api.types.is_numeric_dtype(df[ts_col]):
                df['time'] = pd.to_datetime(df[ts_col], unit="ms", errors="coerce")
            else:
                df['time'] = pd.to_datetime(df[ts_col], errors="coerce")
            
            rename_map = {}
            for col in df.columns:
                if col in ("open", "o"): rename_map[col] = "open"
                elif col in ("high", "h"): rename_map[col] = "high"
                elif col in ("low", "l"): rename_map[col] = "low"
                elif col in ("close", "c"): rename_map[col] = "close"
                elif col in ("volume", "v"): rename_map[col] = "volume"
            df = df.rename(columns=rename_map)
            
            df = df.dropna(subset=["time", "open", "high", "low", "close"]).sort_values("time")
            logger.info(f"📂 Loaded {len(df.tail(250))} fallback historical {timeframe} bars from CSV for {self.SYMBOL}")
            df_to_return = df.tail(250).reset_index(drop=True)
            self.temp_data_cache[tf_key] = df_to_return
            return df_to_return.copy()
        except Exception as e:
            logger.error(f"Error loading local historical data from {csv_path}: {e}")
            return None


    def calculate_rsi(self, close_prices, period=14):
        delta = close_prices.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
        avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
        rs = avg_gain / (avg_loss + 1e-6)
        rsi = 100 - (100 / (1 + rs))
        return rsi.fillna(50)

    def calculate_atr(self, df, period=14):
        high_low = df['high'] - df['low']
        high_close_prev = np.abs(df['high'] - df['close'].shift())
        low_close_prev = np.abs(df['low'] - df['close'].shift())
        tr = pd.concat([high_low, high_close_prev, low_close_prev], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1/period, min_periods=period).mean()
        return atr.bfill()

    def is_market_trending(self, df, atr_period=14, atr_ma_period=50):
        if len(df) < atr_ma_period:
            return True
        df['atr'] = self.calculate_atr(df.copy(), period=atr_period)
        df['atr_ma'] = df['atr'].rolling(window=atr_ma_period).mean()
        last_atr = df['atr'].iloc[-1]
        last_atr_ma = df['atr_ma'].iloc[-1]
        return last_atr > last_atr_ma

    def is_market_open(self):
        """Return True if the symbol currently has a live bid/ask tick (market is open)."""
        try:
            info = mt5.symbol_info(self.SYMBOL)
            if info is None:
                return False
            tick = mt5.symbol_info_tick(self.SYMBOL)
            if tick is None or tick.bid == 0.0:
                return False
            # session_deals==0 means no session active (e.g. weekend/holiday closure)
            return True
        except Exception:
            return False

    def get_spread(self):
        tick = mt5.symbol_info_tick(self.SYMBOL)
        if tick is None:
            return 0
        return tick.ask - tick.bid

    def calculate_dynamic_lot_size(self, stop_loss_price, entry_price, strategy_style="SCALPING", confidence=1.0, volatility_regime="NORMAL", news_multiplier=1.0):
        # ─── INSTITUTIONAL RISK-BASED LOT SIZING (1% Risk / Trade) ───
        account_info = mt5.account_info()
        equity = account_info.equity if account_info and account_info.equity > 0 else 1000.0
        
        # Risk 1% of account equity per trade
        risk_dollars = equity * (MAX_RISK_PCT / 100.0)  # e.g., $10 on $1000 equity
        
        sl_distance = abs(entry_price - stop_loss_price)
        if sl_distance <= 0:
            sl_distance = entry_price * 0.005 # Fallback 0.5% SL
            
        if self.SYMBOL == "XAUUSD":
            contract_size = 100.0
            min_lot, max_lot = 0.01, 0.05
            pips_or_dist = sl_distance
        elif self.SYMBOL == "BTCUSD":
            contract_size = 1.0
            min_lot, max_lot = 0.01, 0.02  # Hard cap at 0.02 lot for BTC to protect margin & capital!
            pips_or_dist = sl_distance
        elif "JPY" in self.SYMBOL or "CHF" in self.SYMBOL or "CAD" in self.SYMBOL:
            contract_size = 100000.0
            min_lot, max_lot = 0.01, 0.20
            pips_or_dist = sl_distance / entry_price
        else:
            contract_size = 100000.0
            min_lot, max_lot = 0.01, 0.20
            pips_or_dist = sl_distance

        raw_lot = risk_dollars / (pips_or_dist * contract_size + 1e-9)
        
        # ─── ICSRS v2: GRADUATED RISK MANAGEMENT ───
        trades = self.db.get_all_trades()
        # Only count live trades for this specific strategy
        live_trades_for_rule = [t for t in trades if getattr(t, 'is_live', True) and t.strategy_name == strategy_style and t.result in ("WIN", "LOSS")]
        num_live_trades = len(live_trades_for_rule)
        
        wins = sum(1 for t in live_trades_for_rule if t.result == "WIN")
        live_win_rate = (wins / num_live_trades) if num_live_trades > 0 else 0.50
        
        # Determine multiplier based on ICSRS v2 Stages
        icsrs_multiplier = 0.5 # Default stage 1 multiplier (0.5% risk)
        
        if num_live_trades <= 30:
            # Stage 1: Probation (0-30 trades)
            icsrs_multiplier = 0.5
            logger.info(f"🛡️ ICSRS Stage 1: {num_live_trades}/30 live trades. Locking risk at 0.5%.")
        elif num_live_trades <= 100:
            # Stage 2: Verification (31-100 trades)
            if live_win_rate >= 0.55:
                icsrs_multiplier = 1.0
                logger.info(f"📈 ICSRS Stage 2: {num_live_trades} trades. WR={live_win_rate*100:.1f}%. Scaling to 1.0%.")
            else:
                icsrs_multiplier = 0.5
                logger.info(f"🛡️ ICSRS Stage 2: {num_live_trades} trades. WR={live_win_rate*100:.1f}%. Maintaining 0.5%.")
        else:
            # Stage 3: Full AI Scaling (100+ trades)
            hist_wr = max(0.01, confidence)  # confidence parameter now passes historical_win_rate / 100
            # Formula: Mc = 0.50 + ((live_win_rate - 0.50) / (hist_wr - 0.50 + 1e-9)) * 0.75
            # Safeguard against zero division if hist_wr is exactly 0.50
            denom = hist_wr - 0.50
            if abs(denom) < 0.01:
                denom = 0.01 if denom >= 0 else -0.01
                
            icsrs_multiplier = 0.50 + ((live_win_rate - 0.50) / denom) * 0.75
            icsrs_multiplier = max(0.1, min(1.5, icsrs_multiplier)) # Cap at 0.1x to 1.5x
            logger.info(f"🚀 ICSRS Stage 3: {num_live_trades} trades. LiveWR={live_win_rate*100:.1f}%, HistWR={hist_wr*100:.1f}%. Scaled Multiplier={icsrs_multiplier:.2f}x.")

        scaled_lot = raw_lot * icsrs_multiplier
        
        # Factor B: Loss Streak Reduction (halve lot size after 3 consecutive losses for overall account health)
        completed_all = [t for t in trades if t.result in ("WIN", "LOSS")]
        loss_streak = 0
        for t in reversed(completed_all):
            if t.result == "LOSS":
                loss_streak += 1
            else:
                break
                
        if loss_streak >= 3:
            scaled_lot *= 0.5
            logger.info(f"⚠️ LOSS STREAK PROTECTION ACTIVE: {loss_streak} consecutive losses. Lot size halved to {scaled_lot:.2f}.")
            
        # Factor C: Volatility Cap
        if volatility_regime.upper() == "HIGH":
            max_lot = min(max_lot, 0.02 if self.SYMBOL == "BTCUSD" else 0.03)
            logger.info(f"⚡ VOLATILITY CAP ACTIVE: Vol regime HIGH. Capped lot to {max_lot}.")

        final_lot = round(max(min_lot, min(scaled_lot, max_lot)), 2)
        logger.info(f"📐 [RISK SIZING] Symbol={self.SYMBOL} | Equity=${equity:.2f} | Risk=${risk_dollars:.2f} | SL Dist={sl_distance:.2f} | Final Lot={final_lot}")
        return final_lot

    def calculate_indicators_dynamic(self, df):
        """Standardized technical indicators matching the ML Strategy Miner agent."""
        df = df.copy()
        close = df["close"]
        volume = df["volume"] if "volume" in df.columns else pd.Series(np.ones(len(df)), index=df.index)
        
        def rsi(series, period=14):
            delta = series.diff()
            gain = delta.where(delta > 0, 0.0)
            loss = -delta.where(delta < 0, 0.0)
            avg_gain = gain.ewm(com=period-1, min_periods=period).mean()
            avg_loss = loss.ewm(com=period-1, min_periods=period).mean()
            rs = avg_gain / (avg_loss + 1e-9)
            return (100 - (100 / (1 + rs))).fillna(50)
            
        df["rsi_7"] = rsi(close, 7)
        df["rsi_14"] = rsi(close, 14)
        df["rsi_21"] = rsi(close, 21)
        
        ma20 = close.rolling(20).mean()
        std20 = close.rolling(20).std()
        df["bb_upper"] = ma20 + 2 * std20
        df["bb_lower"] = ma20 - 2 * std20
        df["bb_pct"] = (close - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"] + 1e-9)
        
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        df["macd_line"] = ema12 - ema26
        df["macd_signal"] = df["macd_line"].ewm(span=9, adjust=False).mean()
        df["macd_hist"] = df["macd_line"] - df["macd_signal"]
        
        df["close_to_ema9"] = close / close.ewm(span=9).mean()
        df["close_to_ema21"] = close / close.ewm(span=21).mean()
        df["close_to_sma50"] = close / close.rolling(50).mean()
        df["close_to_sma200"] = close / close.rolling(200).mean()
        df["ema50"] = close.ewm(span=50, adjust=False).mean()
        df["ema200"] = close.ewm(span=200, adjust=False).mean()
        
        hl = df["high"] - df["low"]
        hc = np.abs(df["high"] - close.shift())
        lc = np.abs(df["low"] - close.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df["atr_14"] = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
        df["atr_ratio"] = df["atr_14"] / (close + 1e-9)
        
        vol_sma = volume.rolling(20).mean()
        df["volume_ratio"] = volume / (vol_sma + 1e-9)
        df["volume_change"] = volume.pct_change().fillna(0)
        df["volume_spread"] = (df["high"] - df["low"]) / (volume + 1e-9)
        
        df = df.replace([np.inf, -np.inf], np.nan).fillna(0)
        num_cols = df.select_dtypes(include=[np.number]).columns
        df[num_cols] = np.clip(df[num_cols], -1e6, 1e6)
        
        return df

    def check_signal_proximity(self, strategy_name, last_row, conditions):
        """Log diagnostic details if indicators are close to triggering strategy rules (within 10% range)."""
        if not PROXIMITY_CHECK_ENABLED:
            return
        for cond in conditions:
            feature = cond["feature"]
            op = cond["op"]
            value = cond["value"]
            
            if feature not in last_row:
                continue
                
            current = float(last_row[feature])
            diff = abs(current - value)
            
            # 10% threshold of target value (with fallback of 0.05 for close to zero bounds)
            threshold = abs(value * 0.10) if abs(value) > 1e-4 else 0.05
            
            if diff > 0 and diff <= threshold:
                logger.info(f"🔍 Proximity check [{strategy_name}]: {feature} is {current:.4f}, needs {op} {value:.4f} (distance: {diff:.4f})")

    def generate_signal_with_ai(self):
        """Dynamically loads and evaluates active regime-routed production strategies."""
        # --- Sunday Trade Protection ---
        # 6 is Sunday (UTC)
        if not self.bypass_sunday and datetime.datetime.utcnow().weekday() == 6:
            logger.info("🚫 Sunday Trade Protection Active. Blocking new entries to safeguard capital.")
            return None

        # 1. Load active strategies matching the current routed regime and risk level
        active_strategies, active_regime, active_risk = self.load_live_strategies()
        if not active_strategies:
            logger.info("No active strategies found in configuration matching router selections.")
            return None

        # 2. Iterate through all matched strategies and check for rule matches
        for strategy in active_strategies:
            rule_name = strategy.get("rule_name", "UNKNOWN")
            timeframe = strategy.get("timeframe", "M15")
            direction = strategy.get("direction", "LONG")
            conditions = strategy.get("conditions", [])
            atr_tp_mult = strategy.get("atr_tp_mult", 1.5)
            atr_sl_mult = strategy.get("atr_sl_mult", 0.75)
            
            logger.info(f"Checking strategy: {rule_name} | TF: {timeframe} | Dir: {direction}")

            # Fetch latest data for this specific strategy timeframe
            df = self.get_recent_data(timeframe)
            if df is None or len(df) < 50:
                logger.warning(f"Skipping strategy {rule_name} due to insufficient data for {timeframe}")
                continue
                
            # --- Dynamic Cooldown Guardrail ---
            tf_mins = 5
            tf_str = timeframe.upper()
            if tf_str.startswith("M"):
                try:
                    tf_mins = int(tf_str[1:])
                except:
                    tf_mins = 5
            elif tf_str.startswith("H"):
                try:
                    tf_mins = int(tf_str[1:]) * 60
                except:
                    tf_mins = 60
                    
            cooldown_bars = 2
            cooldown_duration = timedelta(minutes=tf_mins * cooldown_bars)
            
            last_entry = self.last_strategy_entry_time.get(rule_name)
            if last_entry is not None:
                current_bar_time = df['time'].iloc[-1]
                if current_bar_time - last_entry < cooldown_duration:
                    logger.info(f"⏳ Cooldown active for {rule_name}. Last entry: {last_entry}, current: {current_bar_time}. Skipping.")
                    continue
                    
            # --- Higher-Order Trend Confirmation Filters ---
            # Dynamic H4 Filter
            if strategy.get("h4_filter", False):
                df_h4 = self.get_recent_data("H4")
                if df_h4 is not None and len(df_h4) >= 50:
                    df_h4 = self.calculate_indicators_dynamic(df_h4)
                    h4_last = df_h4.iloc[-1]
                    h4_ema50 = h4_last["ema50"]
                    h4_ema200 = h4_last["ema200"]
                    
                    if direction == "LONG" and h4_ema50 <= h4_ema200:
                        logger.info(f"🚫 H4 Trend Filter blocked LONG entry for {rule_name}: H4 EMA50 ({h4_ema50:.4f}) <= EMA200 ({h4_ema200:.4f})")
                        continue
                    elif direction == "SHORT" and h4_ema50 > h4_ema200:
                        logger.info(f"🚫 H4 Trend Filter blocked SHORT entry for {rule_name}: H4 EMA50 ({h4_ema50:.4f}) > EMA200 ({h4_ema200:.4f})")
                        continue
                else:
                    logger.warning(f"Could not fetch sufficient H4 data to perform H4 trend validation for {rule_name}. Proceeding with caution.")

            # Dynamic H1 Filter
            if strategy.get("h1_filter", False):
                df_h1 = self.get_recent_data("H1")
                if df_h1 is not None and len(df_h1) >= 50:
                    df_h1 = self.calculate_indicators_dynamic(df_h1)
                    h1_last = df_h1.iloc[-1]
                    h1_ema50 = h1_last["ema50"]
                    h1_ema200 = h1_last["ema200"]
                    
                    if direction == "LONG" and h1_ema50 <= h1_ema200:
                        logger.info(f"🚫 H1 Trend Filter blocked LONG entry for {rule_name}: H1 EMA50 ({h1_ema50:.4f}) <= EMA200 ({h1_ema200:.4f})")
                        continue
                    elif direction == "SHORT" and h1_ema50 > h1_ema200:
                        logger.info(f"🚫 H1 Trend Filter blocked SHORT entry for {rule_name}: H1 EMA50 ({h1_ema50:.4f}) > EMA200 ({h1_ema200:.4f})")
                        continue
                else:
                    logger.warning(f"Could not fetch sufficient H1 data to perform H1 trend validation for {rule_name}. Proceeding with caution.")

            # Dynamic M30 Filter
            if strategy.get("m30_filter", False):
                df_m30 = self.get_recent_data("M30")
                if df_m30 is not None and len(df_m30) >= 50:
                    df_m30 = self.calculate_indicators_dynamic(df_m30)
                    m30_last = df_m30.iloc[-1]
                    m30_ema50 = m30_last["ema50"]
                    m30_ema200 = m30_last["ema200"]
                    
                    if direction == "LONG" and m30_ema50 <= m30_ema200:
                        logger.info(f"🚫 M30 Trend Filter blocked LONG entry for {rule_name}: M30 EMA50 ({m30_ema50:.4f}) <= EMA200 ({m30_ema200:.4f})")
                        continue
                    elif direction == "SHORT" and m30_ema50 > m30_ema200:
                        logger.info(f"🚫 M30 Trend Filter blocked SHORT entry for {rule_name}: M30 EMA50 ({m30_ema50:.4f}) > EMA200 ({m30_ema200:.4f})")
                        continue
                else:
                    logger.warning(f"Could not fetch sufficient M30 data to perform M30 trend validation for {rule_name}. Proceeding with caution.")
                    
            # Compute standardized indicators
            df = self.calculate_indicators_dynamic(df)
            
            # Evaluate conditions on the last row
            last_row = df.iloc[-1]
            
            if not conditions:
                logger.debug(f"Skipping strategy {rule_name} — no indicator conditions defined (likely a reference or custom plugin strategy).")
                continue

            conditions_met = True
            for cond in conditions:
                feature = cond["feature"]
                op = cond["op"]
                value = cond["value"]
                
                if feature not in df.columns:
                    conditions_met = False
                    logger.warning(f"Feature '{feature}' not found in DataFrame columns!")
                    break
                    
                val_actual = last_row[feature]
                
                if op == "<=" and not (val_actual <= value): conditions_met = False
                elif op == "<" and not (val_actual < value): conditions_met = False
                elif op == ">=" and not (val_actual >= value): conditions_met = False
                elif op == ">" and not (val_actual > value): conditions_met = False
                
                if not conditions_met:
                    break
                    
            if not conditions_met:
                self.check_signal_proximity(rule_name, last_row, conditions)
                continue
                
            if conditions_met:
                logger.info(f"🎯 STRATEGY RULES MATCHED! Triggering {direction} signal on {timeframe} via {rule_name}")
                
                signal = 'BUY' if direction == 'LONG' else 'SELL'
                entry_price = last_row['close']
                atr_at_entry = last_row['atr_14']
                
                # Dynamic SL and TP based on strategy ATR multipliers
                sl = (entry_price - (atr_at_entry * atr_sl_mult)) if signal == 'BUY' else (entry_price + (atr_at_entry * atr_sl_mult))
                tp = (entry_price + (atr_at_entry * atr_tp_mult)) if signal == 'BUY' else (entry_price - (atr_at_entry * atr_tp_mult))
                
                # Calculate recent swing high and low on the tail of the data (lookback 15 bars)
                swing_high = float(df['high'].tail(15).max())
                swing_low = float(df['low'].tail(15).min())
                
                # Simple RSI divergence detection (comparing latest bar to 5 bars ago)
                rsi_divergence = False
                if len(df) >= 6:
                    prev_close = df['close'].iloc[-6]
                    prev_rsi = df['rsi_14'].iloc[-6]
                    curr_close = last_row['close']
                    curr_rsi = last_row['rsi_14']
                    if (curr_close > prev_close and curr_rsi < prev_rsi) or (curr_close < prev_close and curr_rsi > prev_rsi):
                        rsi_divergence = True
                
                # Volatility regime calculation (relative to 20-period moving average of atr_ratio)
                volatility_regime = "NORMAL"
                if len(df) >= 20:
                    atr_ratio_ma = df['atr_ratio'].rolling(20).mean().iloc[-1]
                    curr_ratio = last_row['atr_ratio']
                    if curr_ratio > (1.2 * atr_ratio_ma):
                        volatility_regime = "HIGH"
                    elif curr_ratio < (0.8 * atr_ratio_ma):
                        volatility_regime = "LOW"
                        
                # Price momentum over last 5 bars
                price_momentum = 0.0
                if len(df) >= 6:
                    price_momentum = float((last_row['close'] - df['close'].iloc[-6]) / (df['close'].iloc[-6] + 1e-9))
                
                candidate_trade = TradeRecord(
                    timestamp=str(last_row['time']),
                    signal=signal,
                    entry_price=entry_price,
                    stop_loss=sl,
                    take_profit=tp,
                    lot_size=0.0,
                    ma_fast=float(last_row['close_to_ema9']),
                    ma_slow=float(last_row['close_to_ema21']),
                    rsi=float(last_row['rsi_14']),
                    atr=float(atr_at_entry),
                    volatility=float(last_row['atr_ratio']),
                    spread=float(self.get_spread()),
                    hour_of_day=int(last_row['time'].hour),
                    day_of_week=int(last_row['time'].weekday()),
                    swing_high=swing_high,
                    swing_low=swing_low,
                    rsi_divergence=rsi_divergence,
                    atr_multiplier_used=float(atr_sl_mult),
                    lookback_bars=int(strategy.get("horizon", 15)),
                    volatility_regime=volatility_regime,
                    volume_profile=float(last_row['volume_ratio']),
                    price_momentum=price_momentum,
                    strategy_name=rule_name,
                    trading_session=self._get_trading_session()
                )
                
                # Check Exness spread safety filter: don't enter if spread is too high
                spread = candidate_trade.spread
                if timeframe.upper() in ("M1", "M5") and spread > (atr_at_entry * 0.5):
                    logger.warning(f"Skipping trade due to high spread: {spread} (ATR: {atr_at_entry})")
                    continue
                
                # Run AITradingEngine classification check if enabled and model exists
                conf = 1.0
                if self.ai_engine and self.ai_engine.model is not None:
                    try:
                        features = self.ai_engine.extract_features(candidate_trade)
                        features_scaled = self.ai_engine.scaler.transform(features)
                        proba = self.ai_engine.model.predict_proba(features_scaled)[0][1]
                        conf = float(proba)
                        logger.info(f"AI Retraining Classifier Confidence: {conf:.2%}")
                        if conf < PERFORMANCE_THRESHOLD:
                            logger.info("AI confidence below threshold, skipping trade")
                            continue
                    except Exception as e:
                        logger.warning(f"AITradingEngine classifier check failed: {e}. Proceeding with base strategy rules.")
                
                # Evaluate Geopolitical Veto & Sizing logic (disabled per user preference)
                news_multiplier = 1.0

                # Compute lot size using the advanced three-phase positioning engine
                # Extract historical win rate from metadata to pass as confidence baseline for ICSRS Stage 3
                hist_wr = 0.50
                metrics = strategy.get("metrics", {})
                if isinstance(metrics, dict) and "win_rate" in metrics:
                    hist_wr = metrics["win_rate"] / 100.0

                lot_size = self.calculate_dynamic_lot_size(
                    candidate_trade.stop_loss,
                    candidate_trade.entry_price,
                    strategy_style=rule_name,
                    confidence=hist_wr,
                    volatility_regime=volatility_regime,
                    news_multiplier=news_multiplier
                )
                if "max_lot" in strategy:
                    lot_size = min(lot_size, strategy["max_lot"])
                candidate_trade.lot_size = lot_size
                
                # Double-check risk/reward
                risk = abs(candidate_trade.entry_price - candidate_trade.stop_loss)
                reward = abs(candidate_trade.take_profit - candidate_trade.entry_price)
                if risk == 0 or reward / risk < 1.0:
                    logger.info(f"Skipped trade due to low reward-to-risk ratio: {reward/risk:.2f}")
                    continue
                    
                # Standard safety distance check
                min_price_dist = candidate_trade.entry_price * 0.0005
                if abs(candidate_trade.take_profit - candidate_trade.entry_price) < min_price_dist:
                    if signal == 'BUY':
                        candidate_trade.take_profit = candidate_trade.entry_price + min_price_dist
                    else:
                        candidate_trade.take_profit = candidate_trade.entry_price - min_price_dist
                if abs(candidate_trade.stop_loss - candidate_trade.entry_price) < min_price_dist:
                    if signal == 'BUY':
                        candidate_trade.stop_loss = candidate_trade.entry_price - min_price_dist
                    else:
                        candidate_trade.stop_loss = candidate_trade.entry_price + min_price_dist
                        
                # --- NEWS BLACKOUT CHECK ---
                # Block trade if a HIGH-impact economic event is within 30 min window
                if NEWS_GUARD is not None:
                    blocked, reason = NEWS_GUARD.is_blackout_now(self.SYMBOL)
                    if blocked:
                        logger.warning(f"Trade blocked by News Guard: {reason}")
                        continue

                # Record entry time for cooldown tracking
                self.last_strategy_entry_time[rule_name] = df['time'].iloc[-1]
                self.last_ai_rule_name = rule_name
                return candidate_trade
                
        logger.info("No trading signal generated across any dynamic active strategies.")
        self.last_ai_rule_name = None
        return None

    def _get_trading_session(self) -> str:
        """Return current trading session name based on UTC hour."""
        h = datetime.datetime.utcnow().hour
        if 8 <= h < 12:    return "LONDON"
        if 12 <= h < 17:   return "NY"
        if 17 <= h < 21:   return "NY_CLOSE"
        if 21 <= h or h < 3: return "ASIAN"
        return "OFF"

    def generate_signal_custom_strategies(self):
        """Evaluate all custom strategy plugins and return the first matching TradeSignal."""
        if not self.custom_strategies:
            return None

        # --- Sunday Trade Protection ---
        if not self.bypass_sunday and datetime.datetime.utcnow().weekday() == 6:
            logger.info("🚫 Sunday Trade Protection Active (custom strategies).")
            return None

        # Get account equity from MT5
        account_info = mt5.account_info()
        equity = account_info.equity if account_info else 1000.0
        contract_scale = 100.0 if self.SYMBOL == "XAUUSD" else 1.0
        current_session = self._get_trading_session()

        signals = []
        for strategy in self.custom_strategies:
            # --- Phase 2: Detailed skip-reason logging ---
            if self.SYMBOL not in strategy.symbols:
                logger.debug(f"[{strategy.name}] Skipped — symbol {self.SYMBOL} not in supported list {strategy.symbols}")
                continue

            try:
                trade_signal = strategy.check_signal(
                    self.SYMBOL, self.get_recent_data, equity, contract_scale
                )
            except Exception as e:
                logger.warning(f"[{strategy.name}] ERROR during check_signal: {e}")
                continue

            if trade_signal is None:
                logger.debug(f"[{strategy.name}] No signal this cycle ({self.SYMBOL}, session={current_session})")
                continue

            direction = trade_signal.signal

            # --- Cooldown guardrail ---
            rule_name = trade_signal.rule_name
            tf_str = trade_signal.timeframe.upper()
            tf_mins = 5
            if tf_str.startswith("M"):
                try: tf_mins = int(tf_str[1:])
                except: tf_mins = 5
            elif tf_str.startswith("H"):
                try: tf_mins = int(tf_str[1:]) * 60
                except: tf_mins = 60

            cooldown_duration = timedelta(minutes=tf_mins * 2)
            last_entry = self.last_strategy_entry_time.get(rule_name)
            if last_entry is not None:
                now_utc = datetime.datetime.utcnow()
                time_remaining = cooldown_duration - (now_utc - last_entry)
                if time_remaining.total_seconds() > 0:
                    logger.info(f"[{strategy.name}] ⏳ Cooldown active — {time_remaining.seconds}s remaining for {rule_name}. Skipping.")
                    continue

            # --- NEWS BLACKOUT CHECK ---
            if NEWS_GUARD is not None:
                blocked, reason = NEWS_GUARD.is_blackout_now(self.SYMBOL)
                if blocked:
                    logger.warning(f"[{strategy.name}] Blocked by News Guard: {reason}")
                    continue

            # --- Geopolitical sentiment filter (disabled per user preference) ---
            news_multiplier = 1.0

            # --- Build TradeRecord from TradeSignal ---
            entry_price = trade_signal.entry_price
            sl = trade_signal.stop_loss
            tp = trade_signal.take_profit

            # R:R validation
            risk = abs(entry_price - sl)
            reward = abs(tp - entry_price)
            rr_ratio = reward / risk if risk > 0 else 0.0
            if risk == 0 or rr_ratio < 1.0:
                logger.info(f"[{strategy.name}] Skipped — R:R too low: {rr_ratio:.2f} (need ≥1.0) | Entry={entry_price:.2f} SL={sl:.2f} TP={tp:.2f}")
                continue

            # Min price distance safety
            spread = self.get_spread()
            if risk <= spread * 2:
                logger.info(f"[{strategy.name}] Skipped — SL too close to entry (risk={risk:.5f}, spread={spread:.5f})")
                continue

            # ATR at entry
            atr_at_entry = self.get_latest_atr() or 0.0
            volatility_regime = getattr(trade_signal, 'volatility_regime', 'NORMAL')

            # Lot sizing
            # Calculate Institutional Risk-Based Lot Size (1% Risk / Trade)
            lot_size = self.calculate_dynamic_lot_size(
                sl,
                entry_price,
                strategy_style="SCALPING",
                confidence=rr_ratio,
                volatility_regime=volatility_regime,
                news_multiplier=1.0
            )

            candidate_trade = TradeRecord(
                timestamp=str(datetime.datetime.utcnow()),
                signal=direction,
                entry_price=entry_price,
                stop_loss=sl,
                take_profit=tp,
                lot_size=lot_size,
                ma_fast=0.0,
                ma_slow=0.0,
                rsi=50.0,
                atr=atr_at_entry,
                volatility=0.0,
                spread=spread,
                hour_of_day=datetime.datetime.utcnow().hour,
                day_of_week=datetime.datetime.utcnow().weekday(),
                swing_high=0.0,
                swing_low=0.0,
                rsi_divergence=False,
                atr_multiplier_used=0.0,
                lookback_bars=15,
                volatility_regime=volatility_regime,
                volume_profile=0.0,
                price_momentum=0.0,
            )

            # Store partial-TP info
            if trade_signal.partial_tp_enabled:
                candidate_trade._partial_tp_price = trade_signal.partial_tp_price
                candidate_trade._partial_tp_pct = trade_signal.partial_tp_pct
            else:
                candidate_trade._partial_tp_price = None
                candidate_trade._partial_tp_pct = None

            # Phase 1: Tag with strategy attribution for DB & ML
            strat_tag = getattr(trade_signal, 'rule_name', None) or f"{strategy.name}-{self.SYMBOL}"
            candidate_trade.strategy_name = strat_tag
            candidate_trade.signal_confidence = round(rr_ratio, 3)
            candidate_trade.trading_session = current_session
            candidate_trade.market_regime = getattr(self, '_last_market_regime', 'NORMAL')
            signals.append(candidate_trade)
            
        signals.sort(key=lambda x: x.signal_confidence, reverse=True)
        return signals


    def place_trade(self, trade: TradeRecord):
        logger.info(f"Placing trade {trade.signal} at price {trade.entry_price} with lot size {trade.lot_size}")
        # Safety: re-check market is open before sending order
        if not self.is_market_open():
            logger.warning(f"⛔ {self.SYMBOL} market is closed. Trade aborted.")
            return False
        tick = mt5.symbol_info_tick(self.SYMBOL)
        if tick is None:
            logger.warning(f"⛔ {self.SYMBOL}: no tick data available. Trade aborted.")
            return False
        if trade.signal == 'BUY':
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        elif trade.signal == 'SELL':
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            logger.warning("Unknown trade signal; cannot place trade.")
            return False
        decimals = self.config['decimals']
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.SYMBOL,
            "volume": trade.lot_size,
            "type": order_type,
            "price": round(price, decimals),
            "sl": round(trade.stop_loss, decimals),
            "tp": round(trade.take_profit, decimals),
            "deviation": 20,
            "magic": MAGIC_NUMBER,
            "comment": f"AI_BOT {trade.signal}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED):
            logger.info(f"Trade placed successfully: ticket {result.order}, {trade.signal} {trade.lot_size} lots at {price}")

            # Register partial-TP tracking if this trade came from a custom strategy with partial TP
            partial_tp_price = getattr(trade, '_partial_tp_price', None)
            partial_tp_pct = getattr(trade, '_partial_tp_pct', None)
            if partial_tp_price is not None and partial_tp_pct is not None:
                self.partial_tp_tracker[result.order] = {
                    "partial_tp_price": partial_tp_price,
                    "partial_tp_pct": partial_tp_pct,
                    "done": False,
                }
                logger.info(f"📊 Partial TP registered for ticket {result.order}: close {partial_tp_pct*100:.0f}% at {partial_tp_price:.2f}")

            return True
        else:
            logger.error(f"Failed to place trade: {result.retcode} {result.comment}")
            return False

    def manage_trades(self):
        positions = mt5.positions_get(symbol=self.SYMBOL)
        if not positions:
            logger.info("No open trades to manage.")
            # Clean up partial-TP tracker for closed positions
            self.partial_tp_tracker = {}
            return

        active_tickets = {pos.ticket for pos in positions}
        # Remove stale entries from partial-TP tracker
        self.partial_tp_tracker = {k: v for k, v in self.partial_tp_tracker.items() if k in active_tickets}

        for pos in positions:
            tick = mt5.symbol_info_tick(self.SYMBOL)
            current_price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask
            unrealized_move = (current_price - pos.price_open) if pos.type == mt5.ORDER_TYPE_BUY else (pos.price_open - current_price)
            atr = self.get_latest_atr()
            if atr is None:
                continue

            # --- Partial Take-Profit Management (for custom strategy trades) ---
            if pos.ticket in self.partial_tp_tracker:
                pt = self.partial_tp_tracker[pos.ticket]
                if not pt.get("done", False):
                    partial_tp = pt["partial_tp_price"]
                    partial_pct = pt["partial_tp_pct"]
                    hit = False
                    if pos.type == mt5.ORDER_TYPE_BUY and current_price >= partial_tp:
                        hit = True
                    elif pos.type == mt5.ORDER_TYPE_SELL and current_price <= partial_tp:
                        hit = True
                    if hit:
                        close_volume = round(pos.volume * partial_pct, 2)
                        close_volume = max(0.01, close_volume)
                        if close_volume < pos.volume:
                            # Partial close
                            close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
                            close_price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask
                            close_request = {
                                "action": mt5.TRADE_ACTION_DEAL,
                                "symbol": self.SYMBOL,
                                "volume": close_volume,
                                "type": close_type,
                                "position": pos.ticket,
                                "price": round(close_price, self.config['decimals']),
                                "deviation": 20,
                                "magic": MAGIC_NUMBER,
                                "comment": "Partial TP",
                                "type_time": mt5.ORDER_TIME_GTC,
                                "type_filling": mt5.ORDER_FILLING_IOC,
                            }
                            result = mt5.order_send(close_request)
                            if result and result.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED):
                                logger.info(f"✅ Partial TP executed for ticket {pos.ticket}: closed {close_volume} lots at {close_price:.2f}")
                                # Move SL to breakeven on remaining position
                                self.modify_trade_sl(pos.ticket, pos.price_open)
                                logger.info(f"SL moved to breakeven for ticket {pos.ticket} after partial TP")
                            else:
                                retcode = result.retcode if result else 'N/A'
                                logger.warning(f"Partial TP failed for ticket {pos.ticket}: {retcode}")
                            pt["done"] = True

            # --- Standard breakeven and trailing stop management ---
            breakeven_trigger = ATR_MULT_BREAK_EVEN * atr
            trailing_trigger = ATR_MULT_TRAIL * atr
            current_sl = pos.sl if pos.sl > 0 else None
            # Spread buffer: ensures SL is above entry by at least spread+buffer so
            # we don't exit at 0 profit or a loss after spread/fees are deducted
            spread_buf = max(self.get_spread() * 1.5, atr * BREAKEVEN_BUFFER_MULT)
            if unrealized_move > breakeven_trigger:
                # BUG FIX: was pos.price_open (exact entry) — no spread buffer
                if pos.type == mt5.ORDER_TYPE_BUY:
                    new_sl = pos.price_open + spread_buf
                else:
                    new_sl = pos.price_open - spread_buf
                if current_sl is None or (pos.type == mt5.ORDER_TYPE_BUY and new_sl > current_sl) or (pos.type == mt5.ORDER_TYPE_SELL and new_sl < current_sl):
                    self.modify_trade_sl(pos.ticket, new_sl)
                    logger.info(f"Moved SL to break-even (+buffer) for ticket {pos.ticket}")
            if unrealized_move > trailing_trigger:
                if pos.type == mt5.ORDER_TYPE_BUY:
                    raw_sl = current_price - (ATR_MULT_TRAIL * atr)
                    # BUG FIX: clamp — trailing SL must never go below breakeven price
                    new_sl = max(raw_sl, pos.price_open + spread_buf)
                    if current_sl is None or new_sl > current_sl:
                        self.modify_trade_sl(pos.ticket, new_sl)
                        logger.info(f"Trailing SL updated for ticket {pos.ticket} to {new_sl:.2f}")
                else:
                    raw_sl = current_price + (ATR_MULT_TRAIL * atr)
                    # BUG FIX: clamp — trailing SL must never go above breakeven price
                    new_sl = min(raw_sl, pos.price_open - spread_buf)
                    if current_sl is None or new_sl < current_sl:
                        self.modify_trade_sl(pos.ticket, new_sl)
                        logger.info(f"Trailing SL updated for ticket {pos.ticket} to {new_sl:.2f}")

    def modify_trade_sl(self, ticket, new_sl):
        # Prevent MT5 10025 'No changes' error by comparing rounded values
        positions = mt5.positions_get(ticket=ticket)
        digits = 5
        current_tp = 0.0
        if positions and len(positions) > 0:
            pos = positions[0]
            symbol_info = mt5.symbol_info(pos.symbol)
            if symbol_info:
                digits = symbol_info.digits
            rounded_new = round(new_sl, digits)
            rounded_current = round(pos.sl, digits) if pos.sl > 0 else 0.0
            current_tp = round(pos.tp, digits) if pos.tp > 0 else 0.0
            if rounded_new == rounded_current:
                return
        else:
            rounded_new = round(new_sl, 5)

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": rounded_new,
            "tp": current_tp,
            "magic": MAGIC_NUMBER,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Failed to modify SL for ticket {ticket}: {result.retcode} {result.comment}")

    def get_latest_atr(self, period=14):
        df = self.get_recent_data(self.ENTRY_TIMEFRAME)
        if df is None or len(df) < period + 1:
            return None
        return self.calculate_atr(df, period=period).iloc[-1]

    def check_open_trades(self):
        pass

    # ─── MINIMUM PROFIT GATE ─────────────────────────────────────────────────

    def get_profit_gate_usd(self) -> float:
        """Calculate the minimum unrealised P&L (in USD) required on an existing
        position before the bot is allowed to open another trade on the SAME symbol.

        Formula:
            gate = max(
                PROFIT_GATE_EQUITY_PCT × account_equity,   # % of account
                spread_cost × PROFIT_GATE_SPREAD_MULT,      # covers spread/commission
                PROFIT_GATE_FLOOR_USD[symbol]               # instrument hard floor
            )

        Scaling examples (GBPUSD, typical 1-pip spread = ~$1 on 0.01 lot):
            $1 000 equity →  max($5.00, $3.00, $3.00) = $5.00  (≈ 5 pips)
            $5 000 equity →  max($25.00, $3.00, $3.00) = $25.00  (≈ 25 pips)
            $10 000 equity → max($50.00, $3.00, $3.00) = $50.00  (≈ 50 pips)
        """
        account_info = mt5.account_info()
        equity = account_info.equity if account_info and account_info.equity > 0 else 1000.0

        # ① Equity-percentage gate
        equity_gate = equity * PROFIT_GATE_EQUITY_PCT

        # ② Spread-cost gate — 3× round-trip spread so commission is always covered
        spread = self.get_spread()
        pip_value = self.config.get("pip_value", 0.0001)
        spread_cost = spread / pip_value * 10.0  # rough USD cost for 0.01 lot
        spread_gate = spread_cost * PROFIT_GATE_SPREAD_MULT

        # ③ Instrument hard floor
        floor = PROFIT_GATE_FLOOR_USD.get(self.SYMBOL, 5.0)

        gate = max(equity_gate, spread_gate, floor)
        return round(gate, 2)

    def check_profit_gate(self) -> tuple:
        """Return (allowed: bool, gate_usd: float, current_pl: float).

        allowed = True  → no open position on this symbol, OR existing P&L ≥ gate
        allowed = False → existing position P&L is below the gate; block new entry
        """
        if not PROFIT_GATE_ENABLED:
            return True, 0.0, 0.0

        positions = mt5.positions_get(symbol=self.SYMBOL)
        if not positions:
            # No open position → always allow new entry
            return True, 0.0, 0.0

        # Sum the unrealised P&L of ALL open positions on this symbol
        current_pl = sum(p.profit for p in positions)
        gate_usd   = self.get_profit_gate_usd()

        allowed = current_pl >= gate_usd
        return allowed, gate_usd, current_pl
    # ─────────────────────────────────────────────────────────────────────────

    def run_iteration(self):
        MAX_SIGNALS_PER_CYCLE = 3  # Phase 4: Place up to 3 best signals per cycle
        logger.info(f"🔄 Starting trading iteration for symbol {self.SYMBOL}...")
        self.temp_data_cache = {}

        # Update geopolitical news sentiment disabled per user preference
        pass

        if not self.connect_mt5():
            return
        self.manage_trades()
        self.check_open_trades()

        # Enforce strict account-wide risk protection: count positions across ALL symbols combined
        all_positions = mt5.positions_get()
        num_positions = len(all_positions) if all_positions else 0
        if num_positions >= MAX_OPEN_TRADES:
            logger.info(f"Max global open trades ({MAX_OPEN_TRADES}) reached across account. Blocking new entries.")
            return

        slots_available = MAX_OPEN_TRADES - num_positions
        trades_to_place = min(MAX_SIGNALS_PER_CYCLE, slots_available)

        # ── Profit Gate: block new entry if existing P&L too low ─────────────
        gate_allowed, gate_usd, current_pl = self.check_profit_gate()
        if not gate_allowed:
            logger.info(
                f"🚫 [PROFIT GATE] {self.SYMBOL}: existing P&L ${current_pl:.2f} "
                f"< required ${gate_usd:.2f}. New entry blocked — "
                f"waiting for existing position to reach profit threshold."
            )
            return

        # --- Layer 1: JSON engine (mined ML rules) ---
        json_trade = self.generate_signal_with_ai()
        if json_trade:
            logger.info(f"[JSON ENGINE] Signal generated | Rule: {getattr(self, 'last_ai_rule_name', 'UNKNOWN')} | Symbol: {self.SYMBOL} | Direction: {json_trade.signal}")
            if self.place_trade(json_trade):
                self.json_mgr.update_account_data_from_trade(json_trade)
                trades_to_place -= 1
        else:
            logger.debug("[JSON ENGINE] No signal this cycle from mined rules")

        if trades_to_place <= 0:
            logger.info(f"[{self.SYMBOL}] Slot limit reached after JSON engine trade. Skipping custom strategies.")
            return

        # --- Layer 2: Custom strate4gy plugins (ALL signals, ranked by R:R) ---
        ranked_signals = self.generate_signal_custom_strategies()
        if not ranked_signals:
            logger.info("No trading signal generated (JSON + custom strategies)")
            return

        placed = 0
        for trade in ranked_signals:
            if placed >= trades_to_place:
                break
            # Re-check slot limit before each placement
            current_positions = mt5.positions_get()
            if current_positions and len(current_positions) >= MAX_OPEN_TRADES:
                logger.info(f"Max open trades reached mid-cycle. Stopping at {placed} custom signal(s).")
                break
            if self.place_trade(trade):
                # Register cooldown only on successful placement
                strat_name = getattr(trade, 'strategy_name', self.SYMBOL)
                self.last_strategy_entry_time[strat_name] = datetime.datetime.utcnow()
                self.json_mgr.update_account_data_from_trade(trade)
                placed += 1
                logger.info(f"🟢 Placed trade #{placed}/{trades_to_place}: [{trade.strategy_name}] {trade.signal} {self.SYMBOL}")

        if placed > 0:
            completed = [t for t in self.db.get_all_trades() if t.result in ('WIN', 'LOSS')]
            if len(completed) >= MIN_TRADES_FOR_LEARNING and len(completed) % 10 == 0 and self.ai_engine:
                logger.info("🧠 Triggering AI retrain...")
                self.ai_engine.train_model()

    def run_continuous(self):
        logger.info(f"🔄 Starting continuous trading mode for {self.SYMBOL}...")
        self.initialize_ai_learning()
        self.show_performance_stats()
        try:
            while True:
                logger.info("⏳ Running new iteration...")
                self.run_iteration()
                logger.info("⏲ Waiting 30 seconds before next iteration")
                time.sleep(30)
        except KeyboardInterrupt:
            logger.info("🛑 Stopping bot...")
        finally:
            mt5.shutdown()
            logger.info("👋 Bot stopped. MT5 connection closed.")

    def show_performance_stats(self):
        logger.info("=" * 60)
        logger.info(f"📊 PERFORMANCE STATISTICS for {self.SYMBOL}")
        logger.info("=" * 60)
        
        # Load completed trades directly from the database (source of truth!)
        trades = self.db.get_all_trades()
        completed = [t for t in trades if t.result in ('WIN', 'LOSS')]
        
        total_trades = len(completed)
        winning_trades = len([t for t in completed if t.result == 'WIN'])
        losing_trades = len([t for t in completed if t.result == 'LOSS'])
        total_profit = sum(t.profit for t in completed if t.profit is not None)
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        logger.info(f"Total Trades: {total_trades}")
        logger.info(f"Winning Trades: {winning_trades}")
        logger.info(f"Losing Trades: {losing_trades}")
        logger.info(f"Win Rate: {win_rate:.2f}%")
        logger.info(f"Total Profit: {total_profit:.2f} USD")
        if self.ai_engine:
            logger.info(f"AI Confidence: {self.ai_engine.ai_confidence:.2%}")
        logger.info("=" * 60)

def run_continuous_both(bots, weekend_btc_only=False):
    num = len(bots)
    symbols = [b.SYMBOL for b in bots]
    logger.info(f"🔄 Starting continuous multi-asset trading mode for {num} symbols: {symbols}")
    if weekend_btc_only:
        logger.info("ℹ️ Weekend BTCUSD-only mode is active. All non-BTC symbols paused until Monday UTC.")
    logger.info("💡 Each market is checked independently — closed markets are skipped automatically.")
    logger.info(f"⚙️ Global slot cap: {MAX_OPEN_TRADES} | Per-symbol cap: 2 | Profit Gate: ENABLED")
    for bot in bots:
        bot.initialize_ai_learning()
        bot.show_performance_stats()

    try:
        while True:
            logger.info("\n⏳ Running multi-asset iteration...")
            if not mt5.initialize():
                logger.error("MT5 Initialization failed")
                time.sleep(10)
                continue
            if not mt5.login(login=ACCOUNT, password=PASSWORD, server=SERVER):
                logger.error("Failed to connect to MT5 server")
                time.sleep(10)
                continue

            # Global account-wide position limit guard
            all_pos = mt5.positions_get()
            num_positions = len(all_pos) if all_pos else 0

            # Symbol rotation: alternate evaluation order every iteration so neither asset starves the other
            bots.reverse()
            logger.info(f"🔄 Symbol Evaluation Order this iteration: {[b.SYMBOL for b in bots]}")

            for bot in bots:
                # --- Per-symbol weekend check ---
                if weekend_btc_only and bot.SYMBOL != "BTCUSD" and datetime.datetime.utcnow().weekday() in (5, 6):
                    logger.info(f"ℹ️ Weekend Mode: {bot.SYMBOL} is paused for the weekend. Will automatically resume on Monday UTC.")
                    continue

                # --- Per-symbol market open check ---
                if not bot.is_market_open():
                    logger.info(f"🔴 {bot.SYMBOL} market is CLOSED — skipping this cycle, will retry next iteration.")
                    continue  # skip this bot, but keep the OTHER bot running!

                logger.info(f"🟢 {bot.SYMBOL} market is OPEN — proceeding.")

                # Always manage any open positions even if limit hit
                bot.manage_trades()

                # Re-check global & per-symbol position limits
                all_pos = mt5.positions_get()
                num_positions = len(all_pos) if all_pos else 0
                symbol_positions = [p for p in (all_pos or []) if p.symbol == bot.SYMBOL]
                # ── Per-symbol cap: max 2 trades per pair so no single pair hogs all slots
                # (was 3 — caused GBPUSD/USDCAD to consume all 6 global slots)
                MAX_PER_SYMBOL = 2

                if num_positions >= MAX_OPEN_TRADES:
                    logger.info(f"⛔ Max global open trades ({MAX_OPEN_TRADES}) reached across account. Blocking new entries for {bot.SYMBOL}.")
                    continue
                if len(symbol_positions) >= MAX_PER_SYMBOL:
                    logger.info(f"⛔ Max symbol position limit ({MAX_PER_SYMBOL}) reached for {bot.SYMBOL}. Blocking new entries.")
                    continue

                bot.run_iteration()

            logger.info("⏲ Waiting 30 seconds before next iteration")

            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("🛑 Stopping multi-asset bot...")
    finally:
        mt5.shutdown()
        logger.info("👋 Bot stopped. MT5 connection closed.")

def main():
    import argparse
    print("\n" + "=" * 50)
    print("AI-POWERED MT5 TRADING BOT")
    print("=" * 50)
    
    # Non-interactive CLI Argument Parser (Safe mode)
    parser = argparse.ArgumentParser(description="AI-Powered MT5 Trading Bot")
    parser.add_argument("--symbol", type=str, choices=["1", "2", "3", "4", "BTCUSD", "XAUUSD", "BOTH", "ALL"], help="Symbol choice: 1=BTCUSD, 2=XAUUSD, 3=BOTH, 4=ALL")
    parser.add_argument("--news-guard", type=str, choices=["Y", "N", "y", "n"], help="Enable News Guard: Y/N")
    parser.add_argument("--mode", type=str, choices=["1", "2", "3", "4", "5", "6", "7", "8", "test", "continuous", "train", "stats", "init"], help="Execution mode")
    parser.add_argument("--bypass-sunday", action="store_true", help="Bypass Sunday trade protection safety check")
    parser.add_argument("--sunday-mode", type=str, choices=["1", "2", "3"], help="Sunday behavior: 1=Trade Crypto only, 2=Bypass both, 3=Block both")
    args, unknown = parser.parse_known_args()

    def safe_input(prompt, default=None):
        """input() wrapper — returns default on EOFError/KeyboardInterrupt."""
        try:
            return input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            if default is not None:
                logger.info(f"Non-interactive session detected. Auto-defaulting: '{default}'")
                return default
            logger.info("Input stream closed or interrupted. Exiting bot.")
            mt5.shutdown()
            raise SystemExit(0)

    # 1. Resolve Symbol Choice
    sym_choice = None
    if args.symbol:
        if args.symbol in ("1", "BTCUSD"): sym_choice = '1'
        elif args.symbol in ("2", "XAUUSD"): sym_choice = '2'
        elif args.symbol in ("3", "BOTH"): sym_choice = '3'
        elif args.symbol in ("4", "ALL"): sym_choice = '4'
        logger.info(f"Command-line symbol override active: {args.symbol} (Option '{sym_choice}')")
    
    if sym_choice is None:
        print("Select symbol option to trade:")
        print("1. BTCUSD only")
        print("2. XAUUSD only")
        print("3. BOTH BTCUSD & XAUUSD (Simultaneous)")
        print("4. ALL PORTFOLIO (BTCUSD, XAUUSD + 7 Forex Majors)")
        sym_choice = safe_input("Enter choice (1-4): ", default="1")

    # 1.5. Resolve Sunday Mode (only if running on Sunday or argument is passed)
    sunday_mode = None
    if args.sunday_mode:
        sunday_mode = args.sunday_mode
        logger.info(f"Command-line Sunday mode override active: {args.sunday_mode}")
    elif datetime.datetime.utcnow().weekday() in (5, 6):
        print("\n" + "=" * 50)
        print("⚠️ TODAY IS THE WEEKEND (UTC)")
        print("Select Sunday Trade Protection / Weekend behavior:")
        print("1. Trade BTCUSD only on weekend (Bypass Sunday block for BTCUSD, pause XAUUSD until Monday)")
        print("2. Continue with BOTH (Bypass Sunday block for both XAUUSD and BTCUSD)")
        print("3. Full Protection (Enable Sunday block for both XAUUSD and BTCUSD)")
        print("=" * 50)
        sunday_mode = safe_input("Enter choice (1-3): ", default="1")

    # Resolve bypass_sunday settings based on Sunday Mode or CLI args
    btc_bypass = args.bypass_sunday
    xau_bypass = args.bypass_sunday
    weekend_btc_only = False
    
    if sunday_mode == '1':
        btc_bypass = True
        xau_bypass = False
        weekend_btc_only = True
        logger.info("Weekend Mode: Sunday block BYPASSED for BTCUSD, XAUUSD paused until Monday UTC.")
    elif sunday_mode == '2':
        btc_bypass = True
        xau_bypass = True
        logger.info("Weekend Mode: Sunday block BYPASSED for both BTCUSD and XAUUSD.")
    elif sunday_mode == '3':
        btc_bypass = False
        xau_bypass = False
        logger.info("Weekend Mode: Sunday block ACTIVE for both BTCUSD and XAUUSD.")

    if sym_choice == '1':
        symbol = "BTCUSD"
        bots = [SmartTradingBot("BTCUSD", bypass_sunday=btc_bypass)]
    elif sym_choice == '2':
        symbol = "XAUUSD"
        bots = [SmartTradingBot("XAUUSD", bypass_sunday=xau_bypass)]
    elif sym_choice == '3':
        symbol = "BOTH"
        bots = [
            SmartTradingBot("BTCUSD", bypass_sunday=btc_bypass),
            SmartTradingBot("XAUUSD", bypass_sunday=xau_bypass)
        ]
    elif sym_choice == '4':
        symbol = "ALL"
        forex_pairs = ["USDJPY", "USDCHF", "USDCAD", "GBPUSD", "AUDUSD", "NZDUSD", "EURUSD"]
        bots = [
            SmartTradingBot("BTCUSD", bypass_sunday=btc_bypass),
            SmartTradingBot("XAUUSD", bypass_sunday=xau_bypass)
        ] + [SmartTradingBot(pair, bypass_sunday=xau_bypass) for pair in forex_pairs]
    else:
        print("Invalid choice, exiting.")
        return

    # 2. Resolve News Guard Toggle (disabled per user preference)
    NEWS_GUARD = None
    print("[NEWS GUARD] DISABLED — news-based protections have been permanently disabled.")

    # 3. Resolve Execution Mode Choice
    mode_choice = None
    if args.mode:
        if args.mode in ("1", "test"): mode_choice = "1"
        elif args.mode in ("2", "continuous"): mode_choice = "2"
        elif args.mode in ("3", "train"): mode_choice = "3"
        elif args.mode in ("4", "stats"): mode_choice = "4"
        elif args.mode in ("5", "init"): mode_choice = "5"
        elif args.mode == "6": mode_choice = "6"
        elif args.mode == "7": mode_choice = "7"
        elif args.mode == "8": mode_choice = "8"
        logger.info(f"Command-line execution mode override active: {args.mode} (Option '{mode_choice}')")

    # If running headlessly/non-interactively, and no command line mode was explicitly set, default to continuous
    is_headless = False
    if mode_choice is None:
        print("\n" + "=" * 50)
        print(f"Bot running option: {symbol}")
        print("1. Single Run Test")
        print("2. Continuous Trading")
        print("3. Train AI Model")
        print("4. Show Performance Stats")
        print("5. Initialize AI Learning")
        print("6. Exit")
        print("7. Import Trades From MT5 (Profitable or Losing)")
        print("8. Delete Historical Trades")
        print("=" * 50)
        # Check if stdin is active, else auto-trigger continuous mode
        try:
            # We pass a default value for choice if stdin EOF occurs
            mode_choice = safe_input("\nChoose option (1-8): ", default="2")
        except SystemExit:
            raise
        except Exception:
            mode_choice = "2"

    if mode_choice == '1':
        for bot in bots:
            bot.run_iteration()

    elif mode_choice == '2':
        if symbol in ["BOTH", "ALL"]:
            run_continuous_both(bots, weekend_btc_only=weekend_btc_only)
        else:
            bots[0].run_continuous()

    elif mode_choice == '3':
        for bot in bots:
            if bot.ai_engine:
                bot.ai_engine.train_model()

    elif mode_choice == '4':
        for bot in bots:
            bot.show_performance_stats()

    elif mode_choice == '5':
        for bot in bots:
            bot.initialize_ai_learning()

    elif mode_choice == '6':
        mt5.shutdown()
        print("Goodbye. Bot stopped cleanly.")
        return

    elif mode_choice == '7':
        print("Import options:")
        print("1 - Import only profitable trades")
        print("2 - Import only bottom 20% losing trades")
        opt = safe_input("Enter option (1 or 2): ", default="1")
        if opt == '1':
            logger.info("Importing profitable trades only...")
            for bot in bots:
                bot.fetch_profitable_trades(past_days=730)
                bot.initialize_ai_learning()
                bot.show_performance_stats()
        elif opt == '2':
            logger.info("Importing bottom 20% losing trades...")
            for bot in bots:
                bot.fetch_worst_losing_trades(past_days=730, losing_percent=20)
                bot.initialize_ai_learning()
                bot.show_performance_stats()
        else:
            print("Invalid option.")

    elif mode_choice == '8':
        print("Delete options:")
        print("1. Delete all trades")
        print("2. Delete trades by date range (YYYY-MM-DD)")
        opt = safe_input("Choose option (1-2): ", default="1")
        if opt == '1':
            for bot in bots:
                deleted = bot.db.delete_all_trades()
                bot.json_mgr.reset_account_stats()
                print(f"[{bot.SYMBOL}] Deleted all {deleted} trades. Account stats reset.")
        elif opt == '2':
            start_date = safe_input("Enter start date (YYYY-MM-DD): ")
            end_date   = safe_input("Enter end date (YYYY-MM-DD): ")
            start_iso  = f"{start_date}T00:00:00"
            end_iso    = f"{end_date}T23:59:59"
            for bot in bots:
                deleted = bot.db.delete_trades_in_range(start_iso, end_iso)
                bot.json_mgr.reset_account_stats()
                print(f"[{bot.SYMBOL}] Deleted {deleted} trades from {start_date} to {end_date}.")
        else:
            print("Invalid deletion option.")

    else:
        print("Invalid choice. Please select 1-8.")

if __name__ == "__main__":
    main()