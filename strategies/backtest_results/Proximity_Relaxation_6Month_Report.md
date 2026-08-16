# 📊 Comparative Proximity Relaxation Report (Last 6 Months)

This report evaluates the performance of the bot's mined strategies on **M15 timeframe** under strict conditions vs. allowing proximity checks (within 10% threshold) to trigger trades.

## Performance Comparison Table

Symbol | Mode | Trades | Win Rate % | Net Profit ($) | Max DD ($)
--- | --- | --- | --- | --- | ---
BTCUSD | Strict (Original) | 841 | 34.72 | -537.72 | 606.53
BTCUSD | Proximity-Relaxed (10% Margin) | 1047 | 34.48 | -601.71 | 683.4
XAUUSD | Strict (Original) | 401 | 32.42 | -341.09 | 737.25
XAUUSD | Proximity-Relaxed (10% Margin) | 481 | 32.02 | -423.87 | 730.1


*Simulated with starting balance of $1,000 and 0.01-0.10 lot sizing (ICSRS Stage 1 Probation risk of 0.5% per trade).*