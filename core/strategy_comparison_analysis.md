# Strategy Comparison & Execution Analysis Report

This report provides a detailed comparison between the **ACTIVE / Deployed / Deployable** strategies identified in `optimazation result.xlsx` and their actual operational status inside `main_bot.py`.

---

## 🔍 Executive Summary

A comprehensive audit of the Excel scorecard against the live trading bot configurations (`optimized_config.json`, `main_bot.py`, and the dynamic strategy loader `__init__.py`) revealed **three main categories of strategies**:
1. **Running (6 Strategies):** Fully active, loaded by the bot, and actively checking for trade setups under the current `TREND / MEDIUM` regime.
2. **Regime/Risk Bypassed (20 Strategies):** Implemented in the JSON configurations but currently dormant because the bot's dynamic regime router has selected `TREND` regime or because they are `LOW_RISK` and bypassed by the `MEDIUM` risk routing.
3. **Blocked / Not Loaded (8 Strategies) ⚠️ CRITICAL FINDINGS:** 
   - **Three Custom Strategy Plugins** (Mechanical 4H NY Range, Mastering Gold: Three Pillar, and MTF Crypto Trend) are loaded by the loader but **completely blocked/quarantined** inside `main_bot.py` due to a **naming mismatch** in `PORTFOLIO_WEIGHTS` (resolving to `0%` weight).
   - **AMT Model 2 (Mean-Reverting)** is implemented in Python but **completely omitted** from the strategy loader's `__init__.py` and has no weight in `PORTFOLIO_WEIGHTS`.
   - **Four strategies** are simply not implemented or deployed in the bot at all.

---

## 🛠️ Current Operational Environment (Regime Routing)
The bot's dynamic regime router (`optimized_config.json`) dictates the active rules:
* **BTCUSD Route:** `gemini_regime = "TREND"` | `gemini_risk_level = "MEDIUM"`
* **XAUUSD Route:** `gemini_regime = "TREND"` | `gemini_risk_level = "MEDIUM"`

Because the bot is in **`TREND` regime and `MEDIUM` risk level**, it automatically filters out all `RANGE` strategies and bypasses certain `LOW_RISK` swing rules if a `MEDIUM_RISK` group is present.

---

## ⚠️ Critical Bugs & Execution Blocks Found

### 1. Portfolio Weight Name Mismatches (3 Custom Plugins Blocked)
In `main_bot.py` (lines 1582-1594), custom strategy signals are multiplied by their portfolio weights:
```python
PORTFOLIO_WEIGHTS = {
    "Precision Price Action (PPA)": 0.670,
    "NY Range Strategy": 0.106,
    "MTF Trend Strategy": 0.007,
    "Mastering Gold Strategy": 0.117,
    "London Continuation": 0.100
}
```
If a strategy's name is not in this dictionary, its weight defaults to `0.0` and the trade is aborted:
`logger.warning(f"Skipping strategy {strategy.name}: Weight is 0% (quarantined or unknown).")`

Three of the custom strategies have mismatched names:
* **Mechanical 4H NY Range:** The class returns `self.name = "Mechanical 4H NY Range"`, but the bot looks for `"NY Range Strategy"`. **Weight resolves to 0.0% (Blocked).**
* **Mastering Gold: Three Pillar:** The class returns `self.name = "Mastering Gold: Three Pillar"`, but the bot looks for `"Mastering Gold Strategy"`. **Weight resolves to 0.0% (Blocked).**
* **MTF Crypto Trend:** The class returns `self.name = "MTF Crypto Trend"`, but the bot looks for `"MTF Trend Strategy"`. **Weight resolves to 0.0% (Blocked).**

### 2. AMT Model 2 Custom Strategy Omitted
* **File:** `AI agents/strategies/amt_model2_strategy.py` (`AMTModel2Strategy` class)
* **Status:** This file exists in the directory but is **not imported** inside `AI agents/strategies/__init__.py`. As a result, the custom plugin engine does not load it. Furthermore, it is not present in `PORTFOLIO_WEIGHTS`, meaning it would be skipped even if loaded.

---

## 📊 Comprehensive Strategy Mapping Table

Below is the complete audit of all **34 active/deployed** strategies from the Excel scorecard:

