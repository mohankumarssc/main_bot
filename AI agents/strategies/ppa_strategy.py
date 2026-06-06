"""
Precision Price Action (PPA) — 3-Step Profit Formula
=====================================================
H1 strategy using market-structure swing detection, supply/demand zones,
and a strict ≥2.5 R:R filter.  Supports BTCUSD and XAUUSD.

Ported from: scratch/test_precision_price_action.py
"""

import logging
import numpy as np
import pandas as pd
from typing import Optional, Callable, List, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class PrecisionPriceAction(BaseStrategy):
    """Precision Price Action: swing detection → zone creation → zone retest entry."""

    def __init__(self):
        super().__init__()
        self._name = "Precision Price Action (PPA)"
        self._symbols = ["BTCUSD", "XAUUSD"]

        # Persistent state per symbol
        self._state: Dict[str, dict] = {}

    def _init_state(self, symbol: str) -> dict:
        return {
            "candidate_highs": [],
            "candidate_lows": [],
            "unvalidated_lows": [],
            "unvalidated_highs": [],
            "trend": 1,  # 1: Up, -1: Down
            "last_valid_low": None,
            "last_valid_high": None,
            "last_reversal_index": 0,
            "demand_zones": [],
            "supply_zones": [],
            "last_processed_time": None,
        }

    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:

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
        close = df["close"]
        hl = df["high"] - df["low"]
        hc = np.abs(df["high"] - close.shift())
        lc = np.abs(df["low"] - close.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        df = df.copy()
        df["atr"] = tr.ewm(alpha=1 / 14, min_periods=14).mean().bfill()

        closes = df["close"].values
        highs = df["high"].values
        lows = df["low"].values
        opens = df["open"].values
        atrs = df["atr"].values
        n = len(df)
        w = 5

        if n < 2 * w + 2:
            return None

        # Process only the latest bar
        t = n - 1
        close_t = closes[t]
        high_t = highs[t]
        low_t = lows[t]
        open_t = opens[t]
        atr_t = atrs[t]

        # --- SWING DETECTION at t-w ---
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
            ch_item = {"index": swing_idx, "price": highs[swing_idx]}
            state["candidate_highs"].append(ch_item)
            if state["candidate_lows"]:
                target_low = min(cl["price"] for cl in state["candidate_lows"])
                state["unvalidated_highs"].append({
                    "index": swing_idx,
                    "price": highs[swing_idx],
                    "target_low": target_low,
                })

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
            cl_item = {"index": swing_idx, "price": lows[swing_idx]}
            state["candidate_lows"].append(cl_item)
            if state["candidate_highs"]:
                target_high = max(ch["price"] for ch in state["candidate_highs"])
                state["unvalidated_lows"].append({
                    "index": swing_idx,
                    "price": lows[swing_idx],
                    "target_high": target_high,
                })

        # --- VALIDATE SWINGS ---
        still_lows = []
        for cl in state["unvalidated_lows"]:
            if close_t > cl["target_high"]:
                state["last_valid_low"] = cl
            else:
                still_lows.append(cl)
        state["unvalidated_lows"] = still_lows

        still_highs = []
        for ch in state["unvalidated_highs"]:
            if close_t < ch["target_low"]:
                state["last_valid_high"] = ch
            else:
                still_highs.append(ch)
        state["unvalidated_highs"] = still_highs

        # --- TREND REVERSALS ---
        if state["trend"] == 1 and state["last_valid_low"] is not None:
            if close_t < state["last_valid_low"]["price"]:
                state["trend"] = -1
                recent_highs = [ch for ch in state["candidate_highs"] if ch["index"] >= state["last_reversal_index"]]
                if recent_highs:
                    state["last_valid_high"] = max(recent_highs, key=lambda x: x["price"])
                state["last_reversal_index"] = t
                logger.info(f"[PPA-{symbol}] Trend → DOWNTREND (Broken Valid Low)")

        elif state["trend"] == -1 and state["last_valid_high"] is not None:
            if close_t > state["last_valid_high"]["price"]:
                state["trend"] = 1
                recent_lows = [cl for cl in state["candidate_lows"] if cl["index"] >= state["last_reversal_index"]]
                if recent_lows:
                    state["last_valid_low"] = min(recent_lows, key=lambda x: x["price"])
                state["last_reversal_index"] = t
                logger.info(f"[PPA-{symbol}] Trend → UPTREND (Broken Valid High)")

        # --- SUPPLY & DEMAND ZONE DETECTION ---
        if t >= 2:
            body_change = close_t - closes[t - 1]

            if body_change > 2.0 * atr_t and closes[t - 1] > opens[t - 1] and close_t > open_t:
                base_idx = t - 2
                if base_idx >= 0:
                    state["demand_zones"].append({
                        "zone_high": highs[base_idx],
                        "zone_low": lows[base_idx],
                        "origin_high": max(highs[t], highs[t - 1]),
                        "atr": atr_t,
                        "active": True,
                    })

            elif -body_change > 2.0 * atr_t and closes[t - 1] < opens[t - 1] and close_t < open_t:
                base_idx = t - 2
                if base_idx >= 0:
                    state["supply_zones"].append({
                        "zone_high": highs[base_idx],
                        "zone_low": lows[base_idx],
                        "origin_low": min(lows[t], lows[t - 1]),
                        "atr": atr_t,
                        "active": True,
                    })

        # Invalidate broken zones
        for dz in state["demand_zones"]:
            if dz["active"] and close_t < dz["zone_low"]:
                dz["active"] = False
        for sz in state["supply_zones"]:
            if sz["active"] and close_t > sz["zone_high"]:
                sz["active"] = False

        # Prune old zones (keep max 20 active)
        state["demand_zones"] = [dz for dz in state["demand_zones"] if dz["active"]][-20:]
        state["supply_zones"] = [sz for sz in state["supply_zones"] if sz["active"]][-20:]

        # Prune old swings (keep max 100)
        state["candidate_highs"] = state["candidate_highs"][-100:]
        state["candidate_lows"] = state["candidate_lows"][-100:]

        # --- TRADE EXECUTION CHECKS ---
        if state["trend"] == 1:  # UPTREND → buy from demand zones
            for dz in state["demand_zones"]:
                if dz["active"]:
                    if low_t <= dz["zone_high"] and close_t >= dz["zone_low"]:
                        entry = dz["zone_high"]
                        sl = dz["zone_low"] - 0.1 * dz["atr"]
                        tp = dz["origin_high"]

                        risk = entry - sl
                        reward = tp - entry

                        if risk > 0 and reward / risk >= 2.5:
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (risk * contract_scale + 1e-9)
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                            dz["active"] = False
                            logger.info(f"[PPA-{symbol}] BUY signal — Demand Zone retest | Entry={entry:.2f} SL={sl:.2f} TP={tp:.2f} R:R={reward/risk:.1f}")
                            return TradeSignal(
                                signal="BUY",
                                entry_price=entry,
                                stop_loss=sl,
                                take_profit=tp,
                                lot_size=lot_size,
                                rule_name=f"PPA_{symbol}_H1_LONG",
                                timeframe="H1",
                            )

        elif state["trend"] == -1:  # DOWNTREND → sell from supply zones
            for sz in state["supply_zones"]:
                if sz["active"]:
                    if high_t >= sz["zone_low"] and close_t <= sz["zone_high"]:
                        entry = sz["zone_low"]
                        sl = sz["zone_high"] + 0.1 * sz["atr"]
                        tp = sz["origin_low"]

                        risk = sl - entry
                        reward = entry - tp

                        if risk > 0 and reward / risk >= 2.5:
                            risk_amount = equity * 0.025
                            lot_size = risk_amount / (risk * contract_scale + 1e-9)
                            lot_size = round(max(0.01, min(lot_size, 0.10)), 2)

                            sz["active"] = False
                            logger.info(f"[PPA-{symbol}] SELL signal — Supply Zone retest | Entry={entry:.2f} SL={sl:.2f} TP={tp:.2f} R:R={reward/risk:.1f}")
                            return TradeSignal(
                                signal="SELL",
                                entry_price=entry,
                                stop_loss=sl,
                                take_profit=tp,
                                lot_size=lot_size,
                                rule_name=f"PPA_{symbol}_H1_SHORT",
                                timeframe="H1",
                            )

        return None
