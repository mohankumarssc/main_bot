"""
Mastering Gold: The Three Pillar Strategy for 2026
====================================================
H1 strategy for XAUUSD using swing detection, Fibonacci retracement,
Fair Value Gap (FVG) alignment, and partial take-profit management.

Ported from: scratch/test_mastering_gold.py
"""

import logging
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class MasteringGoldStrategy(BaseStrategy):
    """Mastering Gold: swing highs/lows → Fib 50% → FVG alignment → partial TP."""

    def __init__(self):
        super().__init__()
        self._name = "Mastering Gold: Three Pillar"
        self._symbols = ["XAUUSD"]   # BTCUSD removed Aug 2026: -$780 loss in 4-month backtest (21.9% win rate)

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "candidate_highs": [],
            "candidate_lows": [],
            "active_setup": None,
            "last_processed_time": None,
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

        df = get_data_fn("H1")
        if df is None or len(df) < 30:
            return None

        if symbol not in self._state:
            self._state[symbol] = self._init_state(symbol)
        state = self._state[symbol]

        # Only process new bars
        current_time = df["time"].iloc[-1]
        if state["last_processed_time"] is not None and current_time <= state["last_processed_time"]:
            return None
        state["last_processed_time"] = current_time

        # --- Compute ATR ---
        close_col = df["close"]
        hl = df["high"] - df["low"]
        hc = np.abs(df["high"] - close_col.shift())
        lc = np.abs(df["low"] - close_col.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df = df.copy()
        df["atr"] = tr.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        closes = df["close"].values
        highs = df["high"].values
        lows = df["low"].values
        opens = df["open"].values
        atrs = df["atr"].values
        n = len(df)
        w = 5  # Swing parameter for H1

        if n < 2 * w + 2:
            return None

        t = n - 1
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        atr_t = atrs[t]

        # --- Swing detection at t-w ---
        swing_idx = t - w
        if swing_idx < w:
            return None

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
            state["candidate_highs"].append({"index": swing_idx, "price": highs[swing_idx]})

            # Formulate Buy Setup (Long Only strategy)
            if state["candidate_lows"]:
                s_low = state["candidate_lows"][-1]
                s_high = highs[swing_idx]

                swing_range = s_high - s_low["price"]
                if swing_range > 0:
                    fib_50 = s_low["price"] + 0.50 * swing_range

                    # Scan for Bullish Fair Value Gaps (FVG) in the impulse move
                    best_fvg = None
                    scan_start = max(0, s_low["index"] + 2)
                    scan_end = min(swing_idx + 1, n)
                    for j in range(scan_start, scan_end):
                        if j - 2 >= 0 and j < n:
                            # Bullish FVG: candle j-2 high < candle j low, candle j-1 is bullish
                            if highs[j - 2] < lows[j] and closes[j - 1] > opens[j - 1]:
                                fvg_top = lows[j]
                                # FVG must be in discount zone (below Fib 50%) and above swing low
                                if fvg_top <= fib_50 and fvg_top > s_low["price"]:
                                    if best_fvg is None or fvg_top > best_fvg["fvg_top"]:
                                        best_fvg = {
                                            "fvg_top": fvg_top,
                                            "fvg_bottom": highs[j - 2],
                                        }

                    if best_fvg is not None:
                        # TP2: preceding resistance (swing high before the current swing low)
                        prev_highs = [ch for ch in state["candidate_highs"] if ch["index"] < s_low["index"]]
                        tp2 = prev_highs[-1]["price"] if prev_highs else (s_high + 1.0 * swing_range)

                        if tp2 <= s_high:
                            tp2 = s_high + 0.50 * swing_range

                        state["active_setup"] = {
                            "entry": best_fvg["fvg_top"],
                            "sl": s_low["price"] - 0.1 * atr_t,
                            "tp1": s_high,      # Partial TP (30%)
                            "tp2": tp2,          # Final TP (70%)
                            "setup_idx": t,
                        }
                        logger.info(f"[Gold3P-{symbol}] Setup formed: Entry={best_fvg['fvg_top']:.2f} SL={state['active_setup']['sl']:.2f} TP1={s_high:.2f} TP2={tp2:.2f}")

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
            state["candidate_lows"].append({"index": swing_idx, "price": lows[swing_idx]})
            # New swing low invalidates old setup
            state["active_setup"] = None

        # Prune old swings
        state["candidate_highs"] = state["candidate_highs"][-100:]
        state["candidate_lows"] = state["candidate_lows"][-100:]

        # --- Trigger active setup ---
        if state["active_setup"] is not None:
            setup = state["active_setup"]
            # Entry: price drops to tap the FVG top
            if low_t <= setup["entry"] and close_t >= setup["sl"]:
                entry_price = setup["entry"]
                sl_price = setup["sl"]
                tp1_price = setup["tp1"]
                tp2_price = setup["tp2"]

                risk = entry_price - sl_price
                if risk <= 0:
                    state["active_setup"] = None
                    return None

                risk_amount = equity * 0.025
                lot_size = risk_amount / (risk * contract_scale + 1e-9)
                lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                state["active_setup"] = None  # Consume setup

                logger.info(f"[Gold3P-{symbol}] BUY signal — FVG Retest | Entry={entry_price:.2f} SL={sl_price:.2f} TP1={tp1_price:.2f} TP2={tp2_price:.2f}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp2_price,          # Final target as main TP
                    lot_size=lot_size,
                    rule_name=f"Gold3P_{symbol}_H1_LONG",
                    timeframe="H1",
                    partial_tp_enabled=True,
                    partial_tp_price=tp1_price,     # Close 30% here
                    partial_tp_pct=0.30,
                )

        return None