| Row in Excel | Symbol | TF | Strategy Name | Excel Status | Active in Bot (per Excel) | Rule/Class Name | Actual Running Status in `main_bot.py` | Primary Guard/Blocker (If Not Running) |
| :---: | :---: | :---: | :--- | :--- | :---: | :--- | :---: | :--- |
| **1** | XAUUSD | M30 | M30 Range Low Vol Day Trading (SMAxRSI) | ACTIVE (RAW - Deployed) | Yes | `XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1` | ❌ **Inactive** | **Regime Mismatch**: Bypassed because current regime is `TREND`. |
| **2** | XAUUSD | M30 | M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter | ACTIVE (H4 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **3** | BTCUSD | M30 | M30 Range High Vol Day Trading (ATRxMACD) | ACTIVE (RAW - Deployed) | Yes | `BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1` | ❌ **Inactive** | **Regime Mismatch**: Bypassed because current regime is `TREND`. |
| **4** | BTCUSD | M30 | M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter | ACTIVE (H4 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **5** | BTCUSD | M30 | M30 Range High Vol Day Trading (Mom) - RAW | ACTIVE (RAW - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **8** | XAUUSD | M15 | M15 Range Low Vol Day Trading (ATRxSMA) - RAW | ACTIVE (RAW - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **9** | XAUUSD | M15 | M15 Range Low Vol Day Trading (ATRxSMA) + H1 Filter | ACTIVE (H1 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **10** | XAUUSD | M5 | M5 Range Low Vol Scalping (MeanRev) - RAW | ACTIVE (RAW - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **11** | XAUUSD | M5 | M5 Range Low Vol Scalping (MeanRev) + M30 Filter | ACTIVE (M30 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **12** | BTCUSD | M5 | M5 Range Low Vol Scalping (MeanRev) - RAW | ACTIVE (RAW - Deployed) | Yes | `BTCUSD_M5_RANGE_LOW_VOL_SCALPING_LONG_LOW_RISK_MeanRev_v1` | ❌ **Inactive** | **Regime Mismatch**: Bypassed because current regime is `TREND`. |
| **13** | BTCUSD | M5 | M5 Range Low Vol Scalping (MeanRev) + M30 Filter | ACTIVE (M30 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **14** | XAUUSD | M5 | The Mechanical 4-Hour Range Framework | ACTIVE (Deployed/Deployable) | Yes | `NYRange_XAUUSD_M5_LONG/SHORT` | ❌ **Inactive** | **Portfolio Weight Bug**: Mismatched name `"Mechanical 4H NY Range"` vs `"NY Range Strategy"`. Weight is `0.0`. |
| **17** | XAUUSD | H1 | Precision Price Action: 3-Step Profit Formula | ACTIVE (Deployed/Deployable) | Yes | `PPA_XAUUSD_H1_LONG/SHORT` |  **Active** | Runs with 67.0% portfolio weight. |
| **18** | BTCUSD | H1 | Precision Price Action: 3-Step Profit Formula | ACTIVE (Deployed/Deployable) | Yes | `PPA_BTCUSD_H1_LONG/SHORT` |  **Active** | Runs with 67.0% portfolio weight. |
| **19** | BTCUSD | M5 | Session-Based Strategy (London Continuation) | ACTIVE (Deployed/Deployable) | No | `None` |  **Active** | Contrary to Excel description, this runs as a Custom Plugin with 10.0% weight. |
| **22** | XAUUSD | H1 | Mastering Gold: The Three Pillar Strategy for 2026 | ACTIVE (Deployed/Deployable) | Yes | `Gold3P_XAUUSD_H1_LONG` | ❌ **Inactive** | **Portfolio Weight Bug**: Mismatched name `"Mastering Gold: Three Pillar"` vs `"Mastering Gold Strategy"`. Weight is `0.0`. |
| **23** | BTCUSD | M15 | The Multi-Time Frame Crypto Trend Trading Strategy | ACTIVE (Deployed/Deployable) | Yes | `MTF_BTCUSD_M15_LONG/SHORT` | ❌ **Inactive** | **Portfolio Weight Bug**: Mismatched name `"MTF Crypto Trend"` vs `"MTF Trend Strategy"`. Weight is `0.0`. |
| **24** | XAUUSD | M15 | The Multi-Time Frame Crypto Trend Trading Strategy | ACTIVE (Deployed/Deployable) | Yes | `MTF_XAUUSD_M15_LONG/SHORT` | ❌ **Inactive** | **Portfolio Weight Bug**: Mismatched name `"MTF Crypto Trend"` vs `"MTF Trend Strategy"`. Weight is `0.0`. |
| **27** | BTCUSD | M5/M1 | AMT & Order Flow: Model 1 (Trend-Following) | ACTIVE (Deployed/Deployable) | No | `None` |  **Active** | Runs as JSON Config Rule (`BTCUSD_M5_AMT_MODEL1_TREND_FOLLOWING_v1`) because BTCUSD scalping falls back to `LOW_RISK` and matches `TREND` regime. |
| **28** | XAUUSD | M5/M1 | AMT & Order Flow: Model 1 (Trend-Following) | ACTIVE (Deployed/Deployable) | No | `None` |  **Active** | Runs as JSON Config Rule (`XAUUSD_M5_AMT_MODEL1_TREND_FOLLOWING_v1`) because XAUUSD scalping falls back to `LOW_RISK` and matches `TREND` regime. |
| **29** | BTCUSD | M5/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) | ACTIVE (Deployed/Deployable) | Yes | `AMT2_BTCUSD_M1_LONG/SHORT` | ❌ **Inactive** | **Not Loaded / Weight Bug**: Omitted in loader `__init__.py` and has `0.0` portfolio weight. |
| **30** | XAUUSD | M5/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) | ACTIVE (Deployed/Deployable) | Yes | `AMT2_XAUUSD_M1_LONG/SHORT` | ❌ **Inactive** | **Not Loaded / Weight Bug**: Omitted in loader `__init__.py` and has `0.0` portfolio weight. |
| **31** | BTCUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Scaled) | ACTIVE (Deployed/Deployable) | No | `None` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **32** | BTCUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Standard) | ACTIVE (Deployed/Deployable) | No | `None` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **33** | XAUUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Scaled) | ACTIVE (Deployed/Deployable) | No | `None` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **34** | XAUUSD | M15/M1 | AMT & Order Flow: Model 2 (Mean-Reverting) - M15 (Standard) | ACTIVE (Deployed/Deployable) | No | `None` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **35** | BTCUSD | H1 | H1 Range High Vol Day Trading (ATRxMACD) + H4 Filter | ACTIVE (H4 Filter - Deployed) | No | `None` | ❌ **Inactive** | **Not Deployed**: Not present in `optimized_config.json`. |
| **36** | BTCUSD | M1 | Mined Scalping (MACDxBBxVOLU) - RAW | ACTIVE (Mined - Deployed) | Yes | `BTCUSD_M1_RANGE_HIGH_VOL_SCALPING_SHORT_LOW_RISK_MACDxBBxVOLU_v2` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **37** | BTCUSD | M30 | Mined Day Trading (MACDxATRxVOLU) - RAW | ACTIVE (Mined - Deployed) | Yes | `BTCUSD_M30_TREND_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_MACDxATRxVOLU_v1` |  **Active** | Runs as JSON Config Rule. |
| **38** | BTCUSD | H1 | Mined Swing Trading (BBxATRxSMA) - RAW | ACTIVE (Mined - Deployed) | Yes | `BTCUSD_H1_TREND_HIGH_VOL_SWING_TRADING_LONG_LOW_RISK_BBxATRxSMA_v2` |  **Active** | Runs as JSON Config Rule. |
| **39** | XAUUSD | H4 | Mined Swing Trading (SMAxATR) - RAW | ACTIVE (Mined - Deployed) | Yes | `XAUUSD_H4_TREND_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2` | ❌ **Inactive** | **Risk Level Bypass**: Bypassed because risk level is `MEDIUM`, loading the `MEDIUM_RISK` group directly instead of falling back to `LOW_RISK`. |
| **40** | XAUUSD | H4 | Mined Swing Trading (ATRxSMAxMACD) - RAW | ACTIVE (Mined - Deployed) | Yes | `XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_SHORT_LOW_RISK_ATRxSMAxMACD_v2` | ❌ **Inactive** | **Risk Level Bypass**: Bypassed because risk level is `MEDIUM`. |
| **41** | XAUUSD | H4 | Mined Swing Trading (SMAxATR) - RAW | ACTIVE (Mined - Deployed) | Yes | `XAUUSD_H4_RANGE_LOW_VOL_SWING_TRADING_LONG_LOW_RISK_SMAxATR_v2` | ❌ **Inactive** | **Regime Mismatch**: JSON rule is a `RANGE` strategy. |
| **42** | XAUUSD | H4 | Mined Swing Trading (ATRxRSIxMACD) - RAW | ACTIVE (Mined - Deployed) | Yes | `XAUUSD_H4_TREND_HIGH_VOL_SWING_TRADING_LONG_MEDIUM_RISK_ATRxRSIxMACD_v2` |  **Active** | Runs as JSON Config Rule (matches current `TREND/MEDIUM` parameters). |

---

## 🛡️ Built-In System Guards & Safety Filters
Even if a strategy is active and loaded under the current regime/risk setting, a trade might be prevented from executing due to these **12 system guards** built into `main_bot.py`:

1. **Max Open Trades Guard (`MAX_OPEN_TRADES = 6`):** If there are already 6 open positions globally across the Exness MT5 account, any new entry signals will be blocked.
2. **Regime Filter:** Any JSON configuration strategy whose regime key does not contain the current routed regime (e.g. `TREND`) will be skipped.
3. **Risk Level Filter:** Strategies are loaded based on the current routed risk level (e.g., `MEDIUM`). If a style group contains a `MEDIUM_RISK` key, it loads ONLY those and completely bypasses the `LOW_RISK` strategies (like Rows 39 and 40).
4. **Timeframe-Based Cooldown Guardrail:** After a strategy triggers an entry, it cannot enter another trade on the same symbol until **2 bars** have elapsed on its timeframe.
5. **Spread Protection Filter:** For lower timeframes (`M1` and `M5`), if the current market spread is wider than `0.5 * ATR(14)`, the trade is skipped to avoid friction.
6. **Risk-to-Reward (R:R) Guard:** The trade's Take Profit (TP) and Stop Loss (SL) must represent an R:R ratio of at least **1.0**. If `Reward / Risk < 1.0`, the trade is rejected.
7. **Minimum Distance Guard:** Both TP and SL must be placed at least `0.05%` away from the entry price. If they are closer, they are expanded to this minimum distance.
8. **Sunday Trade Protection:** To avoid weekend gaps and market open whipsaws, the bot blocks all new entries on UTC weekday 6 (Sunday), unless the `bypass_sunday` config parameter is explicitly set to `True`.
9. **AI LightGBM Confidence Filter:** If a trained LightGBM machine learning classifier exists for the symbol, it is evaluated. If its entry confidence is below `0.7` (`PERFORMANCE_THRESHOLD`), the trade is blocked.
10. **Market Status Check:** The bot verifies with MT5 that the market session is open and active before executing order requests.
11. **Portfolio Weights Quarantines:** Custom strategies are multiplied by their assigned weights. Any unrecognized strategy (such as the name-mismatched ones) gets a `0.0` weight and is quarantined.
12. **News Blackout Guard:** (Currently **Disabled** per configuration `NEWS_GUARD = None` to rely 100% on technical indicators).

---

## 🛠️ Action Plan: How to Activate the Blocked Strategies

If you would like to run these blocked strategies, we need to make the following minor changes:

### 1. Fix Name Mismatches in `main_bot.py`
We should update the `PORTFOLIO_WEIGHTS` dictionary in `c:/Users/sanaskri/Desktop/main_bot/core/main_bot.py` to match the exact names returned by the custom strategies:
```diff
             PORTFOLIO_WEIGHTS = {
                 "Precision Price Action (PPA)": 0.670,
-                "NY Range Strategy": 0.106,
+                "Mechanical 4H NY Range": 0.106,
-                "MTF Trend Strategy": 0.007,
+                "MTF Crypto Trend": 0.007,
-                "Mastering Gold Strategy": 0.117,
+                "Mastering Gold: Three Pillar": 0.117,
                 "London Continuation": 0.100
             }
```

### 2. Register AMT Model 2 in the Loader
Import and instantiate AMT Model 2 in `c:/Users/sanaskri/Desktop/main_bot/AI agents/strategies/__init__.py`:
```diff
     try:
         from strategies.london_continuation_strategy import LondonContinuationStrategy
         strategies.append(LondonContinuationStrategy())
     except Exception as e:
         logger.error(f"Failed to load London Continuation strategy: {e}")
 
+    try:
+        from strategies.amt_model2_strategy import AMTModel2Strategy
+        strategies.append(AMTModel2Strategy())
+    except Exception as e:
+        logger.error(f"Failed to load AMT Model 2 strategy: {e}")
```
And add `"AMT Model 2 (Mean-Reverting)"` to `PORTFOLIO_WEIGHTS` in `main_bot.py` with an allocated weight (e.g., `0.05` or similar).
