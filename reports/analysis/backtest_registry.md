# Strategy Backtesting Master Registry















This document serves as a persistent, single source of truth documenting all backtesting experiments, parameters, and key metrics. This includes active strategies currently saved/deployed, optimized filters, high-risk safeguard configurations, and retired or decommissioned strategies.















---















## 1. M30 Range Strategies (H4 Filter Comparison)







These backtests evaluated active day-trading strategies under 2-year data (Aug 2023 - Aug 2025) comparing raw performance against an H4 EMA50/EMA200 trend confirmation filter.















### XAUUSD (Gold)







* **Strategy Name**: `XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1`







  * **Direction**: LONG







  * **Target Regime**: RANGE_LOW_VOL







  * **Conditions**: `close_to_sma200 <= 0.9897` AND `close_to_sma50 <= 1.0024` AND `rsi_21 > 33.3178`







  * **ATR TP**: 1.5x | **ATR SL**: 0.75x | **Horizon**: 21







  * **Results**:







    * **RAW Execution**: 485 Trades | Win Rate: 37.94% | Net Profit: **$2,139.01** | Return: 213.90% | Sharpe: 1.302 | Max Drawdown: **-40.23%**







    * **H4 Filter Active (YES)**: 380 Trades | Win Rate: 38.42% | Net Profit: **$1,860.81** | Return: 186.08% | Sharpe: **1.346** | Max Drawdown: **-27.68%** (Blocked: 449 trades)







    * *Status*: **ACTIVE (Filter Recommended)**















* **Strategy Name**: `XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1`







  * **Direction**: SHORT







  * **Target Regime**: RANGE_HIGH_VOL







  * **Conditions**: `atr_ratio > 0.0044` AND `rsi_21 > 38.0652` AND `rsi_21 <= 43.8599`







  * **ATR TP**: 1.5x | **ATR SL**: 0.75x | **Horizon**: 21







  * **Results**:







    * **RAW Execution**: 21 Trades | Win Rate: 42.86% | Net Profit: **$138.81** | Return: 13.88% | Sharpe: 2.639 | Max Drawdown: -12.37%







    * **H4 Filter Active (YES)**: 0 Trades (Over-blocked) | Win Rate: 0.00% | Net Profit: $0.00 | Sharpe: 0.00 | Max Drawdown: 0.00% (Blocked: 57 trades)







    * *Status*: **ACTIVE (RAW Recommended - Filter blocks all setups)**















### BTCUSD (Bitcoin)







* **Strategy Name**: `BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1`







  * **Direction**: LONG







  * **Target Regime**: RANGE_LOW_VOL







  * **Conditions**: `volume_ratio <= 1.3402` AND `atr_ratio <= 0.0031` AND `macd_hist > -122.9554`







  * **ATR TP**: 1.5x | **ATR SL**: 0.75x | **Horizon**: 21







  * **Results**:







    * **RAW Execution**: 1,467 Trades | Win Rate: 34.22% | Net Profit: **-$179.50** | Return: -17.95% | Sharpe: -0.098 | Max Drawdown: -66.90%







    * **H4 Filter Active (YES)**: 1,146 Trades | Win Rate: 34.12% | Net Profit: **-$242.22** | Return: -24.22% | Sharpe: -0.168 | Max Drawdown: -67.64% (Blocked: 1,395 trades)







    * *Status*: **UNPROFITABLE (Decommissioned / Under Review)**















* **Strategy Name**: `BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1`







  * **Direction**: LONG







  * **Target Regime**: RANGE_HIGH_VOL







  * **Conditions**: `atr_ratio <= 0.0014` AND `macd_hist > -0.1148`







  * **ATR TP**: 1.5x | **ATR SL**: 0.75x | **Horizon**: 21







  * **Results**:







    * **RAW Execution**: 48 Trades | Win Rate: 35.42% | Net Profit: **$15.88** | Return: 1.59% | Sharpe: 0.615 | Max Drawdown: -4.19%







    * **H4 Filter Active (YES)**: 29 Trades | Win Rate: 37.93% | Net Profit: **$13.90** | Return: 1.39% | Sharpe: **0.779** | Max Drawdown: -4.20% (Blocked: 88 trades)







    * *Status*: **ACTIVE (Filter Recommended for Sharpe/Win Rate boost)**















---















## 2. High-Risk Strategies (Dynamic Safeguards Backtest)







These backtests evaluated high-risk targets (4.0x ATR TP and 2.0x ATR SL) comparing RAW execution against two levels of protection (Break-Even lock and Trailing Stop).















### XAUUSD (Gold)







* **Strategy Name**: `XAUUSD_M30_RANGE_HIGH_VOL_SWING_LONG_HIGH_RISK_Mom_v1`







  * **Direction**: LONG







  * **Conditions**: `close_to_sma200 <= 1.012` AND `rsi_21 <= 45.88`







  * **Horizon**: 20







  * **Results**:







    * **RAW Execution**: 709 Trades | Win Rate: 43.30% | Net Profit: **-$70.50** | Return: -7.05% | Sharpe: -0.054 | Max Drawdown: -51.74%







    * **Standard Safeguards**: 632 Trades | Win Rate: 65.82% | Net Profit: **-$1,000.00** | Return: -100.00% | Sharpe: -2.332 | Max Drawdown: -96.43%







    * **Hyper Safeguards**: 1,407 Trades | Win Rate: 79.25% | Net Profit: **-$1,000.00** | Return: -100.00% | Sharpe: -1.111 | Max Drawdown: -96.08%







    * *Takeaway*: Safeguards caused massive **"whipsaw churn"** due to entry slippage and stopouts at break-even, resulting in complete capital erosion.







    * *Status*: **RETIRED (Do NOT deploy)**















