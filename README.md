# 🤖 AI Trading Bot — XAUUSD & BTCUSD

Autonomous AI trading bot for XAUUSD and BTCUSD on MetaTrader 5 (Exness).

## Performance (120 verified demo trades)
| Symbol | Win Rate | Profit Factor | Target Regime |
|--------|----------|---------------|---------------|
| BTCUSD | 56.7%    | 2.10          | Trend / High Volatility |
| XAUUSD | 58.3%    | 2.47          | Range / Low Volatility |

## Stack Architecture
* **Regime Router:** Groq LLaMA 3.3 70B (updates every 5 mins)
* **Signal Filter:** LightGBM classifier models
* **Execution:** MetaTrader 5 interface via Exness Terminal
* **Data Layer:** DuckDB + SQLite database tables

## Quick Start
```bash
pip install -r requirements.txt
cp .env.example .env   # Fill in API keys & accounts
python core/main_bot.py
```

## Smart Git Operations
The workspace uses a smart **GitHub Developer Agent** script (`scripts/github_agent.py`) to manage commits safely.

### General Workflows
```bash
# Auto-detect changes, review code, and push to 'dev' branch (interactive):
python scripts/github_agent.py

# Bypasses prompt (for automated schedules pushing to 'dev'):
python scripts/github_agent.py --yes

# Perform code review dry-run (no commit/push):
python scripts/github_agent.py --review

# Pull remote changes & rebase dev:
python scripts/github_agent.py --pull
```

### Stable Releases & Tags
We use **`dev`** as our work-in-progress branch, and **`main`** as our tested stable branch.
To merge dev -> main, auto-tag strategies, and push to GitHub:
```bash
python scripts/github_agent.py --release
```

### Auto-Rollback
If a push breaks your system, rollback the last commit safely (runs `git revert HEAD` and pushes):
```bash
python scripts/github_agent.py --rollback
```
