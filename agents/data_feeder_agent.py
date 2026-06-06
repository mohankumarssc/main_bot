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

"""
============================================================
  AGENT 1: DATA FEEDER & QUALITY GUARD
  ----------------------------------------------------------
  Robust 24x7 local data loader and quality validator.
  Auto-discovers CSV files, maps symbols, normalizes columns,
  sorts chronologically, and checks for data anomalies or gaps.
  Standardizes the mathematical classification of market regimes.
============================================================
"""

import os
import glob
import logging
import pandas as pd
import numpy as np

# Ensure no unicode emojis are logged to avoid Windows console CP1252 charmap encoding errors
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("DataFeederAgent")

# Symbol map resolving live symbol names to file prefixes
SYMBOL_FILE_MAP = {
    "BTCUSD": "btcusd",
    "XAUUSD": "xauusd",
    "DXY": "dollaridxusd",
    "DE30": "dax"
}

class DataFeederAgent:
    def __init__(self, data_dir=None):
        self.data_dir = data_dir or r"PATHS["historical_data"]"
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir, exist_ok=True)
        logger.info(f"Initialized DataFeederAgent. Scanning data directory: {self.data_dir}")

    def load_clean_data(self, symbol: str, timeframe: str) -> pd.DataFrame:
        """
        Locates the CSV file for a given symbol and timeframe, normalizes its structure,
        performs strict quality controls (gaps/outliers), and returns a clean sorted DataFrame.
        """
        sym_key = symbol.upper()
        file_prefix = SYMBOL_FILE_MAP.get(sym_key, symbol.lower())
        
        # Match symbol-timeframe pattern, supporting both -ask- and -bid- suffixes
        pattern = os.path.join(self.data_dir, f"{file_prefix}-{timeframe.lower()}-*.csv")
        files = glob.glob(pattern)
        
        # Fallback for alternative symbol prefixes (like de30/dax)
        if not files and sym_key in ("DE30", "GER30", "DAX"):
            pattern_alt = os.path.join(self.data_dir, f"de30-{timeframe.lower()}-*.csv")
            files = glob.glob(pattern_alt)
            
        if not files:
            logger.warning(f"No local data file found matching pattern: {pattern}")
            return pd.DataFrame()
            
        csv_path = files[0]
        logger.info(f"Loading data for {symbol} ({timeframe}) from: {os.path.basename(csv_path)}")
        
        try:
            df = pd.read_csv(csv_path)
            
            # 1. Normalize column names to lowercase and strip whitespace
            df.columns = [c.strip().lower() for c in df.columns]
            
            # 2. Parse and normalize timestamp
            ts_col = next((c for c in df.columns if c in ("timestamp", "date", "datetime", "time", "date/time")), df.columns[0])
            if pd.api.types.is_numeric_dtype(df[ts_col]):
                df['time'] = pd.to_datetime(df[ts_col], unit="ms", errors="coerce")
            else:
                df['time'] = pd.to_datetime(df[ts_col], errors="coerce")
                
            # 3. Map standard columns expected by downstream agents
            rename_map = {}
            for col in df.columns:
                if col in ("open", "o"): rename_map[col] = "open"
                elif col in ("high", "h"): rename_map[col] = "high"
                elif col in ("low", "l"): rename_map[col] = "low"
                elif col in ("close", "c"): rename_map[col] = "close"
                elif col in ("volume", "v"): rename_map[col] = "volume"
            df = df.rename(columns=rename_map)
            
            # 4. Filter missing or malformed rows in key price columns
            required_cols = ["time", "open", "high", "low", "close"]
            for col in required_cols:
                if col not in df.columns:
                    logger.error(f"Missing mandatory column '{col}' in file: {csv_path}")
                    return pd.DataFrame()
                    
            df = df.dropna(subset=required_cols)
            df[required_cols[1:]] = df[required_cols[1:]].apply(pd.to_numeric, errors="coerce")
            df = df.dropna(subset=required_cols).sort_values("time").reset_index(drop=True)
            
            if df.empty:
                logger.warning(f"File {os.path.basename(csv_path)} is empty after processing.")
                return pd.DataFrame()
                
            # 5. Strict Quality Guard check
            self._execute_quality_check(df, symbol, timeframe)
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to load or parse data file {csv_path}: {e}")
            return pd.DataFrame()

    def _execute_quality_check(self, df: pd.DataFrame, symbol: str, timeframe: str):
        """Perform data anomaly, outlier, and large gap detection."""
        n_rows = len(df)
        
        # Outlier check: prices <= 0
        invalid_prices = df[(df["open"] <= 0) | (df["high"] <= 0) | (df["low"] <= 0) | (df["close"] <= 0)]
        if len(invalid_prices) > 0:
            logger.warning(f"[{symbol} {timeframe}] Found {len(invalid_prices)} bars with non-positive price values! Outliers filtered.")
            df.drop(invalid_prices.index, inplace=True)
            
        # Extreme volatility spike checks
        high_low_ratio = df["high"] / df["low"]
        extreme_spikes = df[high_low_ratio > 1.25]
        if len(extreme_spikes) > 0:
            logger.warning(f"[{symbol} {timeframe}] Detected {len(extreme_spikes)} bars with >25% single candle price range! Extreme spikes flagged.")
            
        # Gap check: Look for time intervals larger than standard timeframe limits (excluding weekends)
        df_time_diffs = df["time"].diff().dropna()
        max_gap = df_time_diffs.max()
        
        # Standard gap threshold is 4 days to allow weekend gaps
        if max_gap > pd.Timedelta(days=4):
            gap_bar_idx = df_time_diffs.idxmax()
            gap_time = df.loc[gap_bar_idx, "time"]
            logger.warning(f"[{symbol} {timeframe}] Found large data gap of {max_gap.days} days ending at {gap_time}!")
            
        logger.info(f"[{symbol} {timeframe}] Quality check passed. Rows: {n_rows:,} | Date Range: {df['time'].iloc[0].date()} to {df['time'].iloc[-1].date()}")

    def add_regime_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Standardized mathematical classification of market regimes.
        Appends a 'regime' column containing:
          - TREND_HIGH_VOL
          - TREND_LOW_VOL
          - RANGE_HIGH_VOL
          - RANGE_LOW_VOL
        """
        df = df.copy()
        close = df["close"]
        
        # 1. Compute Volatility (ATR vs SMA of ATR)
        high_low = df['high'] - df['low']
        high_close_prev = np.abs(df['high'] - close.shift())
        low_close_prev = np.abs(df['low'] - close.shift())
        tr = pd.concat([high_low, high_close_prev, low_close_prev], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1/14, min_periods=14).mean().bfill()
        atr_sma = atr.rolling(50).mean().bfill()
        is_high_vol = atr > atr_sma
        
        # 2. Compute Trendiness (EMA spread relative to its historical SMA)
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        spread = np.abs(ema20 - ema50) / (ema50 + 1e-9) * 100
        spread_sma = spread.rolling(50).mean().bfill()
        is_trending = spread > (spread_sma * 1.1)
        
        # 3. Combine into dynamic regime labels
        regimes = []
        for trending, high_vol in zip(is_trending, is_high_vol):
            if trending:
                regimes.append("TREND_HIGH_VOL" if high_vol else "TREND_LOW_VOL")
            else:
                regimes.append("RANGE_HIGH_VOL" if high_vol else "RANGE_LOW_VOL")
                
        df["regime"] = regimes
        return df

def run():
    """Main execution point to verify files."""
    logger.info("Starting DataFeederAgent validation...")
    feeder = DataFeederAgent()
    
    symbols = ["BTCUSD", "XAUUSD", "DXY"]
    timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
    
    report = {}
    for sym in symbols:
        for tf in timeframes:
            df = feeder.load_clean_data(sym, tf)
            if not df.empty:
                df = feeder.add_regime_columns(df)
                counts = df["regime"].value_counts().to_dict()
                report[f"{sym}_{tf}"] = {
                    "status": "OK",
                    "rows": len(df),
                    "regimes": counts
                }
            else:
                report[f"{sym}_{tf}"] = {"status": "MISSING"}
                
    logger.info("Verification Report with Regimes:")
    for k, v in report.items():
        logger.info(f"  {k:12s} -> {v}")
        
    return report

if __name__ == "__main__":
    run()
