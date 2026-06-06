$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"

$allStrategyFiles = @{
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_YES_Trades.csv"
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"
    "XAUUSD_The Mechanical 4-Hour Range Framework" = "$workspace\XAUUSD_NY_Range_Backtest_Trades.csv"
    "XAUUSD_Precision Price Action: 3-Step Profit Formula" = "$workspace\XAUUSD_PPA_Backtest_Trades.csv"
    "BTCUSD_Precision Price Action: 3-Step Profit Formula" = "$workspace\BTCUSD_PPA_Backtest_Trades.csv"
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\BTCUSD_MTF_Trend_Backtest_Trades.csv"
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\XAUUSD_MTF_Trend_Backtest_Trades.csv"
    "BTCUSD_9 and 15 EMA Scalping Strategy" = "$workspace\BTCUSD_9_15_EMA_Scalping_Trades.csv"
    # AMT strategies
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\XAUUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\BTCUSD_AMT_Model_1_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\XAUUSD_AMT_Model_1_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\XAUUSD_AMT_Model_2_Trades.csv"
}

$culture = [System.Globalization.CultureInfo]::InvariantCulture
$formats = @(
    "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
    "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
    "yyyy-MM-dd"
)

function Simulate-Portfolio($strategiesToInclude) {
    $allTrades = @()
    foreach ($key in $strategiesToInclude) {
        $file = $allStrategyFiles[$key]
        if (Test-Path $file) {
            $csv = Import-Csv -Path $file
            foreach ($row in $csv) {
                $exitTime = $null
                $pnl = $null
                
                foreach ($prop in $row.PSObject.Properties) {
                    $name = $prop.Name.ToLower().Trim()
                    if ($name -eq "exit_time" -or $name -eq "time" -or $name -eq "exit") {
                        $exitTime = $prop.Value
                    }
                    elseif ($name -eq "pnl") {
                        $pnl = [double]$prop.Value
                    }
                }
                
                if ($exitTime -and ($pnl -ne $null)) {
                    $parsedDate = $null
                    try {
                        $parsedDate = [datetime]::ParseExact($exitTime.Trim(), $formats, $culture, [System.Globalization.DateTimeStyles]::None)
                    } catch {
                        try {
                            $parsedDate = [datetime]::Parse($exitTime, $culture)
                        } catch {
                            if ($exitTime -match '^\d+(\.\d+)?$') {
                                $val = [double]$exitTime
                                if ($val -lt 1e10) {
                                    $parsedDate = (Get-Date "1970-01-01 00:00:00Z").AddSeconds($val)
                                } else {
                                    $parsedDate = (Get-Date "1970-01-01 00:00:00Z").AddMilliseconds($val)
                                }
                            }
                        }
                    }
                    
                    if ($parsedDate) {
                        $allTrades += [PSCustomObject]@{
                            Strategy = $key
                            ExitTime = $parsedDate
                            PnL = $pnl
                        }
                    }
                }
            }
        }
    }
    
    $sortedTrades = $allTrades | Sort-Object ExitTime
    
    $equity = 1000.0
    $peak = 1000.0
    $minEquity = 1000.0
    $maxDD = 0.0
    $maxDD_dollar = 0.0
    $ddDate = $null
    $wins = 0
    $losses = 0
    
    foreach ($trade in $sortedTrades) {
        $equity += $trade.PnL
        if ($trade.PnL -gt 0) {
            $wins++
        } else {
            $losses++
        }
        
        if ($equity -lt $minEquity) {
            $minEquity = $equity
        }
        if ($equity -gt $peak) {
            $peak = $equity
        }
        $dd = ($equity - $peak) / $peak * 100.0
        if ($dd -lt $maxDD) {
            $maxDD = $dd
            $ddDate = $trade.ExitTime
        }
        $dd_dollar = $peak - $equity
        if ($dd_dollar -gt $maxDD_dollar) {
            $maxDD_dollar = $dd_dollar
        }
    }
    
    $winRate = if ($sortedTrades.Count -gt 0) { ($wins / $sortedTrades.Count) * 100.0 } else { 0.0 }
    
    return [PSCustomObject]@{
        TotalTrades = $sortedTrades.Count
        FinalBalance = $equity
        MinEquity = $minEquity
        NetProfit = $equity - 1000.0
        ReturnPct = (($equity - 1000.0) / 1000.0) * 100.0
        PeakEquity = $peak
        MaxDD = $maxDD
        MaxDD_Dollar = $maxDD_dollar
        DD_Date = $ddDate
        WinRate = $winRate
    }
}

# 1. 12 strategies (Without AMT)
$withoutAMTKeys = @(
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)",
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter",
    "XAUUSD_The Mechanical 4-Hour Range Framework",
    "XAUUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "BTCUSD_9 and 15 EMA Scalping Strategy"
)

