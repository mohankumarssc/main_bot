# Comprehensive Strategy Status & Mapping Report

This report provides a complete breakdown of all strategies from the `Master_Backtest_Registry.xlsx` spreadsheet and their deployment status inside the live trading bot configuration (`optimized_config.json`) and Custom Python Strategy plugins.

## 🟢 Section 1: Active / Deployed Strategies
These strategies are actively running in the live bot. They are loaded either from `optimized_config.json` or as custom python strategy plugins:

| Row | Symbol | TF | Strategy Name | Trades | Win Rate | Net Profit | Max DD | Deployment Method | Rule Name | Notes |
| :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- | :--- | :--- |
| 2 | XAUUSD | M30 | M30 Range Low Vol Day Trading (SMAxRSI) | 485 | 37.94% | $2139.01 | -40.23% | JSON Config Rule | `XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1` |  |
| 4 | XAUUSD | M30 | M30 Range High Vol Day Trading (ATRxRSI) | 21 | 42.86% | $138.81 | -12.37% | JSON Config Rule | `XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1` |  |
| 8 | BTCUSD | M30 | M30 Range High Vol Day Trading (ATRxMACD) | 48 | 35.42% | $15.88 | -4.19% | JSON Config Rule | `BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1` |  |
| 22 | BTCUSD | M5 | M5 Range Low Vol Scalping (MeanRev) - RAW | 14654 | 35.80% | $9365.23 | -16.62% | JSON Config Rule | `BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1` |  |
| 24 | XAUUSD | M5 | The Mechanical 4-Hour Range Framework | 260 | 40.00% | $2692.04 | -18.37% | Custom Strategy Plugin | `NYRange_XAUUSD_M5_LONG/SHORT` |  |
| 25 | BTCUSD | M5 | The Mechanical 4-Hour Range Framework | 523 | 35.56% | $-114.96 | -64.49% | Custom Strategy Plugin | `NYRange_BTCUSD_M5_LONG/SHORT` | ⚠️ Discrepancy: Running in code plugin for BTCUSD, but backtest was unprofitable (Row 25 is NON-DEPLOYED). |
| 28 | XAUUSD | H1 | Precision Price Action: 3-Step Profit Formula | 22 | 45.45% | $1036.86 | -9.73% | Custom Strategy Plugin | `PPA_XAUUSD_H1_LONG/SHORT` |  |
| 29 | BTCUSD | H1 | Precision Price Action: 3-Step Profit Formula | 70 | 54.29% | $3951.00 | -5.1% | Custom Strategy Plugin | `PPA_BTCUSD_H1_LONG/SHORT` |  |
| 36 | XAUUSD | H1 | Mastering Gold: The Three Pillar Strategy for 2026 | 115 | 50.43% | $1087.27 | -15.23% | Custom Strategy Plugin | `Gold3P_XAUUSD_H1_LONG` |  |
| 38 | BTCUSD | H1 | Mastering Gold: The Three Pillar Strategy for 2026 | 169 | 36.69% | $-203.40 | -49.29% | Custom Strategy Plugin | `Gold3P_BTCUSD_H1_LONG` | ⚠️ Discrepancy: Running in code plugin for BTCUSD, but backtest was unprofitable (Row 38 is NON-DEPLOYED). |
| 40 | BTCUSD | M15 (Weekly/Daily/H4/H1 filters) | The Multi-Time Frame Crypto Trend Trading Strategy | 132 | 44.70% | $797.70 | -20.02% | Custom Strategy Plugin | `MTF_BTCUSD_M15_LONG/SHORT` |  |
| 41 | XAUUSD | M15 (Weekly/Daily/H4/H1 filters) | The Multi-Time Frame Crypto Trend Trading Strategy | 114 | 50.00% | $1797.61 | -20.06% | Custom Strategy Plugin | `MTF_XAUUSD_M15_LONG/SHORT` |  |
| 56 | BTCUSD | M5/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) | 440 | 11.82% | $785.49 | -9.33% | Custom Strategy Plugin | `AMT2_BTCUSD_M1_LONG/SHORT` |  |
| 57 | XAUUSD | M5/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) | 698 | 9.46% | $359.15 | -12.6% | Custom Strategy Plugin | `AMT2_XAUUSD_M1_LONG/SHORT` |  |

