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

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time
import json
import os
import warnings
from dataclasses import dataclass
from typing import List, Optional
import sqlite3
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import yfinance as yf
import datetime
import lightgbm as lgb

warnings.filterwarnings('ignore')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Add safe LightGBM import so "lgb" is defined (or None if not installed)
try:
    import lightgbm as lgb
except Exception:
    lgb = None
    logger.warning("LightGBM not available. AI training and model persistence will be disabled.")

# --- YOUR PERSONAL DETAILS HERE ---
ACCOUNT = 279628404
PASSWORD = 'Ankit@2k23'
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

SYMBOLS = list(SYMBOL_CONFIGS.keys())
MAX_RISK_PCT = 1.0
MAX_DAILY_LOSS_PCT = 15.0
MAX_OPEN_TRADES = 3
MAGIC_NUMBER = 123456
LEARNING_ENABLED = True
MIN_TRADES_FOR_LEARNING = 10
PERFORMANCE_THRESHOLD = 0.7
DB_FILE = "trading_bot_data.db"
MODEL_FILE = "trading_model.json"
ACCOUNT_DATA_DIR = "account_data"
GLOBAL_LEARNING_FILE = "global_learning_data.json"
ATR_MULT_BREAK_EVEN = 0.5
ATR_MULT_TRAIL = 1.0
ATR_MULT_TP_MAX = 5.0
PARTIAL_CLOSE_PCT = 0.4
DAILY_PROFIT_LOCK_MULT = 0.5
DAILY_PROFIT_TARGET = 0.02
OPTIMIZATION_FREQUENCY = 15
PARAMETER_GRID = {
    'atr_multipliers': [0.5, 0.75, 1.0, 1.25, 1.5, 2.0],
    'lookback_periods': [10, 15, 20, 25, 30],
    'rsi_periods': [12, 14, 16, 18, 20]
}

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

    def _init_db(self):
        with sqlite3.connect(self.db_file) as conn:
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
                    duration INTEGER
                )
            ''')
            conn.commit()
            logger.info("✅ Database schema checked and ready")

    def save_trade(self, trade: TradeRecord):
        with sqlite3.connect(self.db_file) as conn:
            c = conn.cursor()
            c.execute('''
                INSERT INTO trades (
                    timestamp, signal, entry_price, stop_loss, take_profit,
                    lot_size, ma_fast, ma_slow, rsi, atr,
                    volatility, spread, hour_of_day, day_of_week,
                    swing_high, swing_low, rsi_divergence, atr_at_entry,
                    atr_at_exit, atr_multiplier_used, lookback_bars,
                    volatility_regime, market_session, volume_profile, price_momentum,
                    result, profit, duration
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade.timestamp, trade.signal, trade.entry_price, trade.stop_loss, trade.take_profit,
                trade.lot_size, trade.ma_fast, trade.ma_slow, trade.rsi, trade.atr,
                trade.volatility, trade.spread, trade.hour_of_day, trade.day_of_week,
                trade.swing_high, trade.swing_low, int(trade.rsi_divergence), trade.atr_at_entry,
                trade.atr_at_exit, trade.atr_multiplier_used, trade.lookback_bars,
                trade.volatility_regime, trade.market_session,
                trade.volume_profile, trade.price_momentum,
                trade.result, trade.profit, trade.duration
            ))
            conn.commit()

    def get_all_trades(self) -> List[TradeRecord]:
        with sqlite3.connect(self.db_file) as conn:
            c = conn.cursor()
            c.execute('SELECT * FROM trades ORDER BY id')
            rows = c.fetchall()
            trades = []
            for r in rows:
                try:
                    trade = TradeRecord(
                        timestamp=r[1],
                        signal=r[2],
                        entry_price=r[3],
                        stop_loss=r[4],
                        take_profit=r[5],
                        lot_size=r[6],
                        ma_fast=r[7],
                        ma_slow=r[8],
                        rsi=r[9],
                        atr=r[10],
                        volatility=r[11],
                        spread=r[12],
                        hour_of_day=r[13],
                        day_of_week=r[14],
                        swing_high=r[15],
                        swing_low=r[16],
                        rsi_divergence=bool(r[17]),
                        atr_at_entry=r[18],
                        atr_at_exit=r[19],
                        atr_multiplier_used=r[20],
                        lookback_bars=r[21],
                        volatility_regime=r[22],
                        market_session=r[23],
                        volume_profile=r[24],
                        price_momentum=r[25],
                        result=r[26],
                        profit=r[27],
                        duration=r[28]
                    )
                    trades.append(trade)
                except Exception as e:
                    logger.warning(f"Skipping malformed trade record: {e}")
            return trades

    def delete_trades_in_range(self, start_date: str, end_date: str):
        with sqlite3.connect(self.db_file) as conn:
            c = conn.cursor()
            c.execute('''
                DELETE FROM trades WHERE timestamp >= ? AND timestamp <= ?
            ''', (start_date, end_date))
            deleted = c.rowcount
            conn.commit()
        logger.info(f"Deleted {deleted} trades from {start_date} to {end_date}")
        return deleted

    def delete_all_trades(self):
        with sqlite3.connect(self.db_file) as conn:
            c = conn.cursor()
            c.execute('DELETE FROM trades')
            deleted = c.rowcount
            conn.commit()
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
            subsample=0.8                # Use 80% of data for each tree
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
    def __init__(self, symbol):
        if symbol not in SYMBOL_CONFIGS:
            raise ValueError(f"Symbol '{symbol}' is not in configuration.")

        self.symbol = symbol
        self.config = SYMBOL_CONFIGS[symbol]
        self.SYMBOL = self.config['symbol_name']
        self.ENTRY_TIMEFRAME = self.config['entry_tf']
        self.CONFIRM_TIMEFRAME = self.config['confirm_tf']

        self.DB_FILE = os.path.join(PATHS["databases"], f"trading_bot_data_{self.symbol}.db")
        self.ACCOUNT_DATA_DIR = os.path.join(PATHS["databases"], "..", "account", "account_279628404")
        self.json_mgr = JSONDataManager(ACCOUNT, data_dir=self.ACCOUNT_DATA_DIR)

        self.db = TradingDatabase(self.DB_FILE)
        self.ai_engine = AITradingEngine(self.db, self.json_mgr) if LEARNING_ENABLED else None

        self.profit_lock_active = False
        logger.info(f"✅ SmartTradingBot initialized successfully for {self.SYMBOL}")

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
        if self.ai_engine:
            logger.info("🎓 Training AI model from history...")
            self.ai_engine.train_model()
            logger.info("✅ AI training completed.")

    def get_recent_data(self, timeframe):
        if not mt5.initialize():
            logger.error("MT5 not initialized for data fetch")
            return None
        
        mt5_intervals = {
            "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30, "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4
        }
        mt5_interval = mt5_intervals.get(timeframe)
        if not mt5_interval:
            logger.error(f"Invalid timeframe: {timeframe}")
            return None
            
        rates = mt5.copy_rates_from_pos(self.SYMBOL, mt5_interval, 0, 200)
        if rates is None or len(rates) == 0:
            logger.warning("No market data retrieved")
            return None
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df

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
        return atr.fillna(method='backfill')

    def is_market_trending(self, df, atr_period=14, atr_ma_period=50):
        if len(df) < atr_ma_period:
            return True
        df['atr'] = self.calculate_atr(df.copy(), period=atr_period)
        df['atr_ma'] = df['atr'].rolling(window=atr_ma_period).mean()
        last_atr = df['atr'].iloc[-1]
        last_atr_ma = df['atr_ma'].iloc[-1]
        return last_atr > last_atr_ma

    def get_spread(self):
        tick = mt5.symbol_info_tick(self.SYMBOL)
        if tick is None:
            return 0
        return tick.ask - tick.bid

    def calculate_dynamic_lot_size(self, stop_loss_price, entry_price, confidence=None, news_multiplier=1.0):
        info = mt5.account_info()
        if not info:
            logger.warning("MT5 account info not found, using min lot size from config")
            return self.config['min_lot']
        balance = info.balance
        max_lot = self.config['max_lot']
        min_lot = self.config['min_lot']
        risk_pct = MAX_RISK_PCT
        if confidence is not None and confidence > 0.85:
            risk_pct = min(MAX_RISK_PCT * 1.5, 2)
        risk_amount = balance * (risk_pct / 100.0)
        stop_dist = abs(entry_price - stop_loss_price)
        if stop_dist < 1e-6:
            return min_lot
        pip_value = self.config['pip_value']
        lot = risk_amount / (stop_dist * pip_value)
        lot = round(max(min_lot, min(lot, max_lot)), 2)
        
        # Factor D: Geopolitical News Risk Multiplier & Alignment Multiplier
        risk_multiplier = 1.0
        sentiment_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       'results', 'news_sentiment.json')
        if os.path.exists(sentiment_path):
            try:
                with open(sentiment_path, "r", encoding="utf-8") as f:
                    sent_data = json.load(f)
                    risk_multiplier = float(sent_data.get("risk_multiplier", 1.0))
            except Exception as e:
                logger.warning(f"Failed to read news sentiment risk multiplier: {e}")
        
        # Scale by global risk multiplier
        if risk_multiplier < 1.0:
            lot = lot * risk_multiplier
            logger.info(f"📰 Global macro risk scaling active. Multiplier: {risk_multiplier:.2f}")
            
        # Scale by strategy-sentiment alignment multiplier
        if news_multiplier != 1.0:
            lot = lot * news_multiplier
            logger.info(f"📰 Strategy-sentiment alignment scaling active. Multiplier: {news_multiplier:.2f}")
            
        # Enforce final bounds and rounding
        lot = round(max(min_lot, min(lot, max_lot)), 2)
            
        return lot

    def generate_signal_with_ai(self):
        # --- Sunday Trade Protection ---
        # 6 is Sunday (UTC)
        if datetime.datetime.utcnow().weekday() == 6:
            logger.info("🚫 Sunday Trade Protection Active. Blocking new entries to safeguard capital.")
            return None

        # --- Geopolitical/Macro News Sentiment Filters ---
        btc_sentiment_score = 0.0
        btc_impact_weight = 0.0
        xau_sentiment_score = 0.0
        xau_impact_weight = 0.0
        sentiment_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       'results', 'news_sentiment.json')
        if os.path.exists(sentiment_path):
            try:
                with open(sentiment_path, "r", encoding="utf-8") as f:
                    sent_data = json.load(f)
                    btc_sentiment_score = float(sent_data.get("btc_sentiment_score", 0.0))
                    btc_impact_weight = float(sent_data.get("btc_impact_weight", 0.0))
                    xau_sentiment_score = float(sent_data.get("xau_sentiment_score", 0.0))
                    xau_impact_weight = float(sent_data.get("xau_impact_weight", 0.0))
                    logger.info(f"📰 Geopolitical News Sentiment -> BTC: Score={btc_sentiment_score:.2f}, Weight={btc_impact_weight:.2f} | Gold: Score={xau_sentiment_score:.2f}, Weight={xau_impact_weight:.2f}")
            except Exception as e:
                logger.warning(f"Could not load news sentiment for trade filters: {e}")

        df_entry = self.get_recent_data(self.ENTRY_TIMEFRAME)
        df_confirm = self.get_recent_data(self.CONFIRM_TIMEFRAME)

        if df_entry is None or df_confirm is None:
            logger.warning("Not enough data for multi-timeframe analysis.")
            return None

        if not self.is_market_trending(df_entry):
            logger.info("Market is not trending on entry timeframe. Skipping trade.")
            return None
            
        params = self.ai_engine.adaptive_params
        df_entry = self.calculate_indicators_live(df_entry, params)
        df_confirm = self.calculate_indicators_live(df_confirm, params)
        
        if len(df_entry) < 2 or len(df_confirm) < 1:
            logger.warning("Not enough data to check for signals.")
            return None

        last_entry_data = df_entry.iloc[-1]
        prev_entry_data = df_entry.iloc[-2]
        last_confirm_data = df_confirm.iloc[-1]

        signal = None
        if prev_entry_data['ma_fast'] < prev_entry_data['ma_slow'] and last_entry_data['ma_fast'] > last_entry_data['ma_slow']:
            if last_confirm_data['ma_fast'] > last_confirm_data['ma_slow']:
                signal = 'BUY'
        elif prev_entry_data['ma_fast'] > prev_entry_data['ma_slow'] and last_entry_data['ma_fast'] < last_entry_data['ma_slow']:
            if last_confirm_data['ma_fast'] < last_confirm_data['ma_slow']:
                signal = 'SELL'

        if not signal:
            return None

        # Calculate alignment and opposition strength
        sentiment_score = btc_sentiment_score if self.symbol == "BTCUSD" else xau_sentiment_score
        impact_weight = btc_impact_weight if self.symbol == "BTCUSD" else xau_impact_weight
        
        if signal == "BUY":
            alignment_score = sentiment_score
        else:
            alignment_score = -sentiment_score
            
        opposition_strength = abs(alignment_score) * impact_weight

        spread = self.get_spread()
        hour_of_day = last_entry_data['time'].hour
        day_of_week = last_entry_data['time'].weekday()
        entry_price = last_entry_data['close']
        atr_at_entry = last_entry_data['atr']
        atr_multiplier = params['atr_multiplier']

        sl = (entry_price - (atr_at_entry * atr_multiplier)) if signal == 'BUY' else (entry_price + (atr_at_entry * atr_multiplier))
        tp = (entry_price + (atr_at_entry * ATR_MULT_TP_MAX)) if signal == 'BUY' else (entry_price - (atr_at_entry * ATR_MULT_TP_MAX))

        candidate_trade = TradeRecord(
            timestamp=str(last_entry_data['time']),
            signal=signal,
            entry_price=entry_price,
            stop_loss=sl,
            take_profit=tp,
            lot_size=0.0,
            ma_fast=last_entry_data['ma_fast'],
            ma_slow=last_entry_data['ma_slow'],
            rsi=last_entry_data['rsi'],
            atr=atr_at_entry,
            volatility=atr_at_entry,
            spread=spread,
            hour_of_day=hour_of_day,
            day_of_week=day_of_week,
        )

        features = self.ai_engine.extract_features(candidate_trade)
        try:
            features_scaled = self.ai_engine.scaler.transform(features)
        except Exception:
            logger.warning("Scaler not fitted yet; skipping scaling")
            features_scaled = features

        if self.ai_engine.model is None:
            conf = 1.0
        else:
            proba = self.ai_engine.model.predict_proba(features_scaled)[0][1]
            conf = float(proba)

        logger.info(f"Signal: {signal}, AI confidence: {conf:.2%}")

        if conf < PERFORMANCE_THRESHOLD:
            logger.info("AI confidence below threshold, skipping trade")
            return None

        # Evaluate Geopolitical Veto & Sizing logic
        news_multiplier = 1.0
        if alignment_score < 0:  # News opposes trade direction
            # If opposition is strong and AI trade confidence is low, block the trade (veto)
            if opposition_strength > 0.7 and conf < 0.75:
                logger.info(f"🚫 Geopolitical Veto blocked {signal} entry: Opposition strength={opposition_strength:.2f} exceeds AI confidence={conf:.2f}")
                return None
            else:
                # Otherwise trade is allowed but lot size scaled down (min 0.2)
                news_multiplier = max(0.2, 1.0 - (opposition_strength * 0.8))
                logger.info(f"📰 News opposition detected. Scaling down trade size by {news_multiplier:.2f}x. Opposition={opposition_strength:.2f}, AI confidence={conf:.2f}")
        elif alignment_score > 0:  # News aligns with trade direction
            # Scale up lot size (max 1.5)
            news_multiplier = min(1.5, 1.0 + (alignment_score * impact_weight * 0.5))
            logger.info(f"📰 News direction aligns. Scaling up trade size by {news_multiplier:.2f}x. Alignment={alignment_score:.2f}")

        candidate_trade.lot_size = self.calculate_dynamic_lot_size(
            candidate_trade.stop_loss,
            candidate_trade.entry_price,
            confidence=conf,
            news_multiplier=news_multiplier
        )
        risk = abs(candidate_trade.entry_price - candidate_trade.stop_loss)
        reward = abs(candidate_trade.take_profit - candidate_trade.entry_price)
        if risk == 0 or reward / risk < 1.5:
            logger.info(f"Skipped trade due to low reward-to-risk ratio: {reward/risk:.2f}")
            return None
        min_price_dist = candidate_trade.entry_price * 0.001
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
        return candidate_trade
    
    def calculate_indicators_live(self, df, params):
        df['ma_fast'] = df['close'].rolling(window=params['ma_fast']).mean()
        df['ma_slow'] = df['close'].rolling(window=params['ma_slow']).mean()
        df['rsi'] = self.calculate_rsi(df['close'], params['rsi_period'])
        df['atr'] = self.calculate_atr(df.copy(), params['rsi_period'])
        return df

    def place_trade(self, trade: TradeRecord):
        logger.info(f"Placing trade {trade.signal} at price {trade.entry_price} with lot size {trade.lot_size}")
        if trade.signal == 'BUY':
            order_type = mt5.ORDER_TYPE_BUY
            price = mt5.symbol_info_tick(self.SYMBOL).ask
        elif trade.signal == 'SELL':
            order_type = mt5.ORDER_TYPE_SELL
            price = mt5.symbol_info_tick(self.SYMBOL).bid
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
            return True
        else:
            logger.error(f"Failed to place trade: {result.retcode} {result.comment}")
            return False

    def manage_trades(self):
        positions = mt5.positions_get(symbol=self.SYMBOL)
        if not positions:
            logger.info("No open trades to manage.")
            return
        for pos in positions:
            tick = mt5.symbol_info_tick(self.SYMBOL)
            current_price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask
            unrealized_move = (current_price - pos.price_open) if pos.type == mt5.ORDER_TYPE_BUY else (pos.price_open - current_price)
            atr = self.get_latest_atr()
            if atr is None:
                continue
            breakeven_trigger = ATR_MULT_BREAK_EVEN * atr
            trailing_trigger = ATR_MULT_TRAIL * atr
            current_sl = pos.sl if pos.sl > 0 else None
            if unrealized_move > breakeven_trigger:
                new_sl = pos.price_open
                if current_sl is None or (pos.type == mt5.ORDER_TYPE_BUY and new_sl > current_sl) or (pos.type == mt5.ORDER_TYPE_SELL and new_sl < current_sl):
                    self.modify_trade_sl(pos.ticket, new_sl)
                    logger.info(f"Moved SL to break-even for ticket {pos.ticket}")
            if unrealized_move > trailing_trigger:
                if pos.type == mt5.ORDER_TYPE_BUY:
                    new_sl = current_price - (ATR_MULT_TRAIL * atr)
                    if current_sl is None or new_sl > current_sl:
                        self.modify_trade_sl(pos.ticket, new_sl)
                        logger.info(f"Trailing SL updated for ticket {pos.ticket}")
                else:
                    new_sl = current_price + (ATR_MULT_TRAIL * atr)
                    if current_sl is None or new_sl < current_sl:
                        self.modify_trade_sl(pos.ticket, new_sl)
                        logger.info(f"Trailing SL updated for ticket {pos.ticket}")

    def modify_trade_sl(self, ticket, new_sl):
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": round(new_sl, 5),
            "tp": 0.0,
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

    def run_iteration(self):
        logger.info(f"🔄 Starting trading iteration for symbol {self.SYMBOL}...")
        
        # Update geopolitical news sentiment (run only if file is older than 15 minutes)
        try:
            import importlib.util as _ilu
            _agent_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       'agents', 'news_sentiment_agent.py')
            _results_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         'results', 'news_sentiment.json')
            
            should_update = True
            if os.path.exists(_results_path):
                file_age = time.time() - os.path.getmtime(_results_path)
                if file_age < 900:  # 15 minutes cache
                    should_update = False
            
            if should_update:
                _spec = _ilu.spec_from_file_location("news_sentiment_agent", _agent_path)
                _mod  = _ilu.module_from_spec(_spec)
                _spec.loader.exec_module(_mod)
                agent = _mod.NewsSentimentAgent()
                agent.run_update()
            else:
                logger.info("📰 Geopolitical news sentiment is fresh (updated < 15 min ago). Skipping Groq API request to save tokens.")
        except Exception as e:
            logger.warning(f"Failed to run automated NewsSentimentAgent update: {e}")
            
        if not self.connect_mt5():
            return
        self.manage_trades()
        self.check_open_trades()
        positions = mt5.positions_get(symbol=self.SYMBOL)
        num_positions = len(positions) if positions else 0
        if num_positions >= MAX_OPEN_TRADES:
            logger.info(f"Max open trades ({MAX_OPEN_TRADES}) reached for {self.SYMBOL}")
            return
        trade = self.generate_signal_with_ai()
        if trade is None:
            logger.info("No trading signal generated")
            return
        if self.place_trade(trade):
            self.json_mgr.update_account_data_from_trade(trade)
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
                logger.info("⏲ Waiting 45 seconds before next iteration")
                time.sleep(45)
        except KeyboardInterrupt:
            logger.info("🛑 Stopping bot...")
        finally:
            mt5.shutdown()
            logger.info("👋 Bot stopped. MT5 connection closed.")

    def show_performance_stats(self):
        logger.info("=" * 60)
        logger.info(f"📊 PERFORMANCE STATISTICS for {self.SYMBOL}")
        logger.info("=" * 60)
        account_data = self.json_mgr.load_account_data()
        total_trades = account_data.get("total_trades", 0)
        winning_trades = account_data.get("winning_trades", 0)
        losing_trades = account_data.get("losing_trades", 0)
        total_profit = account_data.get("total_profit", 0.0)
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        logger.info(f"Total Trades: {total_trades}")
        logger.info(f"Winning Trades: {winning_trades}")
        logger.info(f"Losing Trades: {losing_trades}")
        logger.info(f"Win Rate: {win_rate:.2f}%")
        logger.info(f"Total Profit: {total_profit:.2f} USD")
        if self.ai_engine:
            logger.info(f"AI Confidence: {self.ai_engine.ai_confidence:.2%}")
        logger.info("=" * 60)