### BTCUSD (Bitcoin)







* **Strategy Name**: `BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_HIGH_RISK_Mom_v1`







  * **Direction**: LONG







  * **Conditions**: `atr_ratio <= 0.0014` AND `macd_hist > -0.1148`







  * **Horizon**: 20







  * **Results**:







    * **RAW Execution**: 17 Trades | Win Rate: 76.47% | Net Profit: **$213.02** | Return: 21.30% | Sharpe: **8.266** | Max Drawdown: **-2.28%**







    * **Standard Safeguards**: 23 Trades | Win Rate: 69.57% | Net Profit: $4.53 | Return: 0.45% | Sharpe: 0.214 | Max Drawdown: -3.48%







    * **Hyper Safeguards**: 33 Trades | Win Rate: 81.82% | Net Profit: $21.37 | Return: 2.14% | Sharpe: 0.872 | Max Drawdown: -4.48%







    * *Takeaway*: RAW high-risk execution performed extremely well on Bitcoin, whereas setting break-even and trailing stops cut returns significantly due to volatility noise.







    * *Status*: **ACTIVE (RAW execution is highly recommended for this strategy)**















---















## 3. Timeframe Confirmations (M15-H1 and M5-M30)







These backtests compared performance with and without a higher-timeframe trend confirmation filter (EMA50 > EMA200).















### Setup 1: M15 Candles + H1 EMA Filter







* **XAUUSD Strategy**: `XAUUSD_M15_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxSMA_v1`







  * **Conditions**: `atr_ratio <= 0.001` AND `atr_ratio > 0.0004` AND `close_to_sma50 > 0.998`







  * **TP/SL**: 1.5x / 0.75x ATR | **Horizon**: 21







  * **Results**:







    * **RAW**: 3,614 Trades | Win Rate: 35.06% | Net Profit: **$2,330.51** | Return: 233.05% | Sharpe: 0.470 | Max DD: **-60.83%**







    * **H1 Filter Active**: 2,402 Trades | Win Rate: 35.76% | Net Profit: **$2,172.74** | Return: 217.27% | Sharpe: **0.649** | Max DD: **-29.19%** (Blocked: 5,109 trades)







    * *Takeaway*: Filter slashed max drawdown by 52% while keeping 93% of raw profits.







    * *Status*: **ACTIVE (Filter Recommended)**















* **BTCUSD Strategy**: `BTCUSD_M15_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxSMAxMACD_v2`







  * **Conditions**: `atr_ratio <= 0.0043` AND `close_to_sma200 > 0.9995` AND `macd_line <= 182.4431`







  * **TP/SL**: 1.5x / 0.75x ATR | **Horizon**: 21







  * **Results**:







    * **RAW**: 3,670 Trades | Win Rate: 33.11% | Net Profit: **-$1,000.00** | Sharpe: -0.354 | Max DD: -96.65%







    * **H1 Filter Active**: 2,775 Trades | Win Rate: 32.76% | Net Profit: **-$1,000.00** | Sharpe: -0.439 | Max DD: -96.21% (Blocked: 4,763 trades)







    * *Takeaway*: This strategy has negative mathematical expectancy and will blow up accounts.







    * *Status*: **RETIRED (Do NOT deploy)**















### Setup 2: M5 Candles + M30 EMA Filter







* **XAUUSD Strategy**: `XAUUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1`







  * **Conditions**: `rsi_7 <= 35.0` AND `bb_pct <= 0.22`







  * **TP/SL**: 1.5x / 0.75x ATR | **Horizon**: 20







  * **Results**:







    * **RAW**: 9,429 Trades | Win Rate: 34.57% | Net Profit: **$2,817.77** | Return: 281.78% | Sharpe: 0.192 | Max DD: **-42.09%**







    * **M30 Filter Active**: 5,597 Trades | Win Rate: 35.04% | Net Profit: **$3,154.34** | Return: 315.43% | Sharpe: **0.368** | Max DD: **-28.79%** (Blocked: 9,020 trades)







    * *Takeaway*: Filter reduced drawdown by 31% and increased absolute profits by 12% by avoiding losing dips in downtrends.







    * *Status*: **ACTIVE (Filter Recommended)**















* **BTCUSD Strategy**: `BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1`







  * **Conditions**: `rsi_7 <= 35.0` AND `bb_pct <= 0.22`







  * **TP/SL**: 1.5x / 0.75x ATR | **Horizon**: 20







  * **Results**:







    * **RAW**: 14,654 Trades | Win Rate: 35.80% | Net Profit: **$9,365.23** | Return: 936.52% | Sharpe: 0.586 | Max DD: **-16.62%**







    * **M30 Filter Active**: 8,386 Trades | Win Rate: 35.68% | Net Profit: **$5,344.54** | Return: 534.45% | Sharpe: **0.612** | Max DD: -18.56% (Blocked: 14,104 trades)







    * *Takeaway*: The trend filter cuts net returns by 43% for Bitcoin without reducing drawdown because Bitcoin's local pullbacks bounce back strongly even during major downtrends.







    * *Status*: **ACTIVE (RAW Recommended - Do NOT use filter)**















