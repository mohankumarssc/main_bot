# Auction Market Theory (AMT) Strategy Analysis Report
Generated on: 2026-06-05 (Local Time: 2026-06-05 05:29:50)

This report provides an in-depth analysis of the backtest trade results for **BTCUSD** and **XAUUSD** across different Auction Market Theory (AMT) models.

## Performance Summary Table

| Strategy & Pair | Total Trades | Win Rate % | Net P&L ($) | Return % | Profit Factor | Max Drawdown % | Avg Trade ($) | Avg Duration |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **BTCUSD AMT Model 1** | 29 | 20.69% | $14.74 | 1.47% | 1.33 | -1.49% | $0.51 | 8.7 min |
| **BTCUSD AMT Model 2** | 440 | 11.82% | $785.44 | 78.54% | 1.67 | -9.33% | $1.79 | 28.0 min |
| **BTCUSD AMT Order Flow** | 125 | 8.80% | $-78.37 | -7.84% | 0.63 | -10.65% | $-0.63 | 13.5 min |
| **XAUUSD AMT Model 1** | 25 | 20.00% | $25.07 | 2.51% | 1.97 | -1.99% | $1.00 | 9.8 min |
| **XAUUSD AMT Model 2** | 698 | 9.46% | $359.10 | 35.91% | 1.33 | -12.60% | $0.51 | 18.9 min |
| **XAUUSD AMT Order Flow** | 125 | 8.00% | $4.42 | 0.44% | 1.03 | -6.59% | $0.04 | 16.2 min |

---

## Detailed Performance Breakdown

### BTCUSD AMT Model 1
- **Total Net Profit:** $14.74 (1.47% return on $1,000)
- **Profit Factor:** 1.33
- **Max Peak-to-Trough Drawdown:** -1.49%
- **Average Trade P&L:** $0.51
- **Average Time Spent in Trade:** 8.7 minutes

**Long vs. Short Performance:**
  * **LONG**: 13 trades | Win Rate: 38.5% | Net Profit: $35.15
  * **SHORT**: 16 trades | Win Rate: 6.2% | Net Profit: $-20.41

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 23 (79.3%)
  * **TP**: 6 (20.7%)

---

### BTCUSD AMT Model 2
- **Total Net Profit:** $785.44 (78.54% return on $1,000)
- **Profit Factor:** 1.67
- **Max Peak-to-Trough Drawdown:** -9.33%
- **Average Trade P&L:** $1.79
- **Average Time Spent in Trade:** 28.0 minutes

**Long vs. Short Performance:**
  * **LONG**: 191 trades | Win Rate: 16.2% | Net Profit: $518.65
  * **SHORT**: 249 trades | Win Rate: 8.4% | Net Profit: $266.79

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 388 (88.2%)
  * **TP**: 52 (11.8%)

---

### BTCUSD AMT Order Flow
- **Total Net Profit:** $-78.37 (-7.84% return on $1,000)
- **Profit Factor:** 0.63
- **Max Peak-to-Trough Drawdown:** -10.65%
- **Average Trade P&L:** $-0.63
- **Average Time Spent in Trade:** 13.5 minutes

**Long vs. Short Performance:**
  * **LONG**: 43 trades | Win Rate: 16.3% | Net Profit: $12.31
  * **SHORT**: 82 trades | Win Rate: 4.9% | Net Profit: $-90.68

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 114 (91.2%)
  * **TP**: 11 (8.8%)

---

### XAUUSD AMT Model 1
- **Total Net Profit:** $25.07 (2.51% return on $1,000)
- **Profit Factor:** 1.97
- **Max Peak-to-Trough Drawdown:** -1.99%
- **Average Trade P&L:** $1.00
- **Average Time Spent in Trade:** 9.8 minutes

**Long vs. Short Performance:**
  * **LONG**: 17 trades | Win Rate: 23.5% | Net Profit: $19.88
  * **SHORT**: 8 trades | Win Rate: 12.5% | Net Profit: $5.19

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 20 (80.0%)
  * **TP**: 5 (20.0%)

---

### XAUUSD AMT Model 2
- **Total Net Profit:** $359.10 (35.91% return on $1,000)
- **Profit Factor:** 1.33
- **Max Peak-to-Trough Drawdown:** -12.60%
- **Average Trade P&L:** $0.51
- **Average Time Spent in Trade:** 18.9 minutes

**Long vs. Short Performance:**
  * **LONG**: 390 trades | Win Rate: 10.3% | Net Profit: $221.99
  * **SHORT**: 308 trades | Win Rate: 8.4% | Net Profit: $137.11

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 631 (90.4%)
  * **TP**: 66 (9.5%)
  * **SL (Conservative)**: 1 (0.1%)

---

### XAUUSD AMT Order Flow
- **Total Net Profit:** $4.42 (0.44% return on $1,000)
- **Profit Factor:** 1.03
- **Max Peak-to-Trough Drawdown:** -6.59%
- **Average Trade P&L:** $0.04
- **Average Time Spent in Trade:** 16.2 minutes

**Long vs. Short Performance:**
  * **LONG**: 77 trades | Win Rate: 9.1% | Net Profit: $43.18
  * **SHORT**: 48 trades | Win Rate: 6.2% | Net Profit: $-38.76

**Trade Exit Reasons (Metrics & Frequencies):**
  * **SL**: 115 (92.0%)
  * **TP**: 10 (8.0%)

---

## Key Insights & Strategy Comparisons

### 1. BTCUSD vs. XAUUSD Performance
- **BTCUSD total net profit across analyzed strategies:** $721.81
- **XAUUSD total net profit across analyzed strategies:** $388.59
- **Insight:** BTCUSD outperformed XAUUSD under the Auction Market Theory logic.

### 2. Model 1 (Trend-Following) vs. Model 2 (Mean-Reverting)
- **Model 1 (Trend-Following/Imbalance) total profit:** $39.81
- **Model 2 (Mean-Reverting/Failed Breakout) total profit:** $1144.54
- **Insight:** The mean-reverting model (Model 2) was significantly more profitable. This indicates that most breakouts out of range bounds failed, making mean reversion to the Point of Control (POC) a highly effective trade type.

### 3. Drawdown and Risk Analysis
- **Maximum Drawdown Encountered:** -12.60% in **XAUUSD AMT Model 2**