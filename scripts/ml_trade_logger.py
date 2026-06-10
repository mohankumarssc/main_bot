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

import pandas as pd
import numpy as np
import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime
import joblib
import lightgbm as lgb
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score, confusion_matrix
from imblearn.over_sampling import SMOTE
import pandas_ta as ta
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

###############################
# 1. PARAMETERS & FILE PATHS
###############################
BTC_PARAMS = dict(
    ma_fast=8, ma_slow=25, ema_pullback=15, rsi_thr=43,
    atr_trail=2.5, adx_period=14, adx_trend_threshold=24
)
XAU_PARAMS = dict(
    ma_fast=8, ma_slow=20, bb_period=20, bb_std=1.8,
    rsi_oversold=35, rsi_overbought=65, atr_trail=2.5,
    adx_period=14, adx_range_threshold=22
)
DB_PATH = "trades_ai.db"
MODEL_PATH = "ai_strategy_model.joblib"
BTC_DATA_PATH = os.path.join(PATHS["historical_data"], "btcusd-m15-ask-2023-08-20-2025-08-20.csv")
XAU_DATA_PATH = os.path.join(PATHS["historical_data"], "xauusd-m15-ask-2023-08-20-2025-08-20.csv")
MIN_TRADE_LEN = 100

###############################
# 2. TRADE RECORD STRUCTURE
###############################
@dataclass
class TradeRecord:
    timestamp: str; symbol: str; side: int; entry: float; exit: float; pnl: float; regime: str
    ma_fast: float; ma_slow: float; ema_pullback: float; rsi: float; bb_period: float
    bb_std: float; adx: float; adx_trend: float; adx_range: float; atr: float; spread: float
    commission: float; slippage: float; trade_duration: int; win: int
    rsi_change: float; adx_slope: float; atr_norm: float; returns_1: float; vol_quartile: int
    # NEW: More features for better prediction
    distance_to_ma: float; rsi_divergence: float; volume_surge: float