---















## 4. Mechanical 4-Hour NY Session Range Breakout (NotebookLM Strategy 1)







This strategy brackets the first 4 hours of the New York session (08:00 AM - 12:00 PM NY time) on the M5 timeframe to establish the daily range. A trade is triggered when the price closes outside the range (establishing a breakout) and subsequently closes back inside (confirming breakout failure).







* **TP**: 2.0x SL distance (2R target)







* **SL**: Extreme high/low wick of the breakout move (with 4x ATR max cap exception)







* **Risk Sizing**: 2.5% equity per trade















### XAUUSD (Gold)







* **Results**:







  * **Trades**: 260







  * **Win Rate %**: 40.0%







  * **Net Profit $**: $2,692.04







  * **Return %**: 269.2%







  * **Profit Factor**: 1.60







  * **Sharpe Ratio**: 2.896







  * **Max Drawdown %**: -18.37%







  * **Status**: **EXCELLENT / DEPLOYABLE** (Outstanding Sharpe and controlled drawdown)















### BTCUSD (Bitcoin)







* **Results**:







  * **Trades**: 523







  * **Win Rate %**: 35.56%







  * **Net Profit $**: -$114.96







  * **Return %**: -11.5%







  * **Profit Factor**: 0.98







  * **Sharpe Ratio**: -0.123







  * **Max Drawdown %**: -64.49%







  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Substantial drawdown and negative expectancy)















---















## 5. Precision Price Action: Three-Step Profit Formula (NotebookLM Strategy 3)







This strategy relies on identifying valid market structure swings on the H1 timeframe to confirm trend direction (only buying in an uptrend, only selling in a downtrend). Trades are executed at Supply/Demand zones formed right before sharp body expansions (>2.0x ATR) when retested, enforcing a strict 2.5:1 Risk-to-Reward ratio minimum.







* **Entry**: Limit order at the edge of the zone (Demand zone high for Longs; Supply zone low for Shorts)







* **SL**: Right beyond the zone (with ATR buffer)







* **TP**: Pre-impulse structural extremes (recent swing highs/lows)







* **Risk-to-Reward Filter**: Strictly >= 2.5







* **Risk Sizing**: 2.5% equity per trade















### XAUUSD (Gold)







* **Results**:







  * **Trades**: 22







  * **Win Rate %**: 45.45%







  * **Net Profit $**: $1,036.86







  * **Return %**: 103.69%







  * **Profit Factor**: 3.17







  * **Sharpe Ratio**: 7.144







  * **Max Drawdown %**: -9.73%







  * **Status**: **EXCELLENT / DEPLOYABLE** (Very low drawdowns, exceptional capital efficiency, though low trade frequency)















### BTCUSD (Bitcoin)







* **Results**:







  * **Trades**: 70







  * **Win Rate %**: 54.29%







  * **Net Profit $**: $3,951.00







  * **Return %**: 395.1%







  * **Profit Factor**: 3.98







  * **Sharpe Ratio**: 7.883







  * **Max Drawdown %**: -5.10%







  * **Status**: **PHENOMENAL / DEPLOYABLE** (Outstanding win rate, extremely low drawdown of -5.1%, and highly profitable structure)















---















## 6. Fibonacci Pullback (H4) (NotebookLM Popular Strategy 1)







This strategy identifies swing ranges on the H4 timeframe and places a limit order to trade in the direction of the swing at the 0.618 "Golden Pocket" pullback retracement. 







* **Entry**: Limit order at 0.618 pullback level







* **SL**: 1.1x swing expansion level (slightly beyond swing start)







* **TP**: Previous swing extreme (0.0 retracement level)







* **Risk Sizing**: 2.5% equity per trade















### XAUUSD (Gold)







* **Results**:







  * **Trades**: 141







  * **Win Rate %**: 38.30%







  * **Net Profit $**: -$1,000.00 (Blown Account)







  * **Return %**: -100.0%







  * **Sharpe Ratio**: -3.264







  * **Max Drawdown %**: -101.66%







  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Complete capital erosion due to low win rate and excessive drawdown)















### BTCUSD (Bitcoin)







* **Results**:







  * **Trades**: 129







  * **Win Rate %**: 31.78%







  * **Net Profit $**: -$1,000.00 (Blown Account)







  * **Return %**: -100.0%







  * **Sharpe Ratio**: -4.398







  * **Max Drawdown %**: -95.38%







  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Extreme drawdown and capital erosion)















---















## 7. London Session Continuation (M5) (NotebookLM Popular Strategy 2)







This strategy establishes a daily trend bias on H4 (EMA50 vs EMA200) and drop to M5 to observe a Break of Structure (BOS) of the pre-London consolidation range (07:00 AM - 08:00 AM London time) right after the London session open (08:00 AM - 09:30 AM London time).







* **Entry**: Breakout of pre-London structure in trend direction







* **SL**: Pre-London structure extreme







* **TP**: Strict 1:2 Risk-to-Reward ratio







* **Risk Sizing**: 2.5% equity per trade















### XAUUSD (Gold)







* **Results**:







  * **Trades**: 237







  * **Win Rate %**: 33.76%







  * **Net Profit $**: -$92.84







  * **Return %**: -9.28%







  * **Profit Factor**: 0.98







  * **Sharpe Ratio**: -0.182







  * **Max Drawdown %**: -41.25%







  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Choppy session opens on Gold led to a negative edge)















