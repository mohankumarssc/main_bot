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

# backtest_for_ai_REPLICATED.py
import os
import glob
import time
import pandas as pd
import numpy as np
from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple

try:
    from ta.volatility import BollingerBands
    from ta.trend import ADXIndicator
except ImportError:
    print("Please install the 'ta' library by running: pip install ta")
    exit()

# =============================================================================
# CONFIG: 2-Year Backtest for AI Training
# =============================================================================
DATA_DIR = r"PATHS["historical_data"]"
OUTPUT_DIR = r"C:\Users\sanaskri\Desktop\main_bot\Backtest data for AI"
SYMBOLS = ["XAUUSD", "BTCUSD"]
BASE_TF = "m1"
DATE_START = pd.Timestamp("2023-08-20")
DATE_END   = pd.Timestamp("2025-08-20")

CHAMPION_PARAMS = {
    "XAUUSD": {
        "strategy_type": "ADAPTIVE_REGIME", "regime_tf": "m15",
        "params": {
            "adx_period": 14, "adx_trend_threshold": 25, "adx_range_threshold": 20,
            "tf_ma_fast": 5, "tf_ma_slow": 20, "tf_ema_pullback": 8, "tf_rsi_thr": 45,
            "mr_bb_period": 20, "mr_bb_std_dev": 2.5, "mr_rsi_oversold": 30, "mr_rsi_overbought": 70,
            "atr_trail": 2.0
        }
    },
    "BTCUSD": {
        "strategy_type": "TREND_DXY", "confirm_tf": ["m5", "m15"],
        "params": {
            "ma_fast": 5, "ma_slow": 15, "ema_pullback": 8, "rsi_thr": 45,
            "atr_trail": 2.0, "dxy_ema_period": 20
        }
    }
}

# =============================================================================
# IO & DATA LOADING (Copied from working optimizer)
# =============================================================================
def find_file(symbol: str, tf: str) -> str | None:
    """Search DATA_DIR for a CSV matching symbol and timeframe.
    
    Expected filename format: {symbol}-{timeframe}-{ask|bid}-{date-range}.csv
    Examples: btcusd-m1-ask-2023-08-20-2025-08-20.csv
              dollaridxusd-h1-bid-2023-08-20-2025-08-20.csv
    """
    sym_lower = symbol.lower()
    tf_lower = tf.lower()
    
    # Map common DXY aliases to actual filename prefix
    dxy_aliases = {"dxy", "dollaridxusd"}
    if sym_lower in dxy_aliases:
        sym_lower = "dollaridxusd"
    
    for filepath in glob.glob(os.path.join(DATA_DIR, "*.csv")):
        filename_lower = os.path.basename(filepath).lower()
        parts = filename_lower.split('-')
        if len(parts) >= 2:
            file_symbol, file_tf = parts[0].strip(), parts[1].strip()
            if file_symbol == sym_lower and file_tf == tf_lower:
                return filepath
    print(f"Warning: Could not find a matching file for {symbol} on timeframe {tf}")
    return None

def load_csv_guess_timestamp(path: str) -> pd.DataFrame:
    df = pd.read_csv(path); cols = {c.lower(): c for c in df.columns}
    tcol = cols.get("timestamp") or cols.get("time") or cols.get("datetime") or df.columns[0]; s = df[tcol]
    if np.issubdtype(s.dtype, np.number): ts = pd.to_datetime(s, unit='s' if s.mean() < 1e12 else 'ms', errors="coerce")
    else: ts = pd.to_datetime(s, errors="coerce")
    def pick_col(names: List[str]):
        for name in names:
            if name in cols: return df[cols[name]].astype(float)
            if name.upper() in df.columns: return df[name.upper()].astype(float)
        if "volume" in names: return 0.0
        raise ValueError(f"Could not find a required price column in {path}")
    return pd.DataFrame({"timestamp": ts, "open": pick_col(["open"]), "high": pick_col(["high"]), "low": pick_col(["low"]), "close": pick_col(["close", "bid", "ask", "price"]), "volume": pick_col(["volume"])}).dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)