## 🔵 Section 2: Mined / Automated Production Rules (Active in Bot but NOT in Registry)
These are optimized rules that were generated and enabled in `optimized_config.json` but have not been logged in the Excel sheet registry:

| Symbol | TF | Style | Regime | Rule Name | Trades | Win Rate | Net Profit | Max DD |
| :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| BTCUSD | M1 | SCALPING | RANGE_HIGH_VOL | `BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2` | 0 | 0.00% | $0.00 | 0.0% |
| BTCUSD | M30 | DAY_TRADING | TREND_LOW_VOL | `BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1` | 0 | 0.00% | $0.00 | 0.0% |
| BTCUSD | H1 | SWING_TRADING | TREND_HIGH_VOL | `BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2` | 0 | 0.00% | $0.00 | 0.0% |
| XAUUSD | H4 | SWING_TRADING | TREND_LOW_VOL | `XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2` | 0 | 0.00% | $0.00 | 0.0% |
| XAUUSD | H4 | SWING_TRADING | TREND_HIGH_VOL | `XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2` | 0 | 0.00% | $0.00 | 0.0% |
| XAUUSD | H4 | SWING_TRADING | RANGE_LOW_VOL | `XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2` | 0 | 0.00% | $0.00 | 0.0% |
| XAUUSD | H4 | SWING_TRADING | TREND_HIGH_VOL | `XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2` | 0 | 0.00% | $0.00 | 0.0% |

## 🟡 Section 3: Deployable but NOT Added to Bot Config
These strategies have positive expectancy in historical backtests and are marked as ACTIVE/Deployed in the registry, but they are NOT currently active in the bot config:

| Row | Symbol | TF | Strategy Name | Trades | Win Rate | Net Profit | Max DD | Registry Status |
| :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| 3 | XAUUSD | M30 | M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter | 380 | 38.42% | $1860.81 | -27.68% | ACTIVE (H4 Filter - Deployed) |
| 9 | BTCUSD | M30 | M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter | 29 | 37.93% | $13.90 | -4.2% | ACTIVE (H4 Filter - Deployed) |
| 13 | BTCUSD | M30 | M30 Range High Vol Day Trading (Mom) - RAW | 17 | 76.47% | $213.02 | -2.28% | ACTIVE (RAW - Deployed) |
| 16 | XAUUSD | M15 | M15 Range Low Vol Day Trading (ATRxSMA) - RAW | 3614 | 35.06% | $2330.51 | -60.83% | ACTIVE (RAW - Deployed) |
| 17 | XAUUSD | M15 | M15 Range Low Vol Day Trading (ATRxSMA) + H1 Filter | 2402 | 35.76% | $2172.74 | -29.19% | ACTIVE (H1 Filter - Deployed) |
| 20 | XAUUSD | M5 | M5 Range Low Vol Scalping (MeanRev) - RAW | 9429 | 34.57% | $2817.77 | -42.09% | ACTIVE (RAW - Deployed) |
| 21 | XAUUSD | M5 | M5 Range Low Vol Scalping (MeanRev) + M30 Filter | 5597 | 35.04% | $3154.34 | -28.79% | ACTIVE (M30 Filter - Deployed) |
| 23 | BTCUSD | M5 | M5 Range Low Vol Scalping (MeanRev) + M30 Filter | 8386 | 35.68% | $5344.54 | -18.56% | ACTIVE (M30 Filter - Deployed) |
| 33 | BTCUSD | M5 | Session-Based Strategy (London Continuation) | 327 | 41.59% | $2182.60 | -21.02% | ACTIVE (Deployed/Deployable) |
| 54 | BTCUSD | M5/M1 | AMT & Order Flow: Model 1 (Trend-Following) | 29 | 20.69% | $14.73 | -1.49% | ACTIVE (Deployed/Deployable) |
| 55 | XAUUSD | M5/M1 | AMT & Order Flow: Model 1 (Trend-Following) | 25 | 20.00% | $25.07 | -1.99% | ACTIVE (Deployed/Deployable) |
| 58 | BTCUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Scaled) | 572 | 11.19% | $498.62 | -12.45% | ACTIVE (Deployed/Deployable) |
| 59 | BTCUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Standard) | 93 | 8.60% | $83.97 | -7.43% | ACTIVE (Deployed/Deployable) |
| 60 | XAUUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Scaled) | 847 | 9.80% | $317.35 | -16.92% | ACTIVE (Deployed/Deployable) |
| 61 | XAUUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Standard) | 169 | 4.73% | $24.78 | -7.82% | ACTIVE (Deployed/Deployable) |
| 62 | BTCUSD | H1 | H1 Range High Vol Day Trading (ATRxMACD) + H4 Filter | 11 | 45.45% | $9.40 | -4.27% | ACTIVE (H4 Filter - Deployed) |