# 2. 17 strategies (With AMT - as in the diversity report list)
$withAMT17Keys = @(
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)",
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter",
    "XAUUSD_The Mechanical 4-Hour Range Framework",
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)",
    "XAUUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "BTCUSD_9 and 15 EMA Scalping Strategy",
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)",
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)",
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)",
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)"
)

# 3. 18 strategies (With AMT - including BTCUSD Fabio Valentino)
$withAMT18Keys = @(
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)",
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)",
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)",
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter",
    "XAUUSD_The Mechanical 4-Hour Range Framework",
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)",
    "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)",
    "XAUUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_Precision Price Action: 3-Step Profit Formula",
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy",
    "BTCUSD_9 and 15 EMA Scalping Strategy",
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)",
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)",
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)",
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)"
)

Write-Host "Running simulation Without AMT (12 strategies)..."
$resWithout = Simulate-Portfolio -strategiesToInclude $withoutAMTKeys

Write-Host "Running simulation With AMT (17 strategies version)..."
$resWith17 = Simulate-Portfolio -strategiesToInclude $withAMT17Keys

Write-Host "Running simulation With AMT (18 strategies version)..."
$resWith18 = Simulate-Portfolio -strategiesToInclude $withAMT18Keys

$outputFile = "$workspace\scratch\compare_portfolios_1000_results.txt"

$report = @"
============================================================
PORTFOLIO SIMULATION RESULTS (START BALANCE = `$1,000 USD)
============================================================

1. WITHOUT AMT & ORDER FLOW STRATEGIES (12 Strategies)
------------------------------------------------------------
Total Trades: $($resWithout.TotalTrades)
Win Rate: $([math]::Round($resWithout.WinRate, 2))%
Starting Balance: `$1000.00 USD
Final Balance: $([math]::Round($resWithout.FinalBalance, 2)) USD
Net Profit: $([math]::Round($resWithout.NetProfit, 2)) USD
Return %: $([math]::Round($resWithout.ReturnPct, 2)) %
Peak Equity: $([math]::Round($resWithout.PeakEquity, 2)) USD
Minimum Equity Reached: $([math]::Round($resWithout.MinEquity, 2)) USD (Initial dip: -$([math]::Round(1000.0 - $resWithout.MinEquity, 2)) USD)
Max Drawdown %: $([math]::Round($resWithout.MaxDD, 2))% (occurred around $($resWithout.DD_Date))
Max Drawdown Dollar: $([math]::Round($resWithout.MaxDD_Dollar, 2)) USD

2. WITH AMT & ORDER FLOW STRATEGIES (17 Strategies Version - Omit BTCUSD Fabio)
------------------------------------------------------------
Total Trades: $($resWith17.TotalTrades)
Win Rate: $([math]::Round($resWith17.WinRate, 2))%
Starting Balance: `$1000.00 USD
Final Balance: $([math]::Round($resWith17.FinalBalance, 2)) USD
Net Profit: $([math]::Round($resWith17.NetProfit, 2)) USD
Return %: $([math]::Round($resWith17.ReturnPct, 2)) %
Peak Equity: $([math]::Round($resWith17.PeakEquity, 2)) USD
Minimum Equity Reached: $([math]::Round($resWith17.MinEquity, 2)) USD (Initial dip: -$([math]::Round(1000.0 - $resWith17.MinEquity, 2)) USD)
Max Drawdown %: $([math]::Round($resWith17.MaxDD, 2))% (occurred around $($resWith17.DD_Date))
Max Drawdown Dollar: $([math]::Round($resWith17.MaxDD_Dollar, 2)) USD

3. WITH AMT & ORDER FLOW STRATEGIES (18 Strategies Version - Includes BTCUSD Fabio)
------------------------------------------------------------
Total Trades: $($resWith18.TotalTrades)
Win Rate: $([math]::Round($resWith18.WinRate, 2))%
Starting Balance: `$1000.00 USD
Final Balance: $([math]::Round($resWith18.FinalBalance, 2)) USD
Net Profit: $([math]::Round($resWith18.NetProfit, 2)) USD
Return %: $([math]::Round($resWith18.ReturnPct, 2)) %
Peak Equity: $([math]::Round($resWith18.PeakEquity, 2)) USD
Minimum Equity Reached: $([math]::Round($resWith18.MinEquity, 2)) USD (Initial dip: -$([math]::Round(1000.0 - $resWith18.MinEquity, 2)) USD)
Max Drawdown %: $([math]::Round($resWith18.MaxDD, 2))% (occurred around $($resWith18.DD_Date))
Max Drawdown Dollar: $([math]::Round($resWith18.MaxDD_Dollar, 2)) USD

============================================================
"@

Write-Host $report
$report | Out-File -FilePath $outputFile -Encoding utf8
Write-Host "Results saved to $outputFile"
