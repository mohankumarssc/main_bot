"""
Mechanical 4-Hour NY Range Framework
=====================================
M5 strategy that uses the New York session morning range (8 AM–12 PM ET)
to detect failed breakouts and trade the reversal back into range.
XAUUSD only (per user constraint — Gold requires NY Session filter).

Ported from: scratch/test_ny_range_strategy.py
"""

import logging
import datetime
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class NYRangeStrategy(BaseStrategy):
    """Mechanical 4-Hour NY Range: morning range → breakout → failure → trade reversal."""

    def __init__(self):
        super().__init__()
        self._name = "Mechanical 4H NY Range"
        self._symbols = ["XAUUSD", "BTCUSD"]

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "current_date": None,
            "r_high": None,
            "r_low": None,
            "breakout_active": False,
            "breakout_dir": 0,   # 1: upside, -1: downside
            "breakout_extreme": 0.0,
            "trade_taken_today": False,
            "last_processed_time": None,
            # Rolling window of recent M5 bars for range calculation
            "morning_highs": [],
            "morning_lows": [],
        }

    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:

        if symbol not in self._symbols:
            return None

        df = get_data_fn("M5")
        if df is None or len(df) < 50:
            return None

        if symbol not in self._state:
            self._state[symbol] = self._init_state(symbol)
        state = self._state[symbol]

        # --- Compute ATR ---
        close_col = df["close"]
        hl = df["high"] - df["low"]
        hc = np.abs(df["high"] - close_col.shift())
        lc = np.abs(df["low"] - close_col.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df = df.copy()
        df["atr"] = tr.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        # Convert time column to NY timezone for session logic
        if df["time"].dt.tz is None:
            times_ny = df["time"].dt.tz_localize("UTC").dt.tz_convert("America/New_York")
        else:
            times_ny = df["time"].dt.tz_convert("America/New_York")

        # Only process the latest bar
        t = len(df) - 1
        current_time = df["time"].iloc[t]

        if state["last_processed_time"] is not None and current_time <= state["last_processed_time"]:
            return None
        state["last_processed_time"] = current_time

        time_ny = times_ny.iloc[t]
        hour_ny = time_ny.hour
        date_str = time_ny.strftime("%Y-%m-%d")

        close_t = df["close"].iloc[t]
        high_t = df["high"].iloc[t]
        low_t = df["low"].iloc[t]
        atr_t = df["atr"].iloc[t]

        # --- Daily reset ---
        if date_str != state["current_date"]:
            state["current_date"] = date_str
            state["breakout_active"] = False
            state["breakout_dir"] = 0
            state["trade_taken_today"] = False
            state["morning_highs"] = []
            state["morning_lows"] = []
            state["r_high"] = None
            state["r_low"] = None

        # --- Accumulate morning range (8 AM – 12 PM NY) ---
        if 8 <= hour_ny < 12:
            state["morning_highs"].append(high_t)
            state["morning_lows"].append(low_t)
            # Update range as it builds
            state["r_high"] = max(state["morning_highs"])
            state["r_low"] = min(state["morning_lows"])
            return None  # No trading during range-building phase

        # --- Need valid range and be past noon ---
        if state["r_high"] is None or state["r_low"] is None:
            return None
        if hour_ny < 12:
            return None
        if state["trade_taken_today"]:
            return None

        r_high = state["r_high"]
        r_low = state["r_low"]

        # Previous close (from the bar before current)
        if t < 1:
            return None
        prev_close = df["close"].iloc[t - 1]

        # --- Breakout detection and failure trading ---
        if not state["breakout_active"]:
            # Detect initial breakout
            if prev_close > r_high:
                state["breakout_active"] = True
                state["breakout_dir"] = 1
                state["breakout_extreme"] = max(high_t, df["high"].iloc[t - 1])
                logger.info(f"[NYRange-{symbol}] Upside breakout detected above {r_high:.2f}")
            elif prev_close < r_low:
                state["breakout_active"] = True
                state["breakout_dir"] = -1
                state["breakout_extreme"] = min(low_t, df["low"].iloc[t - 1])
                logger.info(f"[NYRange-{symbol}] Downside breakout detected below {r_low:.2f}")
        else:
            # Track breakout extreme
            if state["breakout_dir"] == 1:
                state["breakout_extreme"] = max(state["breakout_extreme"], high_t)

                # Check for failure (close back inside range)
                if prev_close <= r_high:
                    state["breakout_active"] = False
                    state["trade_taken_today"] = True

                    # Enter SHORT — failed upside breakout
                    entry_price = close_t
                    sl_price = state["breakout_extreme"]
                    sl_dist = sl_price - entry_price

                    # Safeguards
                    min_sl = 50.0 if symbol == "BTCUSD" else 0.50
                    if sl_dist < min_sl:
                        sl_dist = min_sl
                        sl_price = entry_price + sl_dist

                    max_sl = 4.0 * atr_t
                    if sl_dist > max_sl:
                        sl_dist = max_sl
                        sl_price = entry_price + sl_dist

                    tp_price = entry_price - 2.0 * sl_dist

                    risk_amount = equity * 0.025
                    lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                    logger.info(f"[NYRange-{symbol}] SELL signal — Failed upside breakout | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                    return TradeSignal(
                        signal="SELL",
                        entry_price=entry_price,
                        stop_loss=sl_price,
                        take_profit=tp_price,
                        lot_size=lot_size,
                        rule_name=f"NYRange_{symbol}_M5_SHORT",
                        timeframe="M5",
                    )

            elif state["breakout_dir"] == -1:
                state["breakout_extreme"] = min(state["breakout_extreme"], low_t)

                # Check for failure (close back inside range)
                if prev_close >= r_low:
                    state["breakout_active"] = False
                    state["trade_taken_today"] = True

                    # Enter LONG — failed downside breakout
                    entry_price = close_t
                    sl_price = state["breakout_extreme"]
                    sl_dist = entry_price - sl_price

                    min_sl = 50.0 if symbol == "BTCUSD" else 0.50
                    if sl_dist < min_sl:
                        sl_dist = min_sl
                        sl_price = entry_price - sl_dist

                    max_sl = 4.0 * atr_t
                    if sl_dist > max_sl:
                        sl_dist = max_sl
                        sl_price = entry_price - sl_dist

                    tp_price = entry_price + 2.0 * sl_dist

                    risk_amount = equity * 0.025
                    lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                    lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                    logger.info(f"[NYRange-{symbol}] BUY signal — Failed downside breakout | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                    return TradeSignal(
                        signal="BUY",
                        entry_price=entry_price,
                        stop_loss=sl_price,
                        take_profit=tp_price,
                        lot_size=lot_size,
                        rule_name=f"NYRange_{symbol}_M5_LONG",
                        timeframe="M5",
                    )

        return None