###############################
# 3. DATABASE FUNCTIONS
###############################
def create_traderecord_table(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("DROP TABLE IF EXISTS trade_records")
    c.execute("""
        CREATE TABLE trade_records (
            timestamp TEXT, symbol TEXT, side INTEGER, entry REAL, exit REAL,
            pnl REAL, regime TEXT, ma_fast REAL, ma_slow REAL,
            ema_pullback REAL, rsi REAL, bb_period REAL, bb_std REAL,
            adx REAL, adx_trend REAL, adx_range REAL, atr REAL,
            spread REAL, commission REAL, slippage REAL,
            trade_duration INTEGER, win INTEGER,
            rsi_change REAL, adx_slope REAL, atr_norm REAL,
            returns_1 REAL, vol_quartile INTEGER,
            distance_to_ma REAL, rsi_divergence REAL, volume_surge REAL
        )
    """)
    conn.commit()
    conn.close()

def insert_traderecord(record: TradeRecord, db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""INSERT INTO trade_records VALUES 
        (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", 
        tuple(asdict(record).values()))
    conn.commit()
    conn.close()

###############################
# 4. IMPROVED REALISTIC BACKTEST
###############################
def generate_realistic_training_data(symbol, params, data_path, db_path=DB_PATH):
    logging.info(f"🔄 Generating realistic training data for {symbol}...")
    try:
        df = pd.read_csv(data_path)
        if 'time' in df.columns:
            df['time'] = pd.to_datetime(df['time'], unit='s')
        else:
            df['time'] = pd.to_datetime(df.index, unit='s')
    except Exception as e:
        logging.error(f"Could not read data file {data_path}. Error: {e}")
        return

    # Calculate strategy indicators
    if symbol == "BTCUSD":
        df.ta.ema(length=params['ma_fast'], append=True)
        df.ta.ema(length=params['ma_slow'], append=True)
        df.ta.ema(length=params['ema_pullback'], append=True)
        df.ta.rsi(length=14, append=True)
        df.ta.adx(length=params['adx_period'], append=True)
        df.ta.atr(length=14, append=True)
    elif symbol == "XAUUSD":
        df.ta.bbands(length=params['bb_period'], std=params['bb_std'], append=True)
        df.ta.rsi(length=14, append=True)
        df.ta.adx(length=params['adx_period'], append=True)
        df.ta.atr(length=14, append=True)

    # Enhanced features
    df['rsi_change'] = df['RSI_14'].diff()
    df['adx_slope'] = df[f"ADX_{params['adx_period']}"].diff()
    df['atr_norm'] = df['ATRr_14'] / df['close']
    df['returns_1'] = df['close'].pct_change()
    df['vol_quartile'] = pd.qcut(df['ATRr_14'], 4, labels=False, duplicates='drop')
    
    # NEW: More predictive features
    df['volume_surge'] = df['tick_volume'] / df['tick_volume'].rolling(20).mean()
    df['rsi_divergence'] = (df['RSI_14'] - 50).abs()

    df.dropna(inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    trade_count = 0
    win_count = 0
    
    for i in range(50, len(df) - 30):  # Extended lookback and forward window
        current = df.iloc[i]
        prev = df.iloc[i-1]
        signal = 0
        
        # Strategy Logic with stricter filters
        if symbol == "BTCUSD":
            buy_signal = (prev[f"EMA_{params['ma_fast']}"] < prev[f"EMA_{params['ma_slow']}"] and 
                         current[f"EMA_{params['ma_fast']}"] > current[f"EMA_{params['ma_slow']}"])
            sell_signal = (prev[f"EMA_{params['ma_fast']}"] > prev[f"EMA_{params['ma_slow']}"] and 
                          current[f"EMA_{params['ma_fast']}"] < current[f"EMA_{params['ma_slow']}"])
            
            # STRICTER CONDITIONS FOR BETTER QUALITY TRADES
            if (buy_signal and 
                current['RSI_14'] > params['rsi_thr'] and 
                current['RSI_14'] < 70 and  # Not overbought
                current[f"ADX_{params['adx_period']}"] > params['adx_trend_threshold'] and
                current['volume_surge'] > 1.2):  # Volume confirmation
                signal = 1
            elif (sell_signal and 
                  current['RSI_14'] < (100 - params['rsi_thr']) and 
                  current['RSI_14'] > 30 and  # Not oversold
                  current[f"ADX_{params['adx_period']}"] > params['adx_trend_threshold'] and
                  current['volume_surge'] > 1.2):
                signal = -1
                
        elif symbol == "XAUUSD":
            is_ranging = current[f"ADX_{params['adx_period']}"] < params['adx_range_threshold']
            if (is_ranging and 
                current['close'] < current[f"BBL_{params['bb_period']}_{params['bb_std']}"] and 
                current['RSI_14'] < params['rsi_oversold'] and
                current['volume_surge'] > 1.1):
                signal = 1
            elif (is_ranging and 
                  current['close'] > current[f"BBU_{params['bb_period']}_{params['bb_std']}"] and 
                  current['RSI_14'] > params['rsi_overbought'] and
                  current['volume_surge'] > 1.1):
                signal = -1

        if signal != 0:
            entry_price = current['close']
            atr = current['ATRr_14']
            
            # ✅ REALISTIC COSTS (MUCH LOWER!)
            if symbol == "BTCUSD":
                spread = np.random.uniform(8, 15)  # $8-15 spread
                commission = entry_price * 0.0002  # 0.02% commission
                slippage = np.random.uniform(2, 5)  # $2-5 slippage
            else:  # XAUUSD
                spread = np.random.uniform(0.2, 0.4)  # $0.20-0.40 spread
                commission = entry_price * 0.0001  # 0.01% commission
                slippage = np.random.uniform(0.1, 0.3)  # $0.10-0.30 slippage
            
            # Dynamic SL/TP based on volatility
            sl_mult = params['atr_trail']
            tp_mult = sl_mult * 2.5  # 2.5:1 reward-to-risk
            
            stop_loss_price = (entry_price - (atr * sl_mult) if signal == 1 
                              else entry_price + (atr * sl_mult))
            take_profit_price = (entry_price + (atr * tp_mult) if signal == 1 
                                else entry_price - (atr * tp_mult))
            
            exit_price = None
            exit_idx = i
            
            # Extended exit window (up to 30 bars = 7.5 hours on M15)
            for j in range(1, 31):
                if i + j >= len(df):
                    break
                future_bar = df.iloc[i+j]
                
                if signal == 1:
                    if future_bar['low'] <= stop_loss_price:
                        exit_price = stop_loss_price
                        exit_idx = i + j
                        break
                    if future_bar['high'] >= take_profit_price:
                        exit_price = take_profit_price
                        exit_idx = i + j
                        break
                elif signal == -1:
                    if future_bar['high'] >= stop_loss_price:
                        exit_price = stop_loss_price
                        exit_idx = i + j
                        break
                    if future_bar['low'] <= take_profit_price:
                        exit_price = take_profit_price
                        exit_idx = i + j
                        break
            
            # If no exit within 30 bars, exit at market
            if exit_price is None:
                exit_price = df.iloc[min(i+30, len(df)-1)]['close']
                exit_idx = min(i+30, len(df)-1)
            
            # Calculate PnL
            pnl = ((exit_price - entry_price) if signal == 1 
                   else (entry_price - exit_price))
            pnl -= (spread + commission + slippage)
            
            win = int(pnl > 0)
            if win:
                win_count += 1
            
            # Calculate distance to MA
            if symbol == "BTCUSD":
                distance_to_ma = abs(current['close'] - current[f"EMA_{params['ma_slow']}"]) / current['close']
            else:
                bb_mid = (current[f"BBL_{params['bb_period']}_{params['bb_std']}"] + 
                         current[f"BBU_{params['bb_period']}_{params['bb_std']}"]) / 2
                distance_to_ma = abs(current['close'] - bb_mid) / current['close']
            
            rec = TradeRecord(
                timestamp=str(current['time']), symbol=symbol, side=signal, 
                entry=entry_price, exit=exit_price, pnl=pnl,
                regime="trend" if symbol == "BTCUSD" else "range",
                ma_fast=current.get(f"EMA_{params['ma_fast']}", np.nan),
                ma_slow=current.get(f"EMA_{params['ma_slow']}", np.nan),
                ema_pullback=current.get(f"EMA_{params.get('ema_pullback',8)}", np.nan),
                rsi=current['RSI_14'],
                bb_period=params.get("bb_period", np.nan), 
                bb_std=params.get("bb_std", np.nan),
                adx=current[f"ADX_{params['adx_period']}"],
                adx_trend=params.get("adx_trend_threshold", np.nan),
                adx_range=params.get("adx_range_threshold", np.nan),
                atr=atr, spread=spread, commission=commission, slippage=slippage,
                trade_duration=exit_idx - i, win=win,
                rsi_change=current['rsi_change'], adx_slope=current['adx_slope'], 
                atr_norm=current['atr_norm'], returns_1=current['returns_1'], 
                vol_quartile=int(current['vol_quartile']),
                distance_to_ma=distance_to_ma,
                rsi_divergence=current['rsi_divergence'],
                volume_surge=current['volume_surge']
            )
            insert_traderecord(rec, db_path=db_path)
            trade_count += 1
    
    win_rate = (win_count / trade_count * 100) if trade_count > 0 else 0
    logging.info(f"✅ Generated {trade_count} {symbol} trades | Win Rate: {win_rate:.1f}%")


###############################
# 5. IMPROVED TRAINING WITH SMOTE
###############################
def load_traderecords(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    df = pd.read_sql("SELECT * FROM trade_records", conn)
    conn.close()
    return df

def train_ai_model(df):
    logging.info("🧠 Starting AI model training with SMOTE balancing...")
    
    features = [
        'side', 'ma_fast', 'ma_slow', 'ema_pullback', 'rsi',
        'bb_period', 'bb_std', 'adx', 'atr', 'trade_duration',
        'rsi_change', 'adx_slope', 'atr_norm', 'returns_1', 'vol_quartile',
        'distance_to_ma', 'rsi_divergence', 'volume_surge'
    ]
    target = 'win'
    
    df[features] = df[features].fillna(0)
    X = df[features]
    y = df[target]
    
    # Check class distribution
    logging.info(f"Original class distribution: {y.value_counts().to_dict()}")
    
    # Apply SMOTE to balance classes
    try:
        smote = SMOTE(random_state=42, k_neighbors=min(5, sum(y==1)-1))
        X_balanced, y_balanced = smote.fit_resample(X, y)
        logging.info(f"After SMOTE: {pd.Series(y_balanced).value_counts().to_dict()}")
    except Exception as e:
        logging.warning(f"SMOTE failed: {e}. Using original data.")
        X_balanced, y_balanced = X, y
    
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    aucs, accs, precisions, recalls = [], [], [], []
    best_model = None
    best_auc = 0
    
    params = {
        'objective': 'binary',
        'metric': 'binary_logloss',
        'n_estimators': 500,
        'learning_rate': 0.03,
        'num_leaves': 31,
        'max_depth': 6,
        'feature_fraction': 0.8,
        'bagging_fraction': 0.7,
        'bagging_freq': 5,
        'lambda_l1': 0.2,
        'lambda_l2': 0.5,
        'min_child_samples': 50,
        'verbose': -1,
        'n_jobs': -1,
        'seed': 42,
        'scale_pos_weight': 1.0  # Already balanced with SMOTE
    }
    
    for fold, (train_idx, test_idx) in enumerate(skf.split(X_balanced, y_balanced)):
        X_train = X_balanced.iloc[train_idx]
        X_test = X_balanced.iloc[test_idx]
        y_train = y_balanced.iloc[train_idx]
        y_test = y_balanced.iloc[test_idx]
        
        lgb_train = lgb.Dataset(X_train, y_train)
        lgb_eval = lgb.Dataset(X_test, y_test, reference=lgb_train)
        
        model = lgb.train(
            params, lgb_train, 
            num_boost_round=500,
            valid_sets=lgb_eval,
            callbacks=[lgb.early_stopping(stopping_rounds=50)]
        )
        
        y_pred_proba = model.predict(X_test, num_iteration=model.best_iteration)
        y_pred = (y_pred_proba > 0.5).astype(int)
        
        auc = roc_auc_score(y_test, y_pred_proba)
        acc = accuracy_score(y_test, y_pred)
        
        # Calculate precision and recall for class 1
        from sklearn.metrics import precision_score, recall_score
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec = recall_score(y_test, y_pred, zero_division=0)
        
        aucs.append(auc)
        accs.append(acc)
        precisions.append(prec)
        recalls.append(rec)
        
        if auc > best_auc:
            best_auc = auc
            best_model = model
        
        logging.info(f"Fold {fold+1} | AUC: {auc:.3f} | Acc: {acc:.3f} | Prec: {prec:.3f} | Rec: {rec:.3f}")
        logging.info("\n" + classification_report(y_test, y_pred, zero_division=0))
        
        importance = pd.Series(model.feature_importance(), index=features).sort_values(ascending=False)
        logging.info(f"Top 5 features:\n{importance.head(5)}\n")
    
    logging.info(f"📊 FINAL RESULTS:")
    logging.info(f"Mean AUC: {np.mean(aucs):.3f} | Mean Acc: {np.mean(accs):.3f}")
    logging.info(f"Mean Precision: {np.mean(precisions):.3f} | Mean Recall: {np.mean(recalls):.3f}")
    
    return best_model


###############################
# 6. MAIN WORKFLOW
###############################
if __name__ == "__main__":
    create_traderecord_table()
    generate_realistic_training_data("BTCUSD", BTC_PARAMS, BTC_DATA_PATH)
    generate_realistic_training_data("XAUUSD", XAU_PARAMS, XAU_DATA_PATH)
    
    df = load_traderecords()
    logging.info(f"📦 Loaded {len(df)} total trade records from database.")
    logging.info(f"Win rate: {df['win'].mean()*100:.1f}%")
    
    if len(df) >= MIN_TRADE_LEN:
        ai_model = train_ai_model(df)
        joblib.dump(ai_model, MODEL_PATH)
        logging.info(f"✅ Model trained and saved to '{MODEL_PATH}'")
    else:
        logging.error(f"❌ Not enough trades ({len(df)}/{MIN_TRADE_LEN})!")