def resample_to_tf(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    tf_map = {"m1":"1min", "m5":"5min", "m15":"15min", "m30":"30min"}
    rule = tf_map[tf]
    return (df.set_index("timestamp").resample(rule).agg({"open":"first", "high":"max", "low":"min", "close":"last", "volume":"sum"}).dropna().reset_index())

def load_data_for_symbol(symbol: str, want_tfs: List[str]) -> Dict[str, pd.DataFrame]:
    data: Dict[str, pd.DataFrame] = {}
    for tf in want_tfs:
        fp = find_file(symbol, tf)
        if fp: data[tf] = load_csv_guess_timestamp(fp)
    if not data: raise FileNotFoundError(f"No data files found for {symbol}")
    base_tf_key = next((b for b in ["m1","m5","m15"] if b in data), None)
    if base_tf_key is None: raise FileNotFoundError(f"No base TF for {symbol}")
    base_df = data[base_tf_key]
    for tf in want_tfs:
        if tf not in data: data[tf] = resample_to_tf(base_df, tf)
    for tf in want_tfs:
        d = data[tf]
        data[tf] = d[(d["timestamp"]>=DATE_START) & (d["timestamp"]<=DATE_END)].reset_index(drop=True)
    return data

# =============================================================================
# INDICATORS & UTILS (Copied from working optimizer)
# =============================================================================
def ema(s: pd.Series, n: int) -> pd.Series: return s.ewm(span=n, adjust=False).mean()
def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff(); up = d.clip(lower=0).rolling(n).mean(); dn = (-d.clip(upper=0)).rolling(n).mean()
    rs = up / dn.replace(0, np.nan); return (100 - (100/(1+rs))).fillna(50)
def atr_series(close: pd.Series, high: pd.Series, low: pd.Series, n:int=14) -> pd.Series:
    prev = close.shift(1); a = high - low; b = abs(high - prev); c = abs(low - prev)
    tr = pd.concat([a,b,c], axis=1).max(axis=1); return tr.ewm(alpha=1/n, adjust=False).mean().bfill()
def asof_join(lower: pd.DataFrame, higher: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    return pd.merge_asof(lower.sort_values("timestamp"), higher.sort_values("timestamp")[["timestamp"]+cols], on="timestamp", direction="backward")

# =============================================================================
# STRATEGIES (Copied from working optimizer)
# =============================================================================
def build_m1_pullback_loose(m1: pd.DataFrame, ema_pb:int, rsi_thr:int) -> pd.DataFrame:
    b = m1.copy(); b["ema_pb"] = ema(b["close"], ema_pb); b["rsi"] = rsi(b["close"], 14)
    tol = b["close"].rolling(50).std().fillna(0) * 0.05
    b["sig"] = 0
    b.loc[(b["close"] > b["ema_pb"] - tol) & (b["rsi"] >= rsi_thr), "sig"] = 1
    b.loc[(b["close"] < b["ema_pb"] + tol) & (b["rsi"] <= (100 - rsi_thr)), "sig"] = -1
    return b[["timestamp", "sig"]]

def build_mean_reversion_signal(df: pd.DataFrame, bb_period:int, bb_std_dev:float, rsi_oversold:int, rsi_overbought:int) -> pd.DataFrame:
    b = df.copy(); bb = BollingerBands(close=b["close"], window=bb_period, window_dev=bb_std_dev)
    b["bb_low"] = bb.bollinger_lband(); b["bb_high"] = bb.bollinger_hband()
    b["rsi"] = rsi(b["close"], 14)
    b["sig"] = 0
    b.loc[(b["close"] < b["bb_low"]) & (b["rsi"] < rsi_oversold), "sig"] = 1
    b.loc[(b["close"] > b["bb_high"]) & (b["rsi"] > rsi_overbought), "sig"] = -1
    return b[["timestamp", "sig"]]

def build_tf_direction_cached(df: pd.DataFrame, ma_fast:int, ma_slow:int) -> pd.DataFrame:
    h = df.copy(); h["ema_f"] = ema(h["close"], ma_fast); h["ema_s"] = ema(h["close"], ma_slow)
    gap = h["ema_f"] - h["ema_s"]; thr = (h["close"].rolling(50).std().fillna(0)) * 0.02
    h["dir"] = 0; h.loc[gap > thr, "dir"] = 1; h.loc[gap < -thr, "dir"] = -1
    return h[["timestamp","dir"]]

def build_trend_signal(data: Dict[str,pd.DataFrame], pre_dir: Dict, chain: List[str], ma_fast:int, ma_slow:int, ema_pb:int, rsi_thr:int) -> pd.DataFrame:
    m1 = data[chain[0]]; sig = build_m1_pullback_loose(m1, ema_pb, rsi_thr)
    conf = sig.copy(); dirs_map = pre_dir.get((ma_fast, ma_slow))
    if not dirs_map: return pd.DataFrame()
    for tf in chain[1:]:
        tf_dir = dirs_map.get(tf)
        if tf_dir is None: continue
        conf = asof_join(conf, tf_dir, ["dir"])
        if "dir" not in conf.columns or conf.empty: break
        conf = conf[(conf["sig"] != 0) & ((conf["dir"] == 0) | (np.sign(conf["sig"]) == np.sign(conf["dir"])))].copy()
        if conf.empty: break
    return conf[["timestamp", "sig"]]

# =============================================================================
# PROVEN BACKTESTING ENGINE (Copied from working optimizer)
# =============================================================================
@dataclass
class Trade:
    entry_time: pd.Timestamp; exit_time: pd.Timestamp; side: int
    entry: float; exit: float; pnl: float
    position_size: float = 0.0; equity_after_trade: float = 0.0

def run_backtest(m1_data: pd.DataFrame, signals: pd.DataFrame, atr_trail: float) -> Tuple[List[Trade], dict]:
    account_equity = 1000.0; risk_per_trade_percent = 2.0; equity_curve = [account_equity]
    trades: List[Trade] = []
    if signals is None or signals.empty or m1_data is None or m1_data.empty: return trades, {}
    df = m1_data.copy()
    if "atr" not in df.columns: df["atr"] = atr_series(df["close"], df["high"], df["low"], 14)
    m = asof_join(df, signals, ["sig"]); m["sig"] = m["sig"].fillna(0).astype(int)
    m["new_sig"] = (m["sig"] != m["sig"].shift(1)) & (m["sig"] != 0)
    in_pos=False; side=0; entry=0.0; stop=0.0; entry_time=None; position_size=0.0
    for i in range(len(df) - 1):
        row, nxt = df.iloc[i], df.iloc[i+1]
        if not in_pos and bool(m.iloc[i]["new_sig"]):
            side = int(m.iloc[i]["sig"]); entry = float(nxt["open"]); entry_time = nxt["timestamp"]
            a = float(row["atr"]) if pd.notna(row["atr"]) else float(nxt["atr"])
            initial_stop = entry - atr_trail * a if side > 0 else entry + atr_trail * a
            risk_per_unit = abs(entry - initial_stop)
            if risk_per_unit == 0: continue
            risk_amount_usd = account_equity * (risk_per_trade_percent / 100.0)
            position_size = risk_amount_usd / risk_per_unit
            stop = initial_stop; in_pos = True; continue
        if in_pos:
            a = float(row["atr"]); exit_px = 0.0
            if side > 0:
                stop = max(stop, float(row["close"]) - atr_trail * a)
                if float(nxt["open"]) <= stop: exit_px = stop
            else:
                stop = min(stop, float(row["close"]) + atr_trail * a)
                if float(nxt["open"]) >= stop: exit_px = stop
            if exit_px > 0:
                pnl_points = exit_px - entry if side > 0 else entry - exit_px
                pnl_usd = pnl_points * position_size; account_equity += pnl_usd; equity_curve.append(account_equity)
                trades.append(Trade(entry_time, nxt["timestamp"], side, entry, exit_px, pnl_usd, position_size, account_equity))
                in_pos=False
    if not trades: return [], {}
    equity_s = pd.Series(equity_curve)
    total_profit_pct = ((equity_s.iloc[-1] / equity_s.iloc[0]) - 1) * 100
    peak = equity_s.expanding(min_periods=1).max(); drawdown = (equity_s - peak) / peak
    max_drawdown_pct = drawdown.min() * 100
    pnls = np.array([t.pnl for t in trades]); wins = pnls[pnls > 0]; losses = pnls[pnls <= 0]
    win_rate = len(wins) / len(trades) * 100
    profit_factor = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else 0.0
    k = {'total_profit_pct': total_profit_pct, 'total_trades': len(trades), 'win_rate': win_rate, 'profit_factor': profit_factor, 'max_drawdown_pct': max_drawdown_pct, 'avg_trade_usd': pnls.mean()}
    return trades, k

# =============================================================================
# MAIN EXECUTION
# =============================================================================
def run_long_term_backtest(symbol: str):
    print(f"--- Running 2-Year Backtest for {symbol} to generate AI training data ---")
    config = CHAMPION_PARAMS[symbol]; params = config['params']
    tfs_needed = [BASE_TF] + config.get('confirm_tf', []) + [config.get('regime_tf', '')]
    tfs_needed = list(set(filter(None, tfs_needed)))
    data = load_data_for_symbol(symbol, tfs_needed)
    m1_df = data[BASE_TF]
    final_signals = pd.DataFrame()

    if config['strategy_type'] == 'ADAPTIVE_REGIME':
        regime_df = data[config['regime_tf']]
        adx_indicator = ADXIndicator(high=regime_df['high'], low=regime_df['low'], close=regime_df['close'], window=params['adx_period'])
        regime_df['adx'] = adx_indicator.adx()
        trend_signals = build_m1_pullback_loose(m1_df, params['tf_ema_pullback'], params['tf_rsi_thr'])
        reversion_signals = build_mean_reversion_signal(m1_df, params['mr_bb_period'], params['mr_bb_std_dev'], params['mr_rsi_oversold'], params['mr_rsi_overbought'])
        m1_with_regime = asof_join(m1_df, regime_df, ['adx'])
        trending_trades = pd.merge(trend_signals, m1_with_regime[m1_with_regime['adx'] > params['adx_trend_threshold']][['timestamp']], on='timestamp')
        ranging_trades = pd.merge(reversion_signals, m1_with_regime[m1_with_regime['adx'] < params['adx_range_threshold']][['timestamp']], on='timestamp')
        final_signals = pd.concat([trending_trades, ranging_trades]).drop_duplicates(subset=['timestamp']).sort_values('timestamp')

    elif config['strategy_type'] == 'TREND_DXY':
        dxy_data = load_data_for_symbol("DXY", [BASE_TF])
        if BASE_TF not in dxy_data or dxy_data[BASE_TF].empty: raise FileNotFoundError("DXY M1 data is missing.")
        dxy_df = dxy_data[BASE_TF]
        dxy_df['dxy_trend'] = np.sign(dxy_df['close'] - ema(dxy_df['close'], params["dxy_ema_period"]))
        pre_dir: Dict[Tuple[int,int], Dict[str,pd.DataFrame]] = {}
        ma_f, ma_s = params['ma_fast'], params['ma_slow']
        dirs = {}
        for tf in config['confirm_tf']: dirs[tf] = build_tf_direction_cached(data[tf], ma_f, ma_s)
        pre_dir[(ma_f, ma_s)] = dirs
        base_signals = build_trend_signal(data, pre_dir, [BASE_TF] + config['confirm_tf'], ma_f, ma_s, params["ema_pullback"], params["rsi_thr"])
        if not base_signals.empty:
            confirmed_signals = asof_join(base_signals, dxy_df, ["dxy_trend"])
            final_signals = confirmed_signals[np.sign(confirmed_signals["sig"]) != np.sign(confirmed_signals["dxy_trend"])]

    trades, k = run_backtest(m1_df, final_signals, params["atr_trail"])
    
    trades_df = pd.DataFrame([asdict(t) for t in trades])
    output_path = os.path.join(OUTPUT_DIR, f"{symbol}_2_year_training_trades.csv")
    trades_df.to_csv(output_path, index=False)
    
    print(f"\nBacktest Complete for {symbol}. Results:\n{k}")
    print(f"Saved {len(trades_df)} trades to {output_path}")

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for sym in SYMBOLS:
        run_long_term_backtest(sym)

if __name__ == "__main__":
    main()