"""
London Session Continuation Strategy
====================================
M5 strategy that uses the pre-London consolidation range (07:00 AM–08:00 AM London Time)
and H4 trend bias to trade session breakouts.
BTCUSD only.
"""

import logging
import datetime
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict, List

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class LondonContinuationStrategy(BaseStrategy):
    """London Session Continuation: H4 bias → pre-London range → session breakout open window trade."""

    def __init__(self):
        super().__init__()
        self._name = "London Continuation"
        self._symbols = ["BTCUSD", "XAUUSD"]

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "current_date": None,
            "r_high": None,
            "r_low": None,
            "trade_taken_today": False,
            "last_processed_time": None,
            # Accumulators for the 07:00-08:00 London consolidation range
            "pre_london_highs": [],
            "pre_london_lows": [],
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

        # 1. Fetch M5 Data
        df = get_data_fn("M5")
        if df is None or len(df) < 50:
            return None

        # 2. Fetch H4 Data for Daily Trend Bias
        df_h4 = get_data_fn("H4")
        if df_h4 is None or len(df_h4) < 50:
            return None

        if symbol not in self._state:
            self._state[symbol] = self._init_state(symbol)
        state = self._state[symbol]

        # Only process new bars
        current_time = df["time"].iloc[-1]
        if state["last_processed_time"] is not None and current_time <= state["last_processed_time"]:
            return None
        state["last_processed_time"] = current_time

        # --- Calculate H4 EMA Trend Bias ---
        # Note: In backtesting and live execution, we compute EMA50 and EMA200 on H4 close prices.
        df_h4_calc = df_h4.copy()
        df_h4_calc["ema50"] = df_h4_calc["close"].ewm(span=50, adjust=False).mean()
        df_h4_calc["ema200"] = df_h4_calc["close"].ewm(span=200, adjust=False).mean()
        
        # We look at the last completed H4 bar (index -2) to determine the macro trend bias.
        if len(df_h4_calc) >= 2:
            ema50_h4 = df_h4_calc["ema50"].iloc[-2]
            ema200_h4 = df_h4_calc["ema200"].iloc[-2]
        else:
            ema50_h4 = df_h4_calc["ema50"].iloc[-1]
            ema200_h4 = df_h4_calc["ema200"].iloc[-1]
            
        h4_bias = 1 if ema50_h4 > ema200_h4 else -1

        # --- Localize M5 Timestamps to London Time ---
        if df["time"].dt.tz is None:
            times_lon = df["time"].dt.tz_localize("UTC").dt.tz_convert("Europe/London")
        else:
            times_lon = df["time"].dt.tz_convert("Europe/London")

        t = len(df) - 1
        time_lon = times_lon.iloc[t]
        hour_lon = time_lon.hour
        minute_lon = time_lon.minute
        date_str = time_lon.strftime("%Y-%m-%d")

        close_t = df["close"].iloc[t]
        high_t = df["high"].iloc[t]
        low_t = df["low"].iloc[t]

        # --- Daily Reset ---
        if date_str != state["current_date"]:
            state["current_date"] = date_str
            state["trade_taken_today"] = False
            state["pre_london_highs"] = []
            state["pre_london_lows"] = []
            state["r_high"] = None
            state["r_low"] = None

        # --- Accumulate Pre-London Consolidation Range (07:00 AM - 08:00 AM London Time) ---
        if hour_lon == 7:
            state["pre_london_highs"].append(high_t)
            state["pre_london_lows"].append(low_t)
            # Continually update range as morning progress
            state["r_high"] = max(state["pre_london_highs"])
            state["r_low"] = min(state["pre_london_lows"])
            return None  # No trading during range establishment

        # --- Trade Window Check (08:00 AM - 09:30 AM London Time) ---
        if state["r_high"] is None or state["r_low"] is None:
            return None
        if not (hour_lon == 8 or (hour_lon == 9 and minute_lon <= 30)):
            return None
        if state["trade_taken_today"]:
            return None

        # Fetch previous close to verify breakout on the completed candle
        if t < 1:
            return None
        prev_close = df["close"].iloc[t - 1]

        r_high = state["r_high"]
        r_low = state["r_low"]

        # --- Breakout Execution ---
        if h4_bias == 1: # Bullish Bias -> LONG entries only
            if prev_close > r_high:
                # Trigger LONG
                state["trade_taken_today"] = True
                entry_price = close_t
                sl_price = r_low
                sl_dist = entry_price - sl_price

                # Safety buffer: Min SL distance (0.1% of price)
                min_sl = entry_price * 0.001
                if sl_dist < min_sl:
                    sl_dist = min_sl
                    sl_price = entry_price - sl_dist

                tp_price = entry_price + 2.0 * sl_dist  # Strict 1:2 Risk-to-Reward

                # Risk sizing: 2.5% equity per trade
                risk_amount = equity * 0.025
                lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                logger.info(f"[LondonContinuation-{symbol}] BUY signal — Breakout of {r_high:.2f} | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"LondonContinuation_{symbol}_M5_LONG",
                    timeframe="M5",
                )

        elif h4_bias == -1: # Bearish Bias -> SHORT entries only
            if prev_close < r_low:
                # Trigger SHORT
                state["trade_taken_today"] = True
                entry_price = close_t
                sl_price = r_high
                sl_dist = sl_price - entry_price

                # Safety buffer: Min SL distance (0.1% of price)
                min_sl = entry_price * 0.001
                if sl_dist < min_sl:
                    sl_dist = min_sl
                    sl_price = entry_price + sl_dist

                tp_price = entry_price - 2.0 * sl_dist  # Strict 1:2 Risk-to-Reward

                # Risk sizing: 2.5% equity per trade
                risk_amount = equity * 0.025
                lot_size = risk_amount / (sl_dist * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                logger.info(f"[LondonContinuation-{symbol}] SELL signal — Breakout of {r_low:.2f} | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                return TradeSignal(
                    signal="SELL",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"LondonContinuation_{symbol}_M5_SHORT",
                    timeframe="M5",
                )

        return None
