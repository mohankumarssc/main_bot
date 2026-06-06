"""
AMT Model 2: Mean-Reverting Failed Breakout
=============================================
M5/M1 strategy that detects balanced market ranges, identifies
failed breakouts (fakeouts), and trades the reversion to the
range's Point of Control (POC).  Runs 24/7 for both symbols.

Ported from: scratch/test_amt_order_flow.py (Model 2 branch)
"""

import logging
import datetime
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class AMTModel2Strategy(BaseStrategy):
    """AMT Model 2: 120-period range → fakeout detection → mean-reversion to POC."""

    def __init__(self):
        super().__init__()
        self._name = "AMT Model 2 (Mean-Reverting)"
        self._symbols = ["BTCUSD", "XAUUSD"]

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "current_day": None,
            "day_start_equity": 1000.0,
            "day_pnl": 0.0,
            "day_halt": False,
            "last_processed_time": None,
        }

    @staticmethod
    def _get_lvn_price(highs, lows, volumes, bins=5):
        """Compute Low Volume Node price from volume profile."""
        if len(highs) == 0:
            return 0.0
        min_p = min(lows)
        max_p = max(highs)
        if max_p == min_p:
            return min_p
        bin_width = (max_p - min_p) / bins
        bin_vols = np.zeros(bins)
        for i in range(bins):
            b_low = min_p + i * bin_width
            b_high = b_low + bin_width
            for h, l, v in zip(highs, lows, volumes):
                if h >= b_low and l <= b_high:
                    bin_vols[i] += v
        min_idx = int(np.argmin(bin_vols))
        return min_p + min_idx * bin_width + bin_width / 2

    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:

        # --- Load M5 data for range/structural indicators ---
        df_m5 = get_data_fn("M5")
        if df_m5 is None or len(df_m5) < 130:
            return None

        # --- Load M1 data for CVD and volume aggression ---
        df_m1 = get_data_fn("M1")
        if df_m1 is None or len(df_m1) < 30:
            return None

        if symbol not in self._state:
            self._state[symbol] = self._init_state(symbol)
        state = self._state[symbol]

        # Only process new M1 bars
        current_time = df_m1["time"].iloc[-1]
        if state["last_processed_time"] is not None and current_time <= state["last_processed_time"]:
            return None
        state["last_processed_time"] = current_time

        # --- Daily halt logic ---
        t_date = current_time.date() if hasattr(current_time, "date") else None
        if t_date is not None and t_date != state["current_day"]:
            state["current_day"] = t_date
            state["day_start_equity"] = equity
            state["day_pnl"] = 0.0
            state["day_halt"] = False

        if state["day_halt"]:
            return None

        # --- M5 indicators ---
        df_m5 = df_m5.copy()
        # 120-period rolling range
        df_m5["rolling_high_120"] = df_m5["high"].rolling(120).max()
        df_m5["rolling_low_120"] = df_m5["low"].rolling(120).min()
        df_m5["rolling_range_pct"] = (
            (df_m5["rolling_high_120"] - df_m5["rolling_low_120"])
            / (df_m5["rolling_low_120"] + 1e-9)
            * 100
        )

        # VWAP-based rolling POC
        df_m5["pv"] = df_m5["close"] * df_m5["volume"]
        df_m5["poc_est"] = df_m5["pv"].rolling(120).sum() / (df_m5["volume"].rolling(120).sum() + 1e-9)

        # M5 ATR
        close_m5 = df_m5["close"]
        hl = df_m5["high"] - df_m5["low"]
        hc = np.abs(df_m5["high"] - close_m5.shift())
        lc = np.abs(df_m5["low"] - close_m5.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df_m5["atr_m5"] = tr.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        # LVN of last 12 M5 candles (1 hour impulse)
        m5_highs = df_m5["high"].values
        m5_lows = df_m5["low"].values
        m5_vols = df_m5["volume"].values
        if len(m5_highs) >= 12:
            lvn = self._get_lvn_price(m5_highs[-12:], m5_lows[-12:], m5_vols[-12:])
        else:
            lvn = 0.0

        # Get latest M5 indicators
        m5_last = df_m5.iloc[-1]
        r_high = m5_last["rolling_high_120"]
        r_low = m5_last["rolling_low_120"]
        r_range = m5_last["rolling_range_pct"]
        poc_t = m5_last["poc_est"]

        if pd.isna(r_high) or pd.isna(r_low) or pd.isna(r_range):
            return None

        # --- M1 indicators ---
        df_m1 = df_m1.copy()
        df_m1["delta"] = df_m1["volume"] * np.sign(df_m1["close"] - df_m1["open"])
        df_m1["vol_ma"] = df_m1["volume"].rolling(20).mean()

        # M1 ATR
        close_m1 = df_m1["close"]
        hl_m1 = df_m1["high"] - df_m1["low"]
        hc_m1 = np.abs(df_m1["high"] - close_m1.shift())
        lc_m1 = np.abs(df_m1["low"] - close_m1.shift())
        tr_m1 = pd.concat([hl_m1, hc_m1, lc_m1], axis=1).max(axis=1)
        df_m1["atr_m1"] = tr_m1.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        m1_last = df_m1.iloc[-1]
        close_t = float(m1_last["close"])
        high_t = float(m1_last["high"])
        low_t = float(m1_last["low"])
        open_t = float(m1_last["open"])
        vol_t = float(m1_last["volume"])
        v_ma = float(m1_last["vol_ma"]) if not pd.isna(m1_last["vol_ma"]) else 1.0
        atr_t = float(m1_last["atr_m1"])

        # --- Strategy settings ---
        range_threshold = 2.0 if symbol == "BTCUSD" else 1.2
        tick_size = 10.0 if symbol == "BTCUSD" else 0.1

        # --- Market state ---
        is_balanced = r_range <= range_threshold
        is_aggressive = vol_t > 2.0 * v_ma

        if not is_balanced:
            return None  # Model 2 only trades in balanced ranges

        if not is_aggressive:
            return None  # Need volume aggression for entry

        # Fake breakout extremes (last 15 M1 bars)
        m1_tail = min(15, len(df_m1))
        fake_high = float(df_m1["high"].iloc[-m1_tail:].max())
        fake_low = float(df_m1["low"].iloc[-m1_tail:].min())

        # --- Fakeout detection on last 5 M5 bars ---
        m5_tail = min(5, len(df_m5))

        # Bullish Fake Breakout → Enter SHORT
        recent_m5_high = float(df_m5["high"].iloc[-m5_tail:].max())
        if recent_m5_high > r_high and close_t < r_high:
            # Retrace to LVN
            if high_t >= lvn and close_t < open_t:
                entry_price = close_t
                sl_price = fake_high - 2 * tick_size
                sl_dist = sl_price - entry_price
                if sl_dist < 1.0 * atr_t:
                    sl_dist = 1.0 * atr_t
                    sl_price = entry_price + sl_dist

                tp_price = poc_t
                if tp_price >= entry_price:
                    tp_price = entry_price - 1.5 * sl_dist

                risk_amt = equity * 0.005
                lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                max_units = (equity * 10.0) / (entry_price * contract_scale + 1e-9)
                lot_size = min(lot_size, max_units)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 4)

                logger.info(f"[AMT2-{symbol}] SELL — Failed upside breakout | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                return TradeSignal(
                    signal="SELL",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"AMT2_{symbol}_M1_SHORT",
                    timeframe="M1",
                )

        # Bearish Fake Breakout → Enter LONG
        recent_m5_low = float(df_m5["low"].iloc[-m5_tail:].min())
        if recent_m5_low < r_low and close_t > r_low:
            if low_t <= lvn and close_t > open_t:
                entry_price = close_t
                sl_price = fake_low + 2 * tick_size
                sl_dist = entry_price - sl_price
                if sl_dist < 1.0 * atr_t:
                    sl_dist = 1.0 * atr_t
                    sl_price = entry_price - sl_dist

                tp_price = poc_t
                if tp_price <= entry_price:
                    tp_price = entry_price + 1.5 * sl_dist

                risk_amt = equity * 0.005
                lot_size = risk_amt / (sl_dist * contract_scale + 1e-9)
                max_units = (equity * 10.0) / (entry_price * contract_scale + 1e-9)
                lot_size = min(lot_size, max_units)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 4)

                logger.info(f"[AMT2-{symbol}] BUY — Failed downside breakout | Entry={entry_price:.2f} SL={sl_price:.2f} TP={tp_price:.2f}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"AMT2_{symbol}_M1_LONG",
                    timeframe="M1",
                )

        return None