### BTCUSD (Bitcoin)







* **Results**:







  * **Trades**: 327







  * **Win Rate %**: 41.59%







  * **Net Profit $**: **$2,182.60**







  * **Return %**: **+218.26%**







  * **Profit Factor**: **1.33**







  * **Sharpe Ratio**: **1.859**







  * **Max Drawdown %**: **-21.02%**







  * **Status**: **GOOD / DEPLOYABLE** (Strong win rate, very stable Sharpe of 1.859, and controlled drawdown on BTCUSD)















---















## 8. Market Structure Scalping (NotebookLM Strategy 4)







This strategy identifies the overall trend bias on the H1 timeframe (using validated structure breaks) and drop to M5 to enter breakout pullbacks. When a structure high/low breaks, we wait for a retest pullback of the broken level and execute a trade in trend direction on a candlestick rejection confirmation (pin bar/long wick or engulfing candle).







* **Entry**: Retest close of the candle confirming rejection of the broken structure level







* **SL**: Confirmation candle extreme (high for Short; low for Long)







* **TP**: Strict 1:2 Risk-to-Reward ratio







* **Risk Sizing**: 2.5% equity per trade















### XAUUSD (Gold)







* **Results**:







  * **Trades**: 3,034







  * **Win Rate %**: 33.98%







  * **Net Profit $**: $1,832.00







  * **Return %**: +183.2%







  * **Profit Factor**: 1.06







  * **Sharpe Ratio**: 0.369







  * **Max Drawdown %**: -36.56%







  * **Status**: **ACTIVE / LOW SHARPE** (Profitable but high trade frequency and drawdown make it capital-inefficient)















### BTCUSD (Bitcoin)







* **Results**:







  * **Trades**: 4,405







  * **Win Rate %**: 34.35%







  * **Net Profit $**: $670.00







  * **Return %**: +67.0%







  * **Profit Factor**: 1.02







  * **Sharpe Ratio**: 0.133







  * **Max Drawdown %**: -57.08%







  * **Status**: **RISKY / DO NOT DEPLOY** (Very low Sharpe and high drawdown of -57.08% indicate excessive market noise at the M5 execution layer)















---







---







## 9. Mastering Gold: Three Pillar Strategy (NotebookLM Strategy 5)



This strategy identifies support levels (swing lows) and looks for upward impulsive moves that leave behind bullish Fair Value Gaps (FVG) on M5 and H1 charts. Orders are placed to buy during a pullback when the price drops below the 50% Fibonacci level of the impulse swing ("discount price") and enters the FVG.



* **Entry**: Limit buy order at the top of the FVG (below 50% Fibonacci)



* **SL**: Swing low / support zone (with ATR buffer)



* **TP1**: Swing high / peak of impulse (closes 30% and moves SL to breakeven)



* **TP2**: Previous major swing high / resistance level (closes remaining 70%)



* **Risk Sizing**: 2.5% equity per trade







### XAUUSD (Gold) - H1 Timeframe



* **Results**:



  * **Trades**: 115



  * **Win Rate %**: 50.43%



  * **Net Profit $**: **$1,087.27**



  * **Return %**: **+108.73%**



  * **Profit Factor**: **1.52**



  * **Sharpe Ratio**: **2.808**



  * **Max Drawdown %**: **-15.23%**



  * **Status**: **EXCELLENT / DEPLOYABLE** (Outstanding win rate, high Sharpe of 2.808, and tight drawdown on H1 Gold)







### XAUUSD (Gold) - M5 Timeframe



* **Results**:



  * **Trades**: 1,032



  * **Win Rate %**: 36.43%



  * **Net Profit $**: -$1,000.00 (Blown Account)



  * **Return %**: -100.0%



  * **Sharpe Ratio**: -0.696



  * **Max Drawdown %**: -95.33%



  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Frequent market noise and spread/slip on M5 eroded capital entirely)







### BTCUSD (Bitcoin) - H1 Timeframe



* **Results**:



  * **Trades**: 169



  * **Win Rate %**: 36.69%



  * **Net Profit $**: -$203.40



  * **Return %**: -20.34%



  * **Profit Factor**: 0.90



  * **Sharpe Ratio**: -0.691



  * **Max Drawdown %**: -49.29%



  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Bitcoin trends differently and does not respect session support zones)







### BTCUSD (Bitcoin) - M5 Timeframe



* **Results**:



  * **Trades**: 1,082



  * **Win Rate %**: 36.41%



  * **Net Profit $**: -$1,000.00 (Blown Account)



  * **Return %**: -100.0%



  * **Sharpe Ratio**: -1.448



  * **Max Drawdown %**: -95.24%



  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Capital eroded completely on low timeframes)



---



## 10. The Multi-Time Frame Crypto Trend Trading Strategy

This strategy relies on identifying aligned trends across major timeframes (1W, 1D, 4H) and executing trades based on immediate 1H breakout confirmations observed on the M15 timeframe.

* **Weekly Trend (1W)**: Close vs. Weekly EMA20 (Bullish if close > EMA20, Bearish if close < EMA20).

* **Daily Trend (1D)**: Close vs. Daily EMA50 (Must align with Weekly trend).