def main():
    print("\n" + "=" * 50)
    print("🤖 AI-POWERED MT5 TRADING BOT")
    print("=" * 50)
    print("Select symbol to trade:")
    for idx, sym in enumerate(SYMBOLS, 1):
        print(f"{idx}. {sym}")
    sym_choice = input(f"Enter choice (1-{len(SYMBOLS)}): ").strip()
    try:
        sym_choice_idx = int(sym_choice) - 1
        if sym_choice_idx not in range(len(SYMBOLS)):
            raise ValueError
    except ValueError:
        print("Invalid choice, exiting.")
        return
    symbol = SYMBOLS[sym_choice_idx]
    bot = SmartTradingBot(symbol)
    while True:
        print("\n" + "=" * 50)
        print(f"Bot running for: {symbol}")
        print("1. Single Run Test")
        print("2. Continuous Trading")
        print("3. Train AI Model")
        print("4. Show Performance Stats")
        print("5. Initialize AI Learning")
        print("6. Exit")
        print("7. Import Trades From MT5 (Profitable or Losing)")
        print("8. Delete Historical Trades")
        print("=" * 50)
        choice = input("\nChoose option (1-8): ").strip()
        if choice == '1':
            bot.run_iteration()
        elif choice == '2':
            bot.run_continuous()
        elif choice == '3':
            if bot.ai_engine:
                bot.ai_engine.train_model()
        elif choice == '4':
            bot.show_performance_stats()
        elif choice == '5':
            bot.initialize_ai_learning()
        elif choice == '6':
            mt5.shutdown()
            break
        elif choice == '7':
            print("Import options:")
            print("1 - Import only profitable trades")
            print("2 - Import only bottom 20% losing trades")
            opt = input("Enter option (1 or 2): ").strip()
            if opt == '1':
                logger.info("Importing profitable trades only...")
                bot.fetch_profitable_trades(past_days=730)
                bot.initialize_ai_learning()
                bot.show_performance_stats()
            elif opt == '2':
                logger.info("Importing bottom 20% losing trades...")
                bot.fetch_worst_losing_trades(past_days=730, losing_percent=20)
                bot.initialize_ai_learning()
                bot.show_performance_stats()
            else:
                print("Invalid option.")
        elif choice == '8':
            print("Delete options:")
            print("1. Delete all trades")
            print("2. Delete trades by date range (YYYY-MM-DD)")
            opt = input("Choose option (1-2): ").strip()
            if opt == '1':
                deleted = bot.db.delete_all_trades()
                bot.json_mgr.reset_account_stats()
                print(f"Deleted all {deleted} trades. Account stats reset.")
            elif opt == '2':
                start_date = input("Enter start date (YYYY-MM-DD): ").strip()
                end_date = input("Enter end date (YYYY-MM-DD): ").strip()
                start_iso = f"{start_date}T00:00:00"
                end_iso = f"{end_date}T23:59:59"
                deleted = bot.db.delete_trades_in_range(start_iso, end_iso)
                bot.json_mgr.reset_account_stats()
                print(f"Deleted {deleted} trades from {start_date} to {end_date}. Account stats reset.")
            else:
                print("Invalid deletion option.")
        else:
            print("❌ Invalid choice. Please select 1-8.")

if __name__ == "__main__":
    main()