## 🔴 Section 4: Inactive / Non-Deployed Strategies
These strategies are unprofitable, retired, or had excessive drawdown, and are NOT deployed:

| Row | Symbol | TF | Strategy Name | Trades | Win Rate | Net Profit | Max DD | Registry Status / Reason |
| :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| 5 | XAUUSD | M30 | M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter | 0 | 0.00% | $0.00 | 0.0% | NON-DEPLOYED (Over-blocked by filter) |
| 6 | BTCUSD | M30 | M30 Range Low Vol Day Trading (VOLUxATRxMACD) | 1467 | 34.22% | $-179.50 | -66.9% | NON-DEPLOYED (Unprofitable) |
| 7 | BTCUSD | M30 | M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter | 1146 | 34.12% | $-242.22 | -67.64% | NON-DEPLOYED (Unprofitable) |
| 10 | XAUUSD | M30 | M30 Range High Vol Swing (Mom) - RAW | 709 | 43.30% | $-70.50 | -51.74% | NON-DEPLOYED (Retired) |
| 11 | XAUUSD | M30 | M30 Range High Vol Swing (Mom) - Standard Safeguards | 632 | 65.82% | $-1000.00 | -96.43% | NON-DEPLOYED (Safeguard Churn) |
| 12 | XAUUSD | M30 | M30 Range High Vol Swing (Mom) - Hyper Safeguards | 1407 | 79.25% | $-1000.00 | -96.08% | NON-DEPLOYED (Safeguard Churn) |
| 14 | BTCUSD | M30 | M30 Range High Vol Day Trading (Mom) - Standard Safeguards | 23 | 69.57% | $4.53 | -3.48% | NON-DEPLOYED (Safeguard Churn) |
| 15 | BTCUSD | M30 | M30 Range High Vol Day Trading (Mom) - Hyper Safeguards | 33 | 81.82% | $21.37 | -4.48% | NON-DEPLOYED (Safeguard Churn) |
| 18 | BTCUSD | M15 | M15 Trend Low Vol Day Trading (ATRxSMAxMACD) - RAW | 3670 | 33.11% | $-1000.00 | -96.65% | NON-DEPLOYED (Blown / Negative Expectancy) |
| 19 | BTCUSD | M15 | M15 Trend Low Vol Day Trading (ATRxSMAxMACD) + H1 Filter | 2775 | 32.76% | $-1000.00 | -96.21% | NON-DEPLOYED (Blown / Negative Expectancy) |
| 26 | BTCUSD | M1 | The Order Flow & AMT Framework (Fabio Valentino) | 729 | 36.90% | $-116.62 | -33.62% | NON-DEPLOYED (Unprofitable) |
| 27 | XAUUSD | M1 | The Order Flow & AMT Framework (Fabio Valentino) | 673 | 43.83% | $561.48 | -39.11% | NON-DEPLOYED (High Drawdown) |
| 30 | XAUUSD | H4 | Fibonacci and Pullback Trading | 141 | 38.30% | $-1000.00 | -101.66% | NON-DEPLOYED (Blown / Whipsaw) |
| 31 | BTCUSD | H4 | Fibonacci and Pullback Trading | 129 | 31.78% | $-1000.00 | -95.38% | NON-DEPLOYED (Blown / Whipsaw) |
| 32 | XAUUSD | M5 | Session-Based Strategy (London Continuation) | 237 | 33.76% | $-92.84 | -41.25% | NON-DEPLOYED (Unprofitable) |
| 34 | XAUUSD | M5 | Market Structure Scalping: Price Action & Trend Confirmation | 3034 | 33.98% | $1832.00 | -36.56% | NON-DEPLOYED (High Trade Churn) |
| 35 | BTCUSD | M5 | Market Structure Scalping: Price Action & Trend Confirmation | 4405 | 34.35% | $670.00 | -57.08% | NON-DEPLOYED (High Drawdown) |
| 37 | XAUUSD | M5 | Mastering Gold: The Three Pillar Strategy for 2026 | 1032 | 36.43% | $-1000.00 | -95.33% | NON-DEPLOYED (Blown / Noise) |
| 39 | BTCUSD | M5 | Mastering Gold: The Three Pillar Strategy for 2026 | 1082 | 36.41% | $-1000.00 | -95.24% | NON-DEPLOYED (Blown / Noise) |
| 42 | BTCUSD | H1 | Smart Money Concepts (SMC) | 224 | 33.04% | $-194.59 | -41.37% | NON-DEPLOYED (Unprofitable) |
| 43 | XAUUSD | H1 | Smart Money Concepts (SMC) | 149 | 30.20% | $-394.13 | -53.94% | NON-DEPLOYED (Unprofitable) |
| 44 | BTCUSD | M15 | Breakout Trading | 1729 | 32.33% | $-612.36 | -89.81% | NON-DEPLOYED (Unprofitable) |
| 45 | XAUUSD | M15 | Breakout Trading | 1409 | 34.71% | $526.24 | -68.09% | NON-DEPLOYED (High Drawdown) |
| 46 | BTCUSD | M15 | MA / Mean Reversion | 960 | 24.69% | $-1000.00 | -96.35% | NON-DEPLOYED (Blown Account) |
| 47 | XAUUSD | M15 | MA / Mean Reversion | 624 | 19.55% | $-1000.00 | -95.45% | NON-DEPLOYED (Blown Account) |
| 48 | BTCUSD | M15 | Support & Resistance Bounces | 1750 | 31.89% | $-846.90 | -88.19% | NON-DEPLOYED (Unprofitable) |
| 49 | XAUUSD | M15 | Support & Resistance Bounces | 1185 | 32.32% | $-787.82 | -91.08% | NON-DEPLOYED (Unprofitable) |
| 50 | BTCUSD | M15 | Indicator Overload (BB+RSI+MACD) | 0 | 0.00% | $0.00 | 0.0% | NON-DEPLOYED (No setups triggered) |
| 51 | XAUUSD | M15 | Indicator Overload (BB+RSI+MACD) | 0 | 0.00% | $0.00 | 0.0% | NON-DEPLOYED (No setups triggered) |
| 52 | BTCUSD | M5 | 9 and 15 EMA Scalping Strategy | 1323 | 34.85% | $670.86 | -35.72% | NON-DEPLOYED (High Drawdown) |
| 53 | XAUUSD | M5 | 9 and 15 EMA Scalping Strategy | 1147 | 33.13% | $-433.75 | -50.88% | NON-DEPLOYED (Unprofitable) |