* **4-Hour Trend (4H)**: Close vs. 4H EMA50 (Must align with Weekly/Daily trends).

* **1-Hour Breakout Setup (1H)**: Wait for 1H structure to break. Confirmed on M15 when a candle closes outside the last H1 swing high (for LONG) or swing low (for SHORT).

* **Execution (M15)**: Enter on M15 when the breakout candle closes in the direction of the macro trend bias.

* **Stop Loss (SL)**: Placed behind the most recent M15 swing low (for LONG) or swing high (for SHORT).

* **Take Profit (TP)**: Strict 1:3 Risk-to-Reward ratio (3R target).

* **In-Trade Management**: Move SL to breakeven and take 30% partial profit when price reaches 1.5R (halfway to TP).

* **Risk Sizing**: 2.5% equity per trade.



### BTCUSD (Bitcoin) - M15 Timeframe

* **Results**:

  * **Trades**: 132

  * **Win Rate %**: 44.70%

  * **Net Profit $**: $797.70

  * **Return %**: +79.77%

  * **Profit Factor**: 1.34

  * **Sharpe Ratio**: 1.790

  * **Max Drawdown %**: -20.02%

  * **Status**: **ACTIVE (Deployed/Deployable)**



### XAUUSD (Gold) - M15 Timeframe

* **Results**:

  * **Trades**: 114

  * **Win Rate %**: 50.00%

  * **Net Profit $**: $1,797.61

  * **Return %**: +179.76%

  * **Profit Factor**: 1.74

  * **Sharpe Ratio**: 3.506

  * **Max Drawdown %**: -20.06%

  * **Status**: **ACTIVE (Deployed/Deployable)**



---



## 11. The Order Flow & AMT Framework (Fabio Valentino)

This strategy utilizes daily Volume Profiles (VAH, VAL, POC) to establish structural support/resistance zones, executing fade trades inside the Value Area (reversion to POC) or trend continuation trades on pullbacks after Value Area breakouts. Order flow "aggression bubbles" (proxied by standard 1-minute volume spikes and high-body-ratio candle closes) are used as entry triggers.

* **Volume Profile calculation**: Grouped daily. Value Area (VA) comprises 70% of daily volume centered on the Point of Control (POC). Levels are shifted 1 day forward to prevent lookahead bias.

* **In-Balance Fade (Reversion)**: If price breaks VAH/VAL but closes back inside on a 1-minute aggression bubble (Volume > 1.5x rolling 20 MA; candle body > 70% of total range), enter trade targeting the POC.

* **Imbalance Retest (Continuation)**: If price breaks out of the Value Area and sustains outside, wait for a pullback to VAH/VAL. Enter in breakout direction on a rejection aggression bubble.

* **Stop Loss (SL)**: Placed 1-2 ticks behind the entry candle's extreme, cap-protected by a minimum 0.5x ATR buffer.

* **Take Profit (TP)**: Targets the daily POC (for fades) or a 1:3 Risk-to-Reward ratio (for breakouts).

* **In-Trade Management**: Move SL to breakeven once price reaches 1.5R (halfway to TP).

* **Risk Sizing**: 2.5% equity per trade.



### BTCUSD (Bitcoin) - M1 Timeframe

* **Results**:

  * **Trades**: 729

  * **Win Rate %**: 36.90%

  * **Net Profit $**: -$116.62

  * **Return %**: -11.66%

  * **Profit Factor**: 0.97

  * **Sharpe Ratio**: -0.127

  * **Max Drawdown %**: -33.62%

  * **Status**: **UNPROFITABLE / DO NOT DEPLOY** (Frequent market noise and spread/slip on M1 eroded capital entirely)



### XAUUSD (Gold) - M1 Timeframe

* **Results**:

  * **Trades**: 673

  * **Win Rate %**: 43.83%

  * **Net Profit $**: $561.48

  * **Return %**: +56.15%

  * **Profit Factor**: 1.11

  * **Sharpe Ratio**: 0.402

  * **Max Drawdown %**: -39.11%

  * **Status**: **RISKY / DO NOT DEPLOY** (Positive return, but low Sharpe of 0.402 and high drawdown of -39.11% indicate excessive M1 execution risk)

---

## 12. Smart Money Concepts (SMC - Order Blocks)
This strategy identifies institutional "Order Blocks" (the last opposite color candle before a strong expansion >1.5x ATR on H1) and places limit orders to buy/sell when price retraces to the block's edge.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: Right beyond the Order Block boundary (with ATR buffer)
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - H1 Timeframe
* **Results**:
  * **Trades**: 224
  * **Win Rate %**: 33.04%
  * **Net Profit $**: -$194.59
  * **Return %**: -19.46%
  * **Profit Factor**: 0.95
  * **Sharpe Ratio**: -0.410
  * **Max Drawdown %**: -41.37%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - H1 Timeframe
* **Results**:
  * **Trades**: 149
  * **Win Rate %**: 30.20%
  * **Net Profit $**: -$394.13
  * **Return %**: -39.41%
  * **Profit Factor**: 0.81
  * **Sharpe Ratio**: -1.464
  * **Max Drawdown %**: -53.94%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 13. Breakout Trading
