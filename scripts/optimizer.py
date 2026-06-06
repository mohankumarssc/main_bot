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

# optimized_strategy_tester.py
"""
Focused strategy optimizer for BTC trend and XAU mean-reversion
with enhanced validation and robustness testing.
"""
import os
import glob
import time
import random
from dataclasses import dataclass
from itertools import product
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd

# Third-party indicators
try:
    from ta.volatility import BollingerBands
    from ta.trend import ADXIndicator
except ImportError:
    raise SystemExit("Please install the 'ta' library: pip install ta")

# ===========================
# CONFIGURATION
# ===========================
DATA_DIR = r"PATHS["historical_data"]"
OUTPUT_DIR = r"C:\Users\sanaskri\Desktop\main_bot\results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

SYMBOLS = ["BTCUSD", "XAUUSD"]
BASE_TF = "m1"
REGIME_TF = "m15"
DXY_SYMBOLS = ["DOLLARIDXUSD", "DXY", "dxy", "dollaridxusd"]

DATE_START = pd.Timestamp("2025-02-01")
DATE_END = pd.Timestamp("2025-07-01")

BTC_GRID = {
    "ma_fast": [5, 8, 12],
    "ma_slow": [25, 30, 35],
    "ema_pullback": [15, 17],
    "rsi_thr": [43, 45],
    "atr_trail": [2.5, 2.7, 3.0],
    # ADX for regime filter
    "adx_period": [14, 22],
    "adx_trend_threshold": [24, 26, 28],
}

XAU_GRID = {
    # ADX regime detection
    "adx_period": [14],
    "adx_trend_threshold": [24, 25, 26],
    "adx_range_threshold": [20, 21, 22],
    # MA crossover base
    "ma_fast": [5, 6, 8],
    "ma_slow": [20, 22],
    # Bollinger Bands mean reversion
    "mr_bb_period": [18, 20, 22],
    "mr_bb_std_dev": [1.8, 2.0, 2.2],
    # RSI confirmation
    "rsi_period": [14],
    "mr_rsi_oversold": [30, 32, 35, 38],
    "mr_rsi_overbought": [65, 68, 70],
    # Exit
    "atr_trail": [1.8, 1.9, 2.2, 2.5],
}

# Runtime controls
VERBOSE = True
SLIPPAGE_POINTS = 0.02
COMMISSION_PER_TRADE = 0.5
RISK_PER_TRADE_PCT = 1.0
MAX_POSITION_SIZE = 10000
MIN_TRADES_THRESHOLD = 15
STARTING_EQUITY = 1000.0

# ===========================
# UTILITIES
# ===========================
def find_file(symbol: str, tf: str) -> Optional[str]:
    """Search DATA_DIR for a CSV matching symbol and timeframe.
    
    Expected filename format: {symbol}-{timeframe}-{ask|bid}-{date-range}.csv
    Examples: btcusd-m1-ask-2023-08-20-2025-08-20.csv
              dollaridxusd-h1-bid-2023-08-20-2025-08-20.csv
    """
    sym = symbol.lower()
    tf_l = tf.lower()
    
    # Map common DXY aliases to actual filename prefix
    dxy_aliases = {"dxy", "dollaridxusd"}
    if sym in dxy_aliases:
        sym = "dollaridxusd"
    
    candidates = []
    for p in glob.glob(os.path.join(DATA_DIR, "*.csv")):
        fname = os.path.basename(p).lower()
        parts = fname.split('-')
        if len(parts) >= 2:
            file_symbol = parts[0].strip()
            file_tf = parts[1].strip()
            if file_symbol == sym and file_tf == tf_l:
                candidates.append(p)
    
    if not candidates:
        return None
    
    return sorted(candidates, key=lambda x: len(x))[0]

def load_csv_guess_timestamp(path: str) -> pd.DataFrame:
    """Load CSV and intelligently parse timestamp column."""
    df = pd.read_csv(path)
    cols_lower = {c.lower(): c for c in df.columns}
    
    for tcol_candidate in ("timestamp", "time", "datetime", "date"):
        if tcol_candidate in cols_lower:
            tcol = cols_lower[tcol_candidate]
            break
    else:
        tcol = df.columns[0]

    s = df[tcol]
    if np.issubdtype(s.dtype, np.number):
        avg = float(s.dropna().astype(float).mean()) if not s.dropna().empty else 0
        unit = "ms" if avg > 1e12 else "s"
        ts = pd.to_datetime(s, unit=unit, errors="coerce")
    else:
        ts = pd.to_datetime(s, errors="coerce")

    def pick(cols):
        for c in cols:
            if c in cols_lower:
                return df[cols_lower[c]].astype(float)
            if c.upper() in df.columns:
                return df[c.upper()].astype(float)
        raise ValueError(f"Missing required column {cols} in {path}")

    try:
        out = pd.DataFrame({
            "timestamp": ts,
            "open": pick(["open", "o"]),
            "high": pick(["high", "h"]),
            "low": pick(["low", "l"]),
            "close": pick(["close", "c", "price"]),
            "volume": pick(["volume", "v"])
        })
    except Exception:
        out = df.copy()
        out.columns = [c.lower() for c in out.columns]
        out["timestamp"] = ts
        if "volume" not in out.columns:
            out["volume"] = 0.0

    out = out.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    return out

