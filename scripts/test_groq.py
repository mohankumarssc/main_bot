import os
import sys
from pathlib import Path

# Ensure the trading_agents directory is on path
BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from agents.gemini_regime_router import ask_gemini

# Mock snapshots and config
mock_snapshot = {
    "XAUUSD": {"total_trades_24h": 0, "win_rate_pct": 0, "total_pnl_usd": 0},
    "BTCUSD": {"total_trades_24h": 0, "win_rate_pct": 0, "total_pnl_usd": 0},
    "DXY": {"total_trades_24h": 0, "win_rate_pct": 0, "total_pnl_usd": 0}
}
mock_config = {
    "XAUUSD": {"risk_level": "MEDIUM"},
    "BTCUSD": {"risk_level": "LOW"},
    "DXY": {"risk_level": "LOW"}
}

print("Initiating test call to Groq Llama 3.3 70B...")
result = ask_gemini(mock_snapshot, mock_config)
print("\nTest Result Status:", result.get("status"))
print("Decisions generated:")
import json
print(json.dumps(result.get("decisions", {}), indent=2))