This strategy trades breakouts of horizontal support/resistance levels defined by the rolling 24-period max high/min low on the M15 timeframe. Entries are executed immediately at the open of the bar following a breakout close.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: Behind the breakout candle's extreme
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 1729
  * **Win Rate %**: 32.33%
  * **Net Profit $**: -$612.36
  * **Return %**: -61.24%
  * **Profit Factor**: 0.95
  * **Sharpe Ratio**: -0.326
  * **Max Drawdown %**: -89.81%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 1409
  * **Win Rate %**: 34.71%
  * **Net Profit $**: $526.24
  * **Return %**: +52.62%
  * **Profit Factor**: 1.02
  * **Sharpe Ratio**: 0.167
  * **Max Drawdown %**: -68.09%
  * **Status**: **RISKY / DO NOT DEPLOY** (Positive yield, but low Sharpe of 0.167 and high max drawdown of -68.09% indicate extreme whipsaw risk)

---

## 14. Moving Average / Mean Reversion
This strategy buys/sells when the price deviates significantly from its 200-period EMA on M15 (deviation threshold of 1.5% for BTCUSD, 0.8% for XAUUSD) under the expectation of mean reversion.
* **TP**: Exited when price crosses or touches the EMA200 line
* **SL**: 1.5x ATR from entry
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 960
  * **Win Rate %**: 24.69%
  * **Net Profit $**: -$1,000.00 (Blown Account)
  * **Return %**: -100.0%
  * **Sharpe Ratio**: -0.708
  * **Max Drawdown %**: -96.35%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 624
  * **Win Rate %**: 19.55%
  * **Net Profit $**: -$1,000.00 (Blown Account)
  * **Return %**: -100.0%
  * **Sharpe Ratio**: -1.385
  * **Max Drawdown %**: -95.45%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 15. Support & Resistance Bounces
This strategy executes buys at horizontal support (rolling 48-period minimum low) and sells at horizontal resistance (rolling 48-period maximum high) when the price taps the zone and closes with a rejection confirmation candle.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: 1.5x ATR beyond the support/resistance level
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 1750
  * **Win Rate %**: 31.89%
  * **Net Profit $**: -$846.90
  * **Return %**: -84.69%
  * **Profit Factor**: 0.92
  * **Sharpe Ratio**: -0.559
  * **Max Drawdown %**: -88.19%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 1185
  * **Win Rate %**: 32.32%
  * **Net Profit $**: -$787.82
  * **Return %**: -78.78%
  * **Profit Factor**: 0.96
  * **Sharpe Ratio**: -0.262
  * **Max Drawdown %**: -91.08%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 16. Indicator Overload (BB + RSI + MACD)
This strategy represents the overloaded lagging system: buy only when Close is below lower BB AND RSI < 30 AND MACD histogram crosses above 0.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: 1.5x ATR from entry
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 0
  * **Win Rate %**: 0.0%
  * **Net Profit $**: $0.00
  * **Return %**: 0.0%
  * **Sharpe Ratio**: 0.000
  * **Max Drawdown %**: 0.0%
  * **Status**: **INACTIVE (No setups triggered - excessive indicator lagging and over-blocking)**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 0
  * **Win Rate %**: 0.0%
  * **Net Profit $**: $0.00
  * **Return %**: 0.0%
  * **Sharpe Ratio**: 0.000
  * **Max Drawdown %**: 0.0%
  * **Status**: **INACTIVE (No setups triggered)**

---

## 17. 9 and 15 EMA Scalping Strategy
This strategy trades trend pullbacks using a 9 EMA and 15 EMA crossing structure on the M5 timeframe, with a 30-degree slope momentum filter (volatility-normalized change over 5 bars >= 0.15 ATR) and a dual-screen correlation confirmation filter.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: High/low of the entry candle (minimum 0.1x ATR)
* **Risk Sizing**: 2.0% equity per trade
* **Manual Override**: Exit immediately at end of bar if an opposite-direction momentum candle forms (body >= 1.5x average candle body).
* **Dual-Screen Correlation Filter**: Trades only when the secondary asset aligns (EMA direction matching and not hitting support/resistance).

### BTCUSD (Bitcoin) - M5 Timeframe
* **Results**:
  * **Trades**: 1323
  * **Win Rate %**: 34.85%
  * **Net Profit $**: $670.86
  * **Return %**: +67.09%
  * **Profit Factor**: 1.03
  * **Sharpe Ratio**: 0.202
  * **Max Drawdown %**: -35.72%
  * **Status**: **RISKY / DO NOT DEPLOY** (Highly profitable return, but low Sharpe of 0.202 and max drawdown of -35.72% exceed the acceptable -30% risk parameter)

### XAUUSD (Gold) - M5 Timeframe
* **Results**:
  * **Trades**: 1147
  * **Win Rate %**: 33.13%
  * **Net Profit $**: -$433.75
  * **Return %**: -43.37%
  * **Profit Factor**: 0.90
### XAUUSD (Gold) - M1 Timeframe

* **Results**:

  * **Trades**: 673

  * **Win Rate %**: 43.83%

  * **Net Profit $**: $561.48

  * **Return %**: +56.15%

  * **Profit Factor**: 1.11

  * **Sharpe Ratio**: 0.402

  * **Max Drawdown %**: -39.11%

  * **Status**: **RISKY / DO NOT DEPLOY** (Positive return, but low Sharpe of 0.402 and high drawdown of -39.11% indicate excessive M1 execution risk)

---

