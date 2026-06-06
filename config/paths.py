# config/paths.py
# Single source of truth for all file locations
# Change paths here → updates everywhere

import os

ROOT = "C:/Users/sanaskri/Desktop/main_bot"

PATHS = {
    # Data
    "historical_data": f"{ROOT}/data/historical",
    "databases":       f"{ROOT}/data/databases",
    "live_data":       f"{ROOT}/data/live",
    
    # Databases
    "btc_db":  f"{ROOT}/data/databases/trading_bot_data_BTCUSD.db",
    "xau_db":  f"{ROOT}/data/databases/trading_bot_data_XAUUSD.db",
    "dxy_db":  f"{ROOT}/data/databases/trading_bot_data_DXY.db",
    
    # Config
    "trading_params":    f"{ROOT}/config/trading_params.json",
    "strategy_config":   f"{ROOT}/config/strategy_config.json",
    "optimized_config_router":  f"{ROOT}/config/optimized_config.json",
    "optimized_config":  f"{ROOT}/data/live/optimized_config.json",
    "news_sentiment":    f"{ROOT}/data/live/news_sentiment.json",
    "env_file":          f"{ROOT}/.env",
    
    # Logs
    "trading_log":  f"{ROOT}/logs/trading.log",
    "agent_log":    f"{ROOT}/logs/agent.log",
    "error_log":    f"{ROOT}/logs/error.log",
    
    # Reports
    "daily_reports":    f"{ROOT}/reports/daily",
    "backtest_reports": f"{ROOT}/reports/backtest",
    "analysis_reports": f"{ROOT}/reports/analysis",
    
    # Models
    "btc_model": f"{ROOT}/models/lightgbm_btcusd.pkl",
    "xau_model": f"{ROOT}/models/lightgbm_xauusd.pkl",
    
    # Strategies
    "deployed_strategies": f"{ROOT}/strategies/deployed",
    "backtest_results":    f"{ROOT}/strategies/backtest_results",
}

def get(key):
    return PATHS.get(key, f"PATH_NOT_FOUND:{key}")
