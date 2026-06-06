# DuckDB Database Trade Performance Analysis Report
This report analyzes the recorded live/historical trades logged in the local SQLite databases using SQL queries via DuckDB.

## Performance Analysis for **BTCUSD**
- **Total Trades:** 60
- **Win Rate:** 56.67% (34 wins, 26 losses)
- **Net Profit:** $512.98
- **Profit Factor:** 2.10
- **Average Trade Duration:** 99.8 bars

### Directional Performance (BUY vs. SELL)
| direction   |   count |   win_rate_pct |   net_profit |   avg_duration_bars |
|:------------|--------:|---------------:|-------------:|--------------------:|
| SELL        |      25 |          60    |       236.13 |                95.2 |
| BUY         |      35 |          54.29 |       276.84 |               103.1 |

### Volatility Regime Performance
| volatility_regime   |   count |   win_rate_pct |   net_profit |   avg_volatility |
|:--------------------|--------:|---------------:|-------------:|-----------------:|
| HIGH                |      18 |          44.44 |        38.2  |          0.00117 |
| NORMAL              |      25 |          60    |       298.77 |          0.00121 |
| LOW                 |      17 |          64.71 |       176.01 |          0.00117 |

### Indicator Profiles (Wins vs. Losses)
| result   |   count |   avg_rsi |   avg_atr |   avg_spread |   avg_momentum |
|:---------|--------:|----------:|----------:|-------------:|---------------:|
| LOSS     |      26 |     51.6  |   81.9807 |        31.85 |        -0.0002 |
| WIN      |      34 |     47.25 |   80.2504 |        28.2  |         0.0008 |

### Performance by Day of Week (0=Monday, 6=Sunday)
|   day_of_week |   count |   win_rate_pct |   net_profit |
|--------------:|--------:|---------------:|-------------:|
|             0 |      11 |          63.64 |       187.43 |
|             1 |       5 |          80    |       103.34 |
|             2 |      11 |          54.55 |        77.24 |
|             3 |       8 |          50    |        35.75 |
|             4 |      10 |          70    |       112.84 |
|             5 |       9 |          66.67 |       110.62 |
|             6 |       6 |           0    |      -114.24 |

==================================================


## Performance Analysis for **XAUUSD**
- **Total Trades:** 60
- **Win Rate:** 58.33% (35 wins, 25 losses)
- **Net Profit:** $675.76
- **Profit Factor:** 2.47
- **Average Trade Duration:** 100.0 bars

### Directional Performance (BUY vs. SELL)
| direction   |   count |   win_rate_pct |   net_profit |   avg_duration_bars |
|:------------|--------:|---------------:|-------------:|--------------------:|
| BUY         |      29 |          48.28 |       182.6  |                99.2 |
| SELL        |      31 |          67.74 |       493.16 |               100.7 |

### Volatility Regime Performance
| volatility_regime   |   count |   win_rate_pct |   net_profit |   avg_volatility |
|:--------------------|--------:|---------------:|-------------:|-----------------:|
| NORMAL              |      16 |          75    |       351.79 |          0.00148 |
| LOW                 |      23 |          52.17 |       166.31 |          0.00152 |
| HIGH                |      21 |          52.38 |       157.67 |          0.00152 |

### Indicator Profiles (Wins vs. Losses)
| result   |   count |   avg_rsi |   avg_atr |   avg_spread |   avg_momentum |
|:---------|--------:|----------:|----------:|-------------:|---------------:|
| WIN      |      35 |     46.5  |    3.5225 |         0.75 |        -0      |
| LOSS     |      25 |     48.33 |    3.562  |         0.8  |         0.0004 |

### Performance by Day of Week (0=Monday, 6=Sunday)
|   day_of_week |   count |   win_rate_pct |   net_profit |
|--------------:|--------:|---------------:|-------------:|
|             0 |       9 |          55.56 |       116.76 |
|             1 |      11 |          72.73 |       170.81 |
|             2 |       4 |          50    |        26.62 |
|             3 |      11 |          63.64 |       149.74 |
|             4 |       8 |          75    |       177.69 |
|             5 |      10 |          50    |        53.96 |
|             6 |       7 |          28.57 |       -19.82 |

==================================================
