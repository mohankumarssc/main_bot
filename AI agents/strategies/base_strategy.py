"""
Strategy Plugin Framework — Base Classes
=========================================
All custom trading strategies inherit from BaseStrategy.
Each strategy is stateful (persists across iterations) and returns
a TradeSignal when conditions are met.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Callable

import pandas as pd

logger = logging.getLogger("TradingBot")


@dataclass
class TradeSignal:
    """A signal returned by a custom strategy plugin."""
    signal: str            # 'BUY' or 'SELL'
    entry_price: float
    stop_loss: float
    take_profit: float
    lot_size: float        # Suggested lot size (bot may override)
    rule_name: str         # Unique strategy identifier for logging
    timeframe: str         # Primary timeframe used (e.g. 'H1', 'M5')
    # Optional partial-TP fields
    partial_tp_enabled: bool = False
    partial_tp_price: float = 0.0     # TP1 price (close partial_pct% here)
    partial_tp_pct: float = 0.30      # Fraction to close at TP1 (default 30%)


class BaseStrategy(ABC):
    """Abstract base class for all custom strategy plugins."""

    def __init__(self):
        self._name: str = "BaseStrategy"
        self._symbols: List[str] = []

    @property
    def name(self) -> str:
        return self._name

    @property
    def symbols(self) -> List[str]:
        return self._symbols

    @abstractmethod
    def check_signal(
        self,
        symbol: str,
        get_data_fn: Callable[[str], Optional[pd.DataFrame]],
        equity: float,
        contract_scale: float,
    ) -> Optional[TradeSignal]:
        """
        Evaluate entry conditions for *symbol* and return a TradeSignal
        if conditions are met, else None.

        Parameters
        ----------
        symbol : str
            The trading symbol (e.g. 'BTCUSD', 'XAUUSD').
        get_data_fn : callable
            A function that accepts a timeframe string ('M1', 'M5', 'M15',
            'M30', 'H1', 'H4') and returns a pandas DataFrame with columns:
            open, high, low, close, volume, time.  Returns None on failure.
        equity : float
            Current account equity in USD.
        contract_scale : float
            Contract multiplier (100.0 for XAUUSD, 1.0 for BTCUSD).

        Returns
        -------
        TradeSignal or None
        """
        ...
