import logging
import datetime
import numpy as np
import pandas as pd
from typing import Optional, Callable, Dict

from strategies.base_strategy import BaseStrategy, TradeSignal

logger = logging.getLogger("TradingBot")


class ForexSwingStrategy(BaseStrategy):
    """Forex Swing Trading strategy plugins discovered during walk-forward search."""

    def __init__(self):
        super().__init__()
        self._name = "Forex Swing Strategy"
        self._symbols = ["GBPUSD", "USDCAD", "AUDUSD", "USDJPY", "USDCHF", "NZDUSD", "EURUSD"]
        self._last_processed_time = {}

    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:

        if symbol not in self._symbols:
            return None

        # Use M15 timeframe as per the backtest optimal results
        df = get_data_fn("M15")
        if df is None or len(df) < 200:
            return None

        # Only process on a new candle close
        current_time = df["time"].iloc[-1]
        if symbol in self._last_processed_time and current_time <= self._last_processed_time[symbol]:
            return None
        self._last_processed_time[symbol] = current_time

        # Calculate indicators
        close_series = df["close"]
        high_series = df["high"]
        low_series = df["low"]
        
        # 1. SMA 50 and 200
        sma_50 = close_series.rolling(50).mean().iloc[-1]
        sma_200 = close_series.rolling(200).mean().iloc[-1]
        
        # 2. RSI 21
        delta = close_series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(21).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(21).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi_21 = (100 - (100 / (1 + rs))).fillna(50).iloc[-1]
        
        # 3. ATR 14
        hl = high_series - low_series
        hc = np.abs(high_series - close_series.shift())
        lc = np.abs(low_series - close_series.shift())
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        atr_14 = tr.rolling(14).mean().bfill().iloc[-1]
        
        close_last = close_series.iloc[-1]
        close_to_sma200 = close_last / sma_200
        close_to_sma50 = close_last / sma_50
        atr_ratio = atr_14 / close_last
        
        # Default TP/SL multipliers (Swing)
        tp_mult = 4.0
        sl_mult = 2.0

        # Sizing and Risk Sizing logic (fallback, main_bot overrides)
        risk_pct = 1.0  # 1% risk / trade
        probation_multiplier = 0.5 # starts at 0.5% due to ICSRS Stage 1 Probation
        risk_dollars = equity * (risk_pct / 100.0) * probation_multiplier

        if symbol in ["GBPUSD", "USDCAD", "EURUSD"]:
            # M30 Range High Vol Swing (Mom) - RAW_Buy
            # Condition: close_to_sma200 <= 1.012 and rsi_21 <= 45.88
            if close_to_sma200 <= 1.012 and rsi_21 <= 45.88:
                entry_price = close_last
                sl_price = entry_price - (atr_14 * sl_mult)
                tp_price = entry_price + (atr_14 * tp_mult)
                
                # Sizing
                sl_dist = entry_price - sl_price
                lot_size = risk_dollars / (sl_dist * 100000.0)
                lot_size = round(max(0.01, min(lot_size, 0.20)), 2)
                
                logger.info(f"[{self._name}-{symbol}] BUY Signal | Entry={entry_price:.5f} SL={sl_price:.5f} TP={tp_price:.5f} Lots={lot_size}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"Swing_{symbol}_M15_LONG",
                    timeframe="M15"
                )
                
        elif symbol in ["AUDUSD", "USDCHF", "NZDUSD"]:
            # Mined Swing Trading (SMAxATR) - RAW_Sell
            # Condition: close_to_sma50 <= 1.0138 and close_to_sma200 > 1.0061 and atr_ratio <= 0.0056
            if close_to_sma50 <= 1.0138 and close_to_sma200 > 1.0061 and atr_ratio <= 0.0056:
                entry_price = close_last
                sl_price = entry_price + (atr_14 * sl_mult)
                tp_price = entry_price - (atr_14 * tp_mult)
                
                # Sizing
                sl_dist = sl_price - entry_price
                lot_size = risk_dollars / (sl_dist * 100000.0)
                lot_size = round(max(0.01, min(lot_size, 0.20)), 2)
                
                logger.info(f"[{self._name}-{symbol}] SELL Signal | Entry={entry_price:.5f} SL={sl_price:.5f} TP={tp_price:.5f} Lots={lot_size}")
                return TradeSignal(
                    signal="SELL",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"Swing_{symbol}_M15_SHORT",
                    timeframe="M15"
                )

        elif symbol == "USDJPY":
            # M15 Range Low Vol Day Trading (ATRxSMA) - RAW_Buy
            # Condition: atr_ratio <= 0.001 and atr_ratio > 0.0004 and close_to_sma50 > 0.998
            if atr_ratio <= 0.001 and atr_ratio > 0.0004 and close_to_sma50 > 0.998:
                # Day trading multipliers
                tp_mult = 1.5
                sl_mult = 0.75
                entry_price = close_last
                sl_price = entry_price - (atr_14 * sl_mult)
                tp_price = entry_price + (atr_14 * tp_mult)
                
                # Sizing
                sl_dist = entry_price - sl_price
                # USDJPY has 100 yen pip, standard sizing
                lot_size = risk_dollars / (sl_dist * 1000.0)  # rough scaling for JPY
                lot_size = round(max(0.01, min(lot_size, 0.20)), 2)
                
                logger.info(f"[{self._name}-{symbol}] BUY Signal | Entry={entry_price:.5f} SL={sl_price:.5f} TP={tp_price:.5f} Lots={lot_size}")
                return TradeSignal(
                    signal="BUY",
                    entry_price=entry_price,
                    stop_loss=sl_price,
                    take_profit=tp_price,
                    lot_size=lot_size,
                    rule_name=f"Day_{symbol}_M15_LONG",
                    timeframe="M15"
                )

        return None

