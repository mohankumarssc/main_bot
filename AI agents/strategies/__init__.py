"""
Strategy Plugin Auto-Discovery
================================
Imports all strategy modules and exposes get_all_strategies().
"""

import logging
from typing import List

from strategies.base_strategy import BaseStrategy

logger = logging.getLogger("TradingBot")


def get_all_strategies() -> List[BaseStrategy]:
    """Discover and instantiate all custom strategy plugins."""
    strategies: List[BaseStrategy] = []

    try:
        from strategies.ppa_strategy import PrecisionPriceAction
        strategies.append(PrecisionPriceAction())
    except Exception as e:
        logger.error(f"Failed to load PPA strategy: {e}")

    try:
        from strategies.ny_range_strategy import NYRangeStrategy
        strategies.append(NYRangeStrategy())
    except Exception as e:
        logger.error(f"Failed to load NY Range strategy: {e}")

    try:
        from strategies.mastering_gold_strategy import MasteringGoldStrategy
        strategies.append(MasteringGoldStrategy())
    except Exception as e:
        logger.error(f"Failed to load Mastering Gold strategy: {e}")

    try:
        from strategies.mtf_trend_strategy import MTFTrendStrategy
        strategies.append(MTFTrendStrategy())
    except Exception as e:
        logger.error(f"Failed to load MTF Trend strategy: {e}")

    try:
        from strategies.london_continuation_strategy import LondonContinuationStrategy
        strategies.append(LondonContinuationStrategy())
    except Exception as e:
        logger.error(f"Failed to load London Continuation strategy: {e}")

    try:
        from strategies.amt_model2_strategy import AMTModel2Strategy
        strategies.append(AMTModel2Strategy())
    except Exception as e:
        logger.error(f"Failed to load AMT Model 2 strategy: {e}")

    try:
        from strategies.forex_swing_strategy import ForexSwingStrategy
        strategies.append(ForexSwingStrategy())
    except Exception as e:
        logger.error(f"Failed to load Forex Swing strategy: {e}")

    logger.info(f"📦 Loaded {len(strategies)} custom strategy plugins: {[s.name for s in strategies]}")
    return strategies