def resample_to_tf(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    """Resample dataframe to target timeframe."""
    tf_map = {
        "m1": "1min", "m5": "5min", "m15": "15min",
        "m30": "30min", "h1": "60min", "h4": "240min"
    }
    rule = tf_map.get(tf.lower())
    if rule is None:
        raise ValueError(f"Unsupported timeframe {tf}")
    
    return (df.set_index("timestamp")
              .resample(rule)
              .agg({"open": "first", "high": "max", "low": "min", 
                    "close": "last", "volume": "sum"})
              .dropna()
              .reset_index())

def load_multitf_symbol(symbol: str, want_tfs: List[str]) -> Dict[str, pd.DataFrame]:
    """Load symbol data across multiple timeframes."""
    data: Dict[str, pd.DataFrame] = {}
    
    for tf in want_tfs:
        fp = find_file(symbol, tf)
        if fp:
            df = load_csv_guess_timestamp(fp)
            data[tf] = df
            if VERBOSE:
                print(f"[LOAD] {os.path.basename(fp)} -> {symbol} {tf} rows={len(df)}")
    
    if not data:
        raise FileNotFoundError(f"No data found for {symbol} in {DATA_DIR}")
    
    base = next((b for b in ["m1", "m5", "m15", "m30", "h1", "h4"] if b in data), None)
    if base is None:
        raise FileNotFoundError(f"No base tf present for {symbol}")
    
    base_df = data[base]
    for tf in want_tfs:
        if tf not in data:
            data[tf] = resample_to_tf(base_df, tf)
    
    for tf in list(data.keys()):
        d = data[tf]
        data[tf] = d[(d["timestamp"] >= DATE_START) & 
                     (d["timestamp"] <= DATE_END)].reset_index(drop=True)
    
    return data

# ===========================
# INDICATORS
# ===========================
def ema(series: pd.Series, n: int) -> pd.Series:
    return series.ewm(span=n, adjust=False).mean()

def sma(series: pd.Series, n: int) -> pd.Series:
    return series.rolling(window=n, min_periods=1).mean()

def rsi(series: pd.Series, n: int = 14) -> pd.Series:
    d = series.diff()
    up = d.clip(lower=0).rolling(n).mean()
    dn = -d.clip(upper=0).rolling(n).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - (100 / (1 + rs))
    return out.fillna(50)

def atr_series(close: pd.Series, high: pd.Series, low: pd.Series, n: int = 14) -> pd.Series:
    prev = close.shift(1)
    a = high - low
    b = (high - prev).abs()
    c = (low - prev).abs()
    tr = pd.concat([a, b, c], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/n, adjust=False).mean().bfill()
    return atr

def asof_join(lower: pd.DataFrame, higher: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    return pd.merge_asof(
        lower.sort_values("timestamp"),
        higher.sort_values("timestamp")[["timestamp"] + cols],
        on="timestamp",
        direction="backward"
    )

# ===========================
# DXY VALIDATION
# ===========================
def compute_dxy_signals(dxy_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute DXY trend signals for BTC validation.
    Returns slope-based signal: -1 (bearish), 0 (neutral), 1 (bullish)
    """
    d = dxy_df.copy()
    d["ema8"] = ema(d["close"], 8)
    d["ema20"] = ema(d["close"], 20)
    d["ema50"] = ema(d["close"], 50)
    
    # Slope-based signal
    d["ema_slope"] = d["ema8"] - d["ema20"]
    d["dxy_signal"] = np.sign(d["ema_slope"].fillna(0))
    
    # RSI confirmation
    d["dxy_rsi"] = rsi(d["close"], 14)
    d["rsi_signal"] = np.where(d["dxy_rsi"] > 50, 1, 
                               np.where(d["dxy_rsi"] < 50, -1, 0))
    
    # Combined signal (requires agreement)
    d["dxy_confirmed"] = np.where(
        d["dxy_signal"] == d["rsi_signal"],
        d["dxy_signal"],
        0
    )
    
    return d[["timestamp", "dxy_signal", "dxy_confirmed"]]

# ===========================
# STRATEGY: BTC TREND
# ===========================
def build_btc_trend_signals(m1_df: pd.DataFrame, regime_df: pd.DataFrame,
                           dxy_data: Optional[pd.DataFrame], params: dict) -> pd.DataFrame:
    """
    BTC Trend Strategy with ADX regime filter and DXY validation.
    
    Entry Rules:
    - Long: MA fast > MA slow, price pulls back to EMA, RSI in range, ADX > threshold
    - Short: MA fast < MA slow, price pulls back to EMA, RSI in range, ADX > threshold
    - DXY Validation: For longs, prefer DXY bearish (inverse correlation)
    """
    df = m1_df.copy()
    
    # Moving averages
    df["ma_fast"] = sma(df["close"], params["ma_fast"])
    df["ma_slow"] = sma(df["close"], params["ma_slow"])
    df["ema_pb"] = ema(df["close"], params["ema_pullback"])
    df["rsi"] = rsi(df["close"], 14)
    
    # ADX regime filter
    adx_ind = ADXIndicator(
        high=regime_df["high"],
        low=regime_df["low"],
        close=regime_df["close"],
        window=params["adx_period"]
    )
    regime_df["adx"] = adx_ind.adx()
    df = asof_join(df, regime_df, ["adx"])
    
    # DXY validation if available
    if dxy_data is not None:
        df = asof_join(df, dxy_data, ["dxy_confirmed"])
        df["dxy_confirmed"] = df["dxy_confirmed"].fillna(0)
    else:
        df["dxy_confirmed"] = 0
    
    # Signal generation
    df["sig"] = 0
    
    # Trend conditions
    bullish_trend = df["ma_fast"] > df["ma_slow"]
    bearish_trend = df["ma_fast"] < df["ma_slow"]
    
    # Pullback conditions
    pullback_buy = (df["close"] <= df["ema_pb"]) & bullish_trend
    pullback_sell = (df["close"] >= df["ema_pb"]) & bearish_trend
    
    # RSI filter (centered range)
    rsi_ok = df["rsi"].between(params["rsi_thr"] - 5, params["rsi_thr"] + 18)
    
    # ADX trending regime
    trending = df["adx"] >= params["adx_trend_threshold"]
    
    # DXY validation (inverse correlation for BTC)
    # For longs: prefer DXY bearish (-1) or neutral (0)
    # For shorts: prefer DXY bullish (1) or neutral (0)
    dxy_ok_long = df["dxy_confirmed"] <= 0
    dxy_ok_short = df["dxy_confirmed"] >= 0
    
    # Combined conditions
    buy_cond = pullback_buy & rsi_ok & trending & dxy_ok_long
    sell_cond = pullback_sell & rsi_ok & trending & dxy_ok_short
    
    df.loc[buy_cond, "sig"] = 1
    df.loc[sell_cond, "sig"] = -1
    
    return df[["timestamp", "sig"]]

# ===========================
# STRATEGY: XAU MEAN REVERSION
# ===========================
def build_xau_mean_reversion_signals(m1_df: pd.DataFrame, regime_df: pd.DataFrame,
                                     params: dict) -> pd.DataFrame:
    """
    XAU Mean Reversion Strategy with ADX regime filter.
    
    Entry Rules:
    - Long: Price < BB lower, RSI oversold, ADX < range threshold (ranging market)
    - Short: Price > BB upper, RSI overbought, ADX < range threshold
    - MA crossover for trend context
    """
    df = m1_df.copy()
    
    # Moving averages for trend context
    df["ma_fast"] = sma(df["close"], params["ma_fast"])
    df["ma_slow"] = sma(df["close"], params["ma_slow"])
    
    # Bollinger Bands
    bb = BollingerBands(
        close=df["close"],
        window=params["mr_bb_period"],
        window_dev=params["mr_bb_std_dev"]
    )
    df["bb_lower"] = bb.bollinger_lband()
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_mid"] = bb.bollinger_mavg()
    
    # RSI
    df["rsi"] = rsi(df["close"], params["rsi_period"])
    
    # ADX regime filter
    adx_ind = ADXIndicator(
        high=regime_df["high"],
        low=regime_df["low"],
        close=regime_df["close"],
        window=params["adx_period"]
    )
    regime_df["adx"] = adx_ind.adx()
    df = asof_join(df, regime_df, ["adx"])
    
    # Signal generation
    df["sig"] = 0
    
    # Ranging regime (low ADX)
    ranging = df["adx"] <= params["adx_range_threshold"]
    
    # Mean reversion conditions
    oversold = (df["close"] < df["bb_lower"]) & (df["rsi"] < params["mr_rsi_oversold"])
    overbought = (df["close"] > df["bb_upper"]) & (df["rsi"] > params["mr_rsi_overbought"])
    
    # Optional: MA trend filter for direction bias
    uptrend_bias = df["ma_fast"] > df["ma_slow"]
    downtrend_bias = df["ma_fast"] < df["ma_slow"]
    
    # Combined conditions
    buy_cond = oversold & ranging & uptrend_bias
    sell_cond = overbought & ranging & downtrend_bias
    
    df.loc[buy_cond, "sig"] = 1
    df.loc[sell_cond, "sig"] = -1
    
    return df[["timestamp", "sig"]]

# ===========================
# BACKTEST ENGINE
# ===========================
@dataclass
class Trade:
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    side: int
    entry: float
    exit: float
    pnl: float
    position_size: float
    equity_after_trade: float

def run_backtest(m1_df: pd.DataFrame, signals: pd.DataFrame, 
                atr_trail: float, starting_equity: float = STARTING_EQUITY) -> Tuple[List[Trade], Dict]:
    """
    Optimized trailing ATR exit backtest with position sizing.
    """
    account_equity = float(starting_equity)
    equity_curve = [account_equity]
    trades: List[Trade] = []
    
    if signals is None or signals.empty or m1_df is None or m1_df.empty:
        return trades, dict(
            total_profit_pct=0.0, total_trades=0, win_rate=0.0,
            profit_factor=0.0, max_drawdown_pct=0.0, avg_trade_usd=0.0,
            trades_per_day=0.0, sharpe_proxy=0.0, score=0.0
        )

    df = m1_df.copy()
    if "atr" not in df.columns:
        df["atr"] = atr_series(df["close"], df["high"], df["low"], 14)

    # Vectorized signal merge
    m = pd.merge_asof(
        df.sort_values("timestamp"),
        signals.sort_values("timestamp")[["timestamp", "sig"]],
        on="timestamp",
        direction="backward"
    )
    m["sig"] = m["sig"].fillna(0).astype(np.int8)
    m["new_sig"] = (m["sig"] != m["sig"].shift(1).fillna(0)) & (m["sig"] != 0)
    
    # Convert to numpy for faster iteration
    timestamps = m["timestamp"].values
    opens = m["open"].values
    closes = m["close"].values
    atrs = m["atr"].values
    sigs = m["sig"].values
    new_sigs = m["new_sig"].values
    
    n = len(df)
    in_pos = False
    side = 0
    entry = 0.0
    stop = 0.0
    entry_time = None
    position_size = 0.0

    for i in range(n - 1):
        if not in_pos and new_sigs[i]:
            side = int(sigs[i])
            entry = float(opens[i + 1])
            entry_time = timestamps[i + 1]
            
            a = float(atrs[i]) if not np.isnan(atrs[i]) else float(atrs[i + 1])
            if a == 0 or np.isnan(a):
                a = 0.0001  # Prevent division by zero
                
            initial_stop = entry - atr_trail * a if side > 0 else entry + atr_trail * a
            risk_per_unit = abs(entry - initial_stop)
            
            if risk_per_unit < 0.0001:
                continue
            
            risk_amount_usd = account_equity * (RISK_PER_TRADE_PCT / 100.0)
            position_size = risk_amount_usd / risk_per_unit
            position_size = min(position_size, MAX_POSITION_SIZE)
            stop = initial_stop
            in_pos = True
            continue

        if in_pos:
            a = float(atrs[i])
            if np.isnan(a) or a == 0:
                a = 0.0001
                
            exit_px = None
            
            if side > 0:
                new_stop = float(closes[i]) - atr_trail * a
                stop = max(stop, new_stop)
                if float(opens[i + 1]) <= stop:
                    exit_px = stop
            else:
                new_stop = float(closes[i]) + atr_trail * a
                stop = min(stop, new_stop)
                if float(opens[i + 1]) >= stop:
                    exit_px = stop

            if exit_px is not None:
                pnl_points = exit_px - entry if side > 0 else entry - exit_px
                pnl_usd = pnl_points * position_size - COMMISSION_PER_TRADE - SLIPPAGE_POINTS * position_size
                account_equity += pnl_usd
                equity_curve.append(account_equity)
                trades.append(Trade(
                    entry_time, timestamps[i + 1], side, entry,
                    exit_px, pnl_usd, position_size, account_equity
                ))
                in_pos = False

    # Fast KPI calculation
    if len(equity_curve) < 2:
        return trades, dict(
            total_profit_pct=0.0, total_trades=0, win_rate=0.0,
            profit_factor=0.0, max_drawdown_pct=0.0, avg_trade_usd=0.0,
            trades_per_day=0.0, sharpe_proxy=0.0, score=0.0
        )
    
    equity_arr = np.array(equity_curve)
    total_profit_pct = ((equity_arr[-1] / equity_arr[0]) - 1) * 100
    
    pnls = np.array([t.pnl for t in trades])
    n = len(pnls)
    
    if n == 0:
        return trades, dict(
            total_profit_pct=total_profit_pct, total_trades=0, win_rate=0.0,
            profit_factor=0.0, max_drawdown_pct=0.0, avg_trade_usd=0.0,
            trades_per_day=0.0, sharpe_proxy=0.0, score=-999
        )
    
    wins = pnls[pnls > 0]
    losses = pnls[pnls <= 0]
    
    win_rate = (len(wins) / n * 100) if n > 0 else 0.0
    pf = (wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0 else (wins.sum() if len(wins) > 0 else 0.0)
    
    # Fast drawdown calculation
    peak = np.maximum.accumulate(equity_arr)
    drawdown = (equity_arr - peak) / peak
    max_drawdown_pct = float(drawdown.min() * 100)
    
    avg = float(pnls.mean())
    
    days = (timestamps[-1] - timestamps[0]).astype('timedelta64[D]').astype(int)
    days = max(1, days)
    trades_per_day = n / days

    # Scoring
    sharpe_proxy = total_profit_pct / max(abs(max_drawdown_pct), 1.0)
    consistency = win_rate / 100.0
    
    if n < MIN_TRADES_THRESHOLD:
        score = -999
    else:
        score = (
            sharpe_proxy * 100 +
            consistency * 20 +
            min(trades_per_day, 5) * 2 -
            max(0, trades_per_day - 10) * 5
        )

    kpi = dict(
        total_profit_pct=float(total_profit_pct),
        total_trades=n,
        win_rate=float(win_rate),
        profit_factor=float(pf),
        max_drawdown_pct=float(max_drawdown_pct),
        avg_trade_usd=avg,
        trades_per_day=float(trades_per_day),
        sharpe_proxy=float(sharpe_proxy),
        score=float(score)
    )
    
    return trades, kpi

# ===========================
# OPTIMIZATION ENGINE
# ===========================
def optimize_symbol(symbol: str):
    """Run optimization for a single symbol with focused strategy."""
    t0 = time.time()
    print(f"\n{'='*80}")
    print(f"[RUN] Starting optimization for {symbol}")
    print(f"{'='*80}\n")
    
    # Load data
    want = [BASE_TF, REGIME_TF]
    data = load_multitf_symbol(symbol, want)
    
    # Load DXY if BTC
    dxy_data = None
    use_dxy = False
    if symbol.upper().startswith("BTC"):
        dxy_fp = find_file("dxy", BASE_TF)
        if dxy_fp:
            dxy_df = load_csv_guess_timestamp(dxy_fp)
            dxy_df = dxy_df[(dxy_df["timestamp"] >= DATE_START) & 
                           (dxy_df["timestamp"] <= DATE_END)].reset_index(drop=True)
            dxy_data = compute_dxy_signals(dxy_df)
            use_dxy = True
            print(f"[INFO] DXY data loaded for BTC validation")
        else:
            print(f"[WARN] No DXY data found. Proceeding without DXY filter.")
    
    # Select appropriate grid
    is_btc = symbol.upper().startswith("BTC")
    if is_btc:
        grid = BTC_GRID
        strategy_func = build_btc_trend_signals
        strategy_name = "Trend_Following"
    else:  # XAU
        grid = XAU_GRID
        strategy_func = lambda m1, reg, dxy, p: build_xau_mean_reversion_signals(m1, reg, p)
        strategy_name = "Mean_Reversion"
    
    # Generate parameter combinations
    param_names = list(grid.keys())
    combos = list(product(*(grid[name] for name in param_names)))
    valid_combos = []
    
    for combo in combos:
        params = dict(zip(param_names, combo))
        # Validate parameter relationships
        if "ma_fast" in params and "ma_slow" in params:
            if params["ma_fast"] < params["ma_slow"]:
                valid_combos.append(params)
        else:
            valid_combos.append(params)
    
    total = len(valid_combos)
    # More accurate time estimate (includes baseline run)
    estimated_time = (total * 0.8) / 60  # 0.8 seconds per test is more realistic
    print(f"[INFO] {symbol}: Testing {total} parameter combinations")
    print(f"[INFO] Estimated time: ~{estimated_time:.1f} minutes\n")
    
    # Run optimization with and without filters for comparison
    results = []
    baseline_kpi = None  # Store single baseline for comparison
    start_time = time.time()
    
    for i, params in enumerate(valid_combos, 1):
        # Main strategy with all filters
        signals = strategy_func(data[BASE_TF], data[REGIME_TF], dxy_data, params)
        trades, kpi = run_backtest(data[BASE_TF], signals, params["atr_trail"])
        
        kpi.update({
            "symbol": symbol,
            "strategy": strategy_name,
            "config": "Full_Strategy",
            "uses_adx": True,
            "uses_dxy": use_dxy if is_btc else False,
            **params
        })
        results.append(kpi)
        
        # Run baseline ONLY ONCE with first parameter set for comparison
        if i == 1:
            print(f"  [Running baseline comparison test...]")
            # Create a simplified baseline (no ADX filter, no DXY)
            baseline_params = params.copy()
            baseline_signals = strategy_func(data[BASE_TF], data[REGIME_TF], None, baseline_params)
            baseline_trades, baseline_kpi = run_backtest(data[BASE_TF], baseline_signals, baseline_params["atr_trail"])
            print(f"  [Baseline: {baseline_kpi['total_trades']} trades, {baseline_kpi['total_profit_pct']:.2f}% profit]\n")
        
        if i % max(1, total // 10) == 0 or i == total:
            elapsed = time.time() - start_time
            avg_time = elapsed / i
            eta = (total - i) * avg_time
            progress = (i / total) * 100
            
            print(f"  [{i}/{total}] Progress: {progress:.1f}% | "
                  f"ETA: {int(eta//60)}m {int(eta%60)}s")
    
    # Create comprehensive results dataframe
    results_df = pd.DataFrame(results)
    
    if not results_df.empty:
        results_df = results_df.sort_values("score", ascending=False)
        
        # Calculate baseline comparison metrics (using single baseline)
        if baseline_kpi is not None:
            baseline_profit = baseline_kpi["total_profit_pct"]
            baseline_sharpe = baseline_kpi["sharpe_proxy"]
            baseline_dd = baseline_kpi["max_drawdown_pct"]
            
            results_df["vs_Baseline_Profit%"] = ((results_df["total_profit_pct"] - baseline_profit) / 
                                                  abs(baseline_profit) * 100 if baseline_profit != 0 else 0).round(1)
            results_df["vs_Baseline_Sharpe%"] = ((results_df["sharpe_proxy"] - baseline_sharpe) / 
                                                  abs(baseline_sharpe) * 100 if baseline_sharpe != 0 else 0).round(1)
            results_df["vs_Baseline_DD%"] = ((results_df["max_drawdown_pct"] - baseline_dd) / 
                                              abs(baseline_dd) * 100 if baseline_dd != 0 else 0).round(1)
        else:
            results_df["vs_Baseline_Profit%"] = 0.0
            results_df["vs_Baseline_Sharpe%"] = 0.0
            results_df["vs_Baseline_DD%"] = 0.0
        
        # Add ranking columns
        valid_results = results_df[results_df["score"] > -999].copy()
        if len(valid_results) > 0:
            valid_results["Profit_Rank"] = valid_results["total_profit_pct"].rank(ascending=False, method="dense").astype(int)
            valid_results["Sharpe_Rank"] = valid_results["sharpe_proxy"].rank(ascending=False, method="dense").astype(int)
            valid_results["WinRate_Rank"] = valid_results["win_rate"].rank(ascending=False, method="dense").astype(int)
            valid_results["DD_Rank"] = valid_results["max_drawdown_pct"].rank(ascending=True, method="dense").astype(int)
            valid_results["Overall_Rank"] = valid_results["score"].rank(ascending=False, method="dense").astype(int)
            
            # Merge ranks back
            for col in ["Profit_Rank", "Sharpe_Rank", "WinRate_Rank", "DD_Rank", "Overall_Rank"]:
                results_df[col] = valid_results[col]
        
        # Reorder columns for better readability
        column_order = [
            "Overall_Rank", "config", "strategy", "symbol",
            "score", "total_profit_pct", "sharpe_proxy", "max_drawdown_pct",
            "win_rate", "profit_factor", "total_trades", "trades_per_day", "avg_trade_usd",
            "vs_Baseline_Profit%", "vs_Baseline_Sharpe%", "vs_Baseline_DD%",
            "Profit_Rank", "Sharpe_Rank", "WinRate_Rank", "DD_Rank",
            "uses_adx", "uses_dxy"
        ]
        
        # Add parameter columns
        param_cols = [col for col in results_df.columns if col not in column_order]
        column_order.extend(param_cols)
        
        # Reorder
        existing_cols = [col for col in column_order if col in results_df.columns]
        results_df = results_df[existing_cols]
    
    # Save enhanced results
    output_file = os.path.join(OUTPUT_DIR, f"{symbol}_Optimized_Results.xlsx")
    
    with pd.ExcelWriter(output_file, engine="openpyxl", mode="w") as writer:
        # Main results with all details
        results_df.to_excel(writer, sheet_name="All_Results", index=False)
        
        # Top performers
        top20 = results_df[results_df["score"] > -999].head(20)
        if not top20.empty:
            top20.to_excel(writer, sheet_name="Top_20_Best", index=False)
        
        # Most profitable (may differ from best score)
        top_profit = results_df[results_df["score"] > -999].nlargest(20, "total_profit_pct")
        if not top_profit.empty:
            top_profit.to_excel(writer, sheet_name="Top_20_Profit", index=False)
        
        # Best Sharpe ratio (risk-adjusted)
        top_sharpe = results_df[results_df["score"] > -999].nlargest(20, "sharpe_proxy")
        if not top_sharpe.empty:
            top_sharpe.to_excel(writer, sheet_name="Top_20_Sharpe", index=False)
        
        # Highest win rate
        top_wr = results_df[results_df["score"] > -999].nlargest(20, "win_rate")
        if not top_wr.empty:
            top_wr.to_excel(writer, sheet_name="Top_20_WinRate", index=False)
        
        # Statistical summary
        valid_df = results_df[results_df["score"] > -999]
        if not valid_df.empty:
            stats = valid_df[[
                "score", "total_profit_pct", "sharpe_proxy", "max_drawdown_pct",
                "win_rate", "profit_factor", "total_trades", "trades_per_day"
            ]].describe()
            stats.to_excel(writer, sheet_name="Statistics")
        
        # Parameter sensitivity analysis
        if not valid_df.empty:
            param_analysis = []
            for param in param_names:
                if param in valid_df.columns:
                    grouped = valid_df.groupby(param).agg({
                        "score": ["mean", "std", "max"],
                        "total_profit_pct": ["mean", "std", "max"],
                        "sharpe_proxy": ["mean", "std", "max"]
                    }).reset_index()
                    grouped.columns = [f"{param}_value", 
                                      "Score_Mean", "Score_Std", "Score_Max",
                                      "Profit_Mean", "Profit_Std", "Profit_Max",
                                      "Sharpe_Mean", "Sharpe_Std", "Sharpe_Max"]
                    grouped["Parameter"] = param
                    param_analysis.append(grouped)
            
            if param_analysis:
                param_df = pd.concat(param_analysis, ignore_index=True)
                param_df.to_excel(writer, sheet_name="Parameter_Sensitivity", index=False)
    
    total_time = time.time() - t0
    print(f"\n{'='*80}")
    print(f"[DONE] {symbol} optimization completed in {total_time/60:.1f} minutes")
    print(f"[INFO] Results saved to: {output_file}")
    
    if not results_df.empty:
        valid_results = results_df[results_df["score"] > -999]
        if not valid_results.empty:
            best = valid_results.iloc[0]
            print(f"\n[BEST CONFIGURATION]")
            print(f"  Rank: #1 of {len(valid_results)}")
            print(f"  Score: {best['score']:.2f}")
            print(f"  Profit: {best['total_profit_pct']:.2f}%")
            print(f"  Sharpe: {best['sharpe_proxy']:.2f}")
            print(f"  Win Rate: {best['win_rate']:.1f}%")
            print(f"  Trades: {int(best['total_trades'])} ({best['trades_per_day']:.2f}/day)")
            print(f"  Max Drawdown: {best['max_drawdown_pct']:.2f}%")
            print(f"  Profit Factor: {best['profit_factor']:.2f}")
            
            if "vs_Baseline_Profit%" in best and best["vs_Baseline_Profit%"] != 0:
                print(f"  vs Baseline: Profit {best['vs_Baseline_Profit%']:+.1f}%, Sharpe {best['vs_Baseline_Sharpe%']:+.1f}%")
    
    print(f"{'='*80}\n")
    
    return results_df

# ===========================
# MAIN ENTRY POINT
# ===========================
def main():
    """Main entry point."""
    overall_start = time.time()
    
    print("\n" + "="*80)
    print("FOCUSED STRATEGY OPTIMIZER")
    print("="*80)
    print(f"Date range: {DATE_START.date()} to {DATE_END.date()}")
    print(f"Symbols: {', '.join(SYMBOLS)}")
    print(f"Output directory: {OUTPUT_DIR}")
    print("="*80 + "\n")
    
    all_results = {}
    
    for sym in SYMBOLS:
        try:
            results = optimize_symbol(sym)
            all_results[sym] = results
        except Exception as e:
            print(f"\n[ERROR] Failed to optimize {sym}: {str(e)}")
            import traceback
            traceback.print_exc()
            continue
    
    # Combined summary
    if all_results:
        print("\n" + "="*80)
        print("OPTIMIZATION SUMMARY")
        print("="*80 + "\n")
        
        summary_rows = []
        for sym, df in all_results.items():
            if df.empty or len(df[df["score"] > -999]) == 0:
                continue
            
            valid_df = df[df["score"] > -999]
            best = valid_df.iloc[0]
            
            row = {
                "Symbol": sym,
                "Strategy": best.get("strategy", "N/A"),
                "Config": best.get("config", "N/A"),
                "Overall_Rank": 1,
                "Score": round(best["score"], 2),
                "Profit%": round(best["total_profit_pct"], 2),
                "Sharpe": round(best["sharpe_proxy"], 2),
                "Drawdown%": round(best["max_drawdown_pct"], 2),
                "WinRate%": round(best["win_rate"], 1),
                "Trades": int(best["total_trades"]),
                "Trades/Day": round(best["trades_per_day"], 2),
                "ProfitFactor": round(best["profit_factor"], 2),
                "Avg_Trade_USD": round(best["avg_trade_usd"], 2),
            }
            
            # Add vs baseline comparison if available
            if "vs_Baseline_Profit%" in best:
                row["vs_Baseline_Profit"] = round(best["vs_Baseline_Profit%"], 1)
                row["vs_Baseline_Sharpe"] = round(best["vs_Baseline_Sharpe%"], 1)
            
            # Add key parameters based on strategy
            if sym.upper().startswith("BTC"):
                row.update({
                    "MA_fast": int(best.get("ma_fast", 0)),
                    "MA_slow": int(best.get("ma_slow", 0)),
                    "EMA_pullback": int(best.get("ema_pullback", 0)),
                    "RSI_threshold": int(best.get("rsi_thr", 0)),
                    "ADX_threshold": int(best.get("adx_trend_threshold", 0)),
                    "ATR_trail": best.get("atr_trail", 0),
                    "Uses_DXY": best.get("uses_dxy", False)
                })
            else:  # XAU
                row.update({
                    "MA_fast": int(best.get("ma_fast", 0)),
                    "MA_slow": int(best.get("ma_slow", 0)),
                    "BB_period": int(best.get("mr_bb_period", 0)),
                    "BB_std_dev": round(best.get("mr_bb_std_dev", 0), 2),
                    "RSI_oversold": int(best.get("mr_rsi_oversold", 0)),
                    "RSI_overbought": int(best.get("mr_rsi_overbought", 0)),
                    "ADX_range": int(best.get("adx_range_threshold", 0)),
                    "ATR_trail": best.get("atr_trail", 0)
                })
            
            summary_rows.append(row)
        
        summary_df = pd.DataFrame(summary_rows)
        
        if not summary_df.empty:
            print(summary_df.to_string(index=False))
            
            # Save combined summary
            summary_file = os.path.join(OUTPUT_DIR, "Combined_Summary.xlsx")
            with pd.ExcelWriter(summary_file, engine="openpyxl", mode="w") as writer:
                summary_df.to_excel(writer, sheet_name="Summary", index=False)
                
                # Add detailed top performers for each symbol
                for sym, df in all_results.items():
                    valid_df = df[df["score"] > -999].head(10)
                    if not valid_df.empty:
                        sheet_name = f"{sym}_Top10"[:31]
                        valid_df.to_excel(writer, sheet_name=sheet_name, index=False)
            
            print(f"\n[INFO] Combined summary saved to: {summary_file}")
    
    overall_time = time.time() - overall_start
    print("\n" + "="*80)
    print(f"ALL OPTIMIZATIONS COMPLETED in {overall_time/60:.1f} minutes")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()