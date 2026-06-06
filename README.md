# AI Trading Bot — XAUUSD & BTCUSD

An autonomous AI-powered trading bot for XAUUSD and BTCUSD 
built on MetaTrader 5 via Exness broker.

## Architecture

- **6 AI Agents** running 24x7
- **Groq LLaMA 3.3 70B** for real-time regime routing
- **LightGBM** for pattern mining and signal generation
- **Dynamic position sizing** based on volatility regime
- **Smart trade manager** with ATR trailing stop + partial close + breakeven

## Project Structure

```
core/           — Main bot engine + regime router
agents/         — 6 AI agents (data, mining, risk, healer, dashboard, diagnostics)
strategies/     — Strategy definitions (deployed / testing / rejected)
data/           — Historical CSVs + live data + databases
config/         — Path config + trading parameters
scripts/        — Utility scripts (backtest, analysis, DB queries)
models/         — Trained LightGBM models
reports/        — Auto-generated performance reports
logs/           — Runtime logs
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your API keys

# Run the bot
python main.py
```

## Performance (Demo Account)
- Win Rate: 56-58% (120 verified trades)
- Profit Factor: 2.10 (BTC) / 2.47 (XAUUSD)
- Best regime: NORMAL volatility — 75% win rate on Gold

## ⚠️ Disclaimer
This bot is for educational and research purposes.
Trading involves substantial risk of loss.