## 12. Smart Money Concepts (SMC - Order Blocks)
This strategy identifies institutional "Order Blocks" (the last opposite color candle before a strong expansion >1.5x ATR on H1) and places limit orders to buy/sell when price retraces to the block's edge.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: Right beyond the Order Block boundary (with ATR buffer)
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - H1 Timeframe
* **Results**:
  * **Trades**: 224
  * **Win Rate %**: 33.04%
  * **Net Profit $**: -$194.59
  * **Return %**: -19.46%
  * **Profit Factor**: 0.95
  * **Sharpe Ratio**: -0.410
  * **Max Drawdown %**: -41.37%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - H1 Timeframe
* **Results**:
  * **Trades**: 149
  * **Win Rate %**: 30.20%
  * **Net Profit $**: -$394.13
  * **Return %**: -39.41%
  * **Profit Factor**: 0.81
  * **Sharpe Ratio**: -1.464
  * **Max Drawdown %**: -53.94%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 13. Breakout Trading
This strategy trades breakouts of horizontal support/resistance levels defined by the rolling 24-period max high/min low on the M15 timeframe. Entries are executed immediately at the open of the bar following a breakout close.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: Behind the breakout candle's extreme
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 1729
  * **Win Rate %**: 32.33%
  * **Net Profit $**: -$612.36
  * **Return %**: -61.24%
  * **Profit Factor**: 0.95
  * **Sharpe Ratio**: -0.326
  * **Max Drawdown %**: -89.81%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 1409
  * **Win Rate %**: 34.71%
  * **Net Profit $**: $526.24
  * **Return %**: +52.62%
  * **Profit Factor**: 1.02
  * **Sharpe Ratio**: 0.167
  * **Max Drawdown %**: -68.09%
  * **Status**: **RISKY / DO NOT DEPLOY** (Positive yield, but low Sharpe of 0.167 and high max drawdown of -68.09% indicate extreme whipsaw risk)

---

## 14. Moving Average / Mean Reversion
This strategy buys/sells when the price deviates significantly from its 200-period EMA on M15 (deviation threshold of 1.5% for BTCUSD, 0.8% for XAUUSD) under the expectation of mean reversion.
* **TP**: Exited when price crosses or touches the EMA200 line
* **SL**: 1.5x ATR from entry
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 960
  * **Win Rate %**: 24.69%
  * **Net Profit $**: -$1,000.00 (Blown Account)
  * **Return %**: -100.0%
  * **Sharpe Ratio**: -0.708
  * **Max Drawdown %**: -96.35%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 624
  * **Win Rate %**: 19.55%
  * **Net Profit $**: -$1,000.00 (Blown Account)
  * **Return %**: -100.0%
  * **Sharpe Ratio**: -1.385
  * **Max Drawdown %**: -95.45%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 15. Support & Resistance Bounces
This strategy executes buys at horizontal support (rolling 48-period minimum low) and sells at horizontal resistance (rolling 48-period maximum high) when the price taps the zone and closes with a rejection confirmation candle.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: 1.5x ATR beyond the support/resistance level
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 1750
  * **Win Rate %**: 31.89%
  * **Net Profit $**: -$846.90
  * **Return %**: -84.69%
  * **Profit Factor**: 0.92
  * **Sharpe Ratio**: -0.559
  * **Max Drawdown %**: -88.19%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 1185
  * **Win Rate %**: 32.32%
  * **Net Profit $**: -$787.82
  * **Return %**: -78.78%
  * **Profit Factor**: 0.96
  * **Sharpe Ratio**: -0.262
  * **Max Drawdown %**: -91.08%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 16. Indicator Overload (BB + RSI + MACD)
This strategy represents the overloaded lagging system: buy only when Close is below lower BB AND RSI < 30 AND MACD histogram crosses above 0.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: 1.5x ATR from entry
* **Risk Sizing**: 2.5% equity per trade

### BTCUSD (Bitcoin) - M15 Timeframe
* **Results**:
  * **Trades**: 0
  * **Win Rate %**: 0.0%
  * **Net Profit $**: $0.00
  * **Return %**: 0.0%
  * **Sharpe Ratio**: 0.000
  * **Max Drawdown %**: 0.0%
  * **Status**: **INACTIVE (No setups triggered - excessive indicator lagging and over-blocking)**

### XAUUSD (Gold) - M15 Timeframe
* **Results**:
  * **Trades**: 0
  * **Win Rate %**: 0.0%
  * **Net Profit $**: $0.00
  * **Return %**: 0.0%
  * **Sharpe Ratio**: 0.000
  * **Max Drawdown %**: 0.0%
  * **Status**: **INACTIVE (No setups triggered)**

---

## 17. 9 and 15 EMA Scalping Strategy
This strategy trades trend pullbacks using a 9 EMA and 15 EMA crossing structure on the M5 timeframe, with a 30-degree slope momentum filter (volatility-normalized change over 5 bars >= 0.15 ATR) and a dual-screen correlation confirmation filter.
* **TP**: 1:2 Risk-to-Reward ratio
* **SL**: High/low of the entry candle (minimum 0.1x ATR)
* **Risk Sizing**: 2.0% equity per trade
* **Manual Override**: Exit immediately at end of bar if an opposite-direction momentum candle forms (body >= 1.5x average candle body).
* **Dual-Screen Correlation Filter**: Trades only when the secondary asset aligns (EMA direction matching and not hitting support/resistance).

