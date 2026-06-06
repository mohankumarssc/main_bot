"""
Multi-Time Frame Crypto Trend Trading Strategy
================================================
M15 entry strategy that requires trend alignment across Weekly (EMA20),
Daily (EMA50), and H4 (EMA50) timeframes, then enters on H1 swing
structure breakout.  Partial TP at 1.5R, final TP at 3R.

Supports BTCUSD and XAUUSD.

Ported from: scratch/test_mtf_crypto_trend.py
"""

import logging
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class MTFTrendStrategy(BaseStrategy):
    """Multi-Time Frame Trend: Weekly/Daily/H4 alignment → H1 swing break → M15 entry."""

    def __init__(self):
        super().__init__()
        self._name = "MTF Crypto Trend"
        self._symbols = ["BTCUSD", "XAUUSD"]

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "last_h1_swing_high": None,
            "last_h1_swing_low": None,
            "last_m15_swing_high": None,
            "last_m15_swing_low": None,
            "last_processed_time": None,
        }

    def _compute_ema(self, series: pd.Series, span: int) -> pd.Series:
        return series.ewm(span=span, adjust=False).mean()

    def _detect_swings(self, highs: np.ndarray, lows: np.ndarray, w: int) -> tuple:
        """Detect swing highs and lows, returning propagated last values."""
        n = len(highs)
        last_sh = None
        last_sl = None

        for t in range(2 * w + 1, n):
            swing_idx = t - w

            # Check Swing High
            is_sh = True
            for k in range(1, w + 1):
                if swing_idx - k < 0 or swing_idx + k >= n:
                    is_sh = False
                    break
                if highs[swing_idx] < highs[swing_idx - k] or highs[swing_idx] < highs[swing_idx + k]:
                    is_sh = False
                    break
            if is_sh:
                last_sh = float(highs[swing_idx])

            # Check Swing Low
            is_sl = True
            for k in range(1, w + 1):
                if swing_idx - k < 0 or swing_idx + k >= n:
                    is_sl = False
                    break
                if lows[swing_idx] > lows[swing_idx - k] or lows[swing_idx] > lows[swing_idx + k]:
                    is_sl = False
                    break
            if is_sl:
                last_sl = float(lows[swing_idx])

        return last_sh, last_sl

    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:

        # --- Load all required timeframes ---
        df_m15 = get_data_fn("M15")
        df_h1 = get_data_fn("H1")
        df_h4 = get_data_fn("H4")

        if df_m15 is None or len(df_m15) < 50:
            return None
        if df_h1 is None or len(df_h1) < 50:
            return None
        if df_h4 is None or len(df_h4) < 50:
            return None

        if symbol not in self._state:
            self._state[symbol] = self._init_state(symbol)
        state = self._state[symbol]

        # Only process new M15 bars
        current_time = df_m15["time"].iloc[-1]
        if state["last_processed_time"] is not None and current_time <= state["last_processed_time"]:
            return None
        state["last_processed_time"] = current_time

        # --- Compute ATR on M15 ---
        close_col = df_m15["close"]
        hl = df_m15["high"] - df_m15["low"]
        hc = np.abs(df_m15["high"] - close_col.shift())
        lc = np.abs(df_m15["low"] - close_col.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df_m15 = df_m15.copy()
        df_m15["atr"] = tr.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        # --- Weekly trend: resample H1 to Weekly, close vs EMA20 ---
        df_h1_c = df_h1.copy()
        df_h1_c = df_h1_c.set_index("time")
        df_1w = df_h1_c["close"].resample("W").last().dropna()
        if len(df_1w) < 21:
            return None
        w_ema20 = self._compute_ema(df_1w, 20).iloc[-1]
        w_close = df_1w.iloc[-1]
        w_trend = 1 if w_close > w_ema20 else -1

        # --- Daily trend: resample H1 to Daily, close vs EMA50 ---
        df_1d = df_h1_c["close"].resample("1D").last().dropna()
        if len(df_1d) < 51:
            return None
        d_ema50 = self._compute_ema(df_1d, 50).iloc[-1]
        d_close = df_1d.iloc[-1]
        d_trend = 1 if d_close > d_ema50 else -1

        # --- H4 trend: close vs EMA50 ---
        h4_ema50 = self._compute_ema(df_h4["close"], 50).iloc[-1]
        h4_close = df_h4["close"].iloc[-1]
        h4_trend = 1 if h4_close > h4_ema50 else -1

        # --- Check alignment ---
        if w_trend == 1 and d_trend == 1 and h4_trend == 1:
            align_direction = 1   # LONG only
        elif w_trend == -1 and d_trend == -1 and h4_trend == -1:
            align_direction = -1  # SHORT only
        else:
            return None  # No alignment

        # --- H1 swing detection ---
        h1_sh, h1_sl = self._detect_swings(
            df_h1["high"].values, df_h1["low"].values, w=5
        )
        state["last_h1_swing_high"] = h1_sh
        state["last_h1_swing_low"] = h1_sl

        # --- M15 swing detection (for SL placement) ---
        m15_sh, m15_sl = self._detect_swings(
            df_m15["high"].values, df_m15["low"].values, w=5
        )
        state["last_m15_swing_high"] = m15_sh
        state["last_m15_swing_low"] = m15_sl

        # --- Entry check on previous closed M15 bar ---
        prev_close = df_m15["close"].iloc[-2] if len(df_m15) >= 2 else None
        if prev_close is None:
            return None

        close_t = df_m15["close"].iloc[-1]
        atr_t = df_m15["atr"].iloc[-1]

        if align_direction == 1 and h1_sh is not None:
            # Upside break: M15 candle closes above last H1 swing high
            if prev_close > h1_sh:
                entry_price = close_t

                # SL: below recent M15 swing low
                sl_price = m15_sl if m15_sl is not None else (entry_price - 2 * atr_t)
                if sl_price >= entry_price:
                    sl_price = entry_price - 0.5 * atr_t

                # Buffer check: minimum risk
                min_risk = entry_price * 0.001
                if (entry_price - sl_price) < min_risk:
                    sl_price = entry_price - min_risk

                risk = entry_price - sl_price
                tp_price = entry_price + 3.0 * risk    # 3R Target
                tp_half = entry_price + 1.5 * risk     # 1.5R partial TP

                risk_amount = equity * 0.025
                lot_size = risk_amount / (risk * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                logger.info(f"[MTF-{symbol}] BUY signal — H1 Swing High broken | Entry={entry_price:.2f} SL={sl_price:.2f} TP1={tp_half:.2f} TP2={tp_price:.2f}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"MTF_{symbol}_M15_LONG",
                    timeframe="M15",
                    partial_tp_enabled=True,
                    partial_tp_price=tp_half,
                    partial_tp_pct=0.30,
                )

        elif align_direction == -1 and h1_sl is not None:
            # Downside break: M15 candle closes below last H1 swing low
            if prev_close < h1_sl:
                entry_price = close_t

                # SL: above recent M15 swing high
                sl_price = m15_sh if m15_sh is not None else (entry_price + 2 * atr_t)
                if sl_price <= entry_price:
                    sl_price = entry_price + 0.5 * atr_t

                min_risk = entry_price * 0.001
                if (sl_price - entry_price) < min_risk:
                    sl_price = entry_price + min_risk

                risk = sl_price - entry_price
                tp_price = entry_price - 3.0 * risk
                tp_half = entry_price - 1.5 * risk

                risk_amount = equity * 0.025
                lot_size = risk_amount / (risk * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                logger.info(f"[MTF-{symbol}] SELL signal — H1 Swing Low broken | Entry={entry_price:.2f} SL={sl_price:.2f} TP1={tp_half:.2f} TP2={tp_price:.2f}")
                return TradeSignal(
                    signal="SELL",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"MTF_{symbol}_M15_SHORT",
                    timeframe="M15",
                    partial_tp_enabled=True,
                    partial_tp_price=tp_half,
                    partial_tp_pct=0.30,
                )

        return None