### BTCUSD (Bitcoin) - M5 Timeframe
* **Results**:
  * **Trades**: 1323
  * **Win Rate %**: 34.85%
  * **Net Profit $**: $670.86
  * **Return %**: +67.09%
  * **Profit Factor**: 1.03
  * **Sharpe Ratio**: 0.202
  * **Max Drawdown %**: -35.72%
  * **Status**: **RISKY / DO NOT DEPLOY** (Highly profitable return, but low Sharpe of 0.202 and max drawdown of -35.72% exceed the acceptable -30% risk parameter)

### XAUUSD (Gold) - M5 Timeframe
* **Results**:
  * **Trades**: 1147
  * **Win Rate %**: 33.13%
  * **Net Profit $**: -$433.75
  * **Return %**: -43.37%
  * **Profit Factor**: 0.90
  * **Sharpe Ratio**: -0.628
  * **Max Drawdown %**: -50.88%
  * **Status**: **UNPROFITABLE / DO NOT DEPLOY**

---

## 18. AMT & Order Flow: Model 1 (Trend-Following)
This strategy is based on Auction Market Theory (AMT) and Order Flow data during trending periods (Imbalance). The market state is classified as trending when the M5 rolling range over 120 periods is above a volatility-normalized threshold (2.0% for BTCUSD, 1.2% for XAUUSD).
* **Entry**: On breakout of the range, wait for a pullback to the Low Volume Node (LVN) of the impulse swing. Enter in the breakout direction when an M1 volume spike (>2x rolling 20-period MA) occurs and the 1-minute candle closes in the trend direction.
* **Stop Loss (SL)**: Placed tightly below/above the 1-minute entry candle.
* **Take Profit (TP)**: 1:2 Risk-to-Reward ratio minimum target.
* **In-Trade Management**: Move stop to break-even when price clears local 5-bar structures or when Cumulative Volume Delta (CVD) surges strongly in our direction. Exit immediately if CVD diverges from price.
* **Session Timing**: 24/7 (No session filter).
* **Risk Management**: Risk 0.5% equity per trade, with a hard maximum daily loss limit of 2% (halts trading for the day).

### BTCUSD (Bitcoin) - M5/M1 Timeframe
* **Results**:
  * **Trades**: 29
  * **Win Rate %**: 20.69%
  * **Net Profit $**: $14.73
  * **Return %**: +1.47%
  * **Profit Factor**: 1.33
  * **Sharpe Ratio**: 1.490
  * **Max Drawdown %**: -1.49%
  * **Status**: **ACTIVE / DEPLOYABLE** (Very low drawdowns, positive mathematical expectancy, highly robust across all sessions)

### XAUUSD (Gold) - M5/M1 Timeframe
* **Results**:
  * **Trades**: 25
  * **Win Rate %**: 20.00%
  * **Net Profit $**: $25.07
  * **Return %**: +2.51%
  * **Profit Factor**: 1.97
  * **Sharpe Ratio**: 3.116
  * **Max Drawdown %**: -1.99%
  * **Status**: **ACTIVE / DEPLOYABLE** (Excellent entry efficiency and extremely low drawdowns)

---

## 19. AMT & Order Flow: Model 2 (Mean-Reverting)
This strategy is based on Auction Market Theory (AMT) and Order Flow data during range-bound periods (Balance). The market state is classified as range-bound when the M5 rolling range over 120 periods is below a volatility-normalized threshold (2.0% for BTCUSD, 1.2% for XAUUSD).
* **Entry**: Wait for a fake breakout/liquidity sweep outside the balance range. Once price snaps back inside the range, identify the LVN of the snapback swing. Enter on pullback to the LVN when an M1 volume spike (>2x rolling 20-period MA) occurs in the opposite direction.
* **Stop Loss (SL)**: Placed 1-2 ticks *inside* the extreme high/low of the fake breakout (tick size is 10.0 for BTCUSD, 0.1 for XAUUSD) to avoid the stop cascade and slippage at the extremes.
* **Take Profit (TP)**: Targets the Point of Control (POC) of the 120-period balance range.
* **In-Trade Management**: Move stop to break-even when price clears local 5-bar structures or when CVD confirms momentum. Exit immediately on CVD divergence.
* **Session Timing**: 24/7 (No session filter).
* **Risk Management**: Risk 0.5% equity per trade, with a hard maximum daily loss limit of 2% (halts trading for the day).

### BTCUSD (Bitcoin) - M5/M1 Timeframe
* **Results**:
  * **Trades**: 440
  * **Win Rate %**: 11.82%
  * **Net Profit $**: $785.49
  * **Return %**: +78.55%
  * **Profit Factor**: 1.67
  * **Sharpe Ratio**: 1.738
  * **Max Drawdown %**: -9.33%
  * **Status**: **ACTIVE / DEPLOYABLE** (Extremely high yield and outstanding capital efficiency when running 24/7, capitalizing on range consolidations in London/Asian sessions)

### XAUUSD (Gold) - M5/M1 Timeframe
* **Results**:
  * **Trades**: 698
  * **Win Rate %**: 9.46%
  * **Net Profit $**: $359.15
  * **Return %**: +35.92%
  * **Profit Factor**: 1.33
  * **Sharpe Ratio**: 0.932
  * **Max Drawdown %**: -12.60%
  * **Status**: **ACTIVE / DEPLOYABLE** (Maintained positive return and exceptionally low drawdown of -12.60%, demonstrating clear range-bound edge)
