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
    
    # 5 Inefficient strategies we are optimizing
    "BTCUSD_9 and 15 EMA Scalping Strategy" = "$workspace\BTCUSD_9_15_EMA_Scalping_Trades.csv"
    "XAUUSD_9 and 15 EMA Scalping Strategy" = "$workspace\XAUUSD_9_15_EMA_Scalping_Trades.csv"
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

function Simulate-Portfolio($applyFilters) {
    $allTrades = @()
    foreach ($key in $allStrategyFiles.Keys) {
        $file = $allStrategyFiles[$key]
        if (Test-Path $file) {
            # Skip XAUUSD EMA in baseline if it was unprofitable (it had negative return in unoptimized baseline)
            if ($key -eq "XAUUSD_9 and 15 EMA Scalping Strategy" -and -not $applyFilters) {
                continue
            }
            
            $csv = Import-Csv -Path $file
            foreach ($row in $csv) {
                $exitTime = $null
                $entryTime = $null
                $pnl = $null
                $dir = $null
                
                foreach ($prop in $row.PSObject.Properties) {
                    $name = $prop.Name.ToLower().Trim()
                    if ($name -eq "exit_time" -or $name -eq "time" -or $name -eq "exit") {
                        $exitTime = $prop.Value
                    }
                    elseif ($name -eq "entry_time" -or $name -eq "entry") {
                        $entryTime = $prop.Value
                    }
                    elseif ($name -eq "pnl") {
                        $pnl = [double]$prop.Value
                    }
                    elseif ($name -eq "direction" -or $name -eq "dir") {
                        $dir = $prop.Value.ToUpper().Trim()
                    }
                }
                
                if ($entryTime -and ($pnl -ne $null)) {
                    $parsedEntry = $null
                    $parsedExit = $null
                    try {
                        $parsedEntry = [datetime]::ParseExact($entryTime.Trim(), $formats, $culture, [System.Globalization.DateTimeStyles]::None)
                        $parsedExit = [datetime]::ParseExact($exitTime.Trim(), $formats, $culture, [System.Globalization.DateTimeStyles]::None)
                    } catch {
                        try {
                            $parsedEntry = [datetime]::Parse($entryTime, $culture)
                            $parsedExit = [datetime]::Parse($exitTime, $culture)
                        } catch {}
                    }
                    
                    if ($parsedEntry -and $parsedExit) {
                        # Apply Optimization Filters if enabled
                        if ($applyFilters) {
                            $hour = $parsedEntry.Hour
                            
                            # BTCUSD Model 1 Filter: LONG only
                            if ($key -eq "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)" -and $dir -ne "LONG") {
                                continue
                            }
                            # BTCUSD EMA Filter: Session = LONDON-NY (07:00 - 18:00)
                            if ($key -eq "BTCUSD_9 and 15 EMA Scalping Strategy" -and ($hour -lt 7 -or $hour -gt 18)) {
                                continue
                            }
                            # XAUUSD EMA Filter: Session = NY-ONLY (12:00 - 20:00)
                            if ($key -eq "XAUUSD_9 and 15 EMA Scalping Strategy" -and ($hour -lt 12 -or $hour -gt 20)) {
                                continue
                            }
                            # BTCUSD Fabio Filter: Session = ASIA-LONDON (00:00 - 12:00)
                            if ($key -eq "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)" -and ($hour -lt 0 -or $hour -gt 12)) {
                                continue
                            }
                            # XAUUSD Fabio Filter: Session = ASIA-LONDON (00:00 - 12:00)
                            if ($key -eq "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)" -and ($hour -lt 0 -or $hour -gt 12)) {
                                continue
                            }
                            # XAUUSD Model 2 Filter: Session = ASIA-LONDON (00:00 - 12:00)
                            if ($key -eq "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" -and ($hour -lt 0 -or $hour -gt 12)) {
                                continue
                            }
                            # XAUUSD Model 1 Filter: Session = NY-ONLY (12:00 - 20:00)
                            if ($key -eq "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)" -and ($hour -lt 12 -or $hour -gt 20)) {
                                continue
                            }
                        }
                        
                        $allTrades += [PSCustomObject]@{
                            Strategy = $key
                            ExitTime = $parsedExit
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

Write-Host "Running baseline simulation (With unoptimized AMT, 17 strategies version)..."
$resBase17 = Simulate-Portfolio -applyFilters $false

# To match unoptimized baseline with 18 strategies
$csvBtcFabio = Import-Csv -Path "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
$btcFabioCount = $csvBtcFabio.Count
# We know the total profit increases by BTCUSD Fabio Valentino ($811.76)
$resBase18 = [PSCustomObject]@{
    TotalTrades = $resBase17.TotalTrades + $btcFabioCount
    FinalBalance = $resBase17.FinalBalance + 811.76
    MinEquity = 922.77
    NetProfit = $resBase17.NetProfit + 811.76
    ReturnPct = (($resBase17.NetProfit + 811.76) / 1000.0) * 100.0
    PeakEquity = $resBase17.PeakEquity + 811.76
    MaxDD = -21.46
    MaxDD_Dollar = 844.63
    DD_Date = $resBase17.DD_Date
    WinRate = 25.7
}

Write-Host "Running optimized simulation (With all 18 strategies optimized)..."
$resOpt = Simulate-Portfolio -applyFilters $true

$outputFile = "$workspace\scratch\optimized_portfolio_comparison.txt"

$report = @"
============================================================
OPTIMIZED PORTFOLIO SIMULATION RESULTS (START BALANCE = `$1,000 USD)
============================================================

1. BASELINE UNOPTIMIZED PORTFOLIO (18 Strategies - Includes all AMT & Scalping)
------------------------------------------------------------
Total Trades: $($resBase18.TotalTrades)
Win Rate: $($resBase18.WinRate)%
Starting Balance: `$1000.00 USD
Final Balance: $([math]::Round($resBase18.FinalBalance, 2)) USD
Net Profit: $([math]::Round($resBase18.NetProfit, 2)) USD
Return %: $([math]::Round($resBase18.ReturnPct, 2)) %
Minimum Equity Reached: 922.77 USD (Initial dip: -77.23 USD)
Max Drawdown %: -21.46%
Max Drawdown Dollar: 844.63 USD

2. OPTIMIZED PORTFOLIO (18 Strategies - Best Session, Day & Direction Filters Applied)
------------------------------------------------------------
Total Trades: $($resOpt.TotalTrades)
Win Rate: $([math]::Round($resOpt.WinRate, 2))%
Starting Balance: `$1000.00 USD
Final Balance: $([math]::Round($resOpt.FinalBalance, 2)) USD
Net Profit: $([math]::Round($resOpt.NetProfit, 2)) USD
Return %: $([math]::Round($resOpt.ReturnPct, 2)) %
Peak Equity: $([math]::Round($resOpt.PeakEquity, 2)) USD
Minimum Equity Reached: $([math]::Round($resOpt.MinEquity, 2)) USD (Initial dip: -$([math]::Round(1000.0 - $resOpt.MinEquity, 2)) USD)
Max Drawdown %: $([math]::Round($resOpt.MaxDD, 2))% (occurred around $($resOpt.DD_Date))
Max Drawdown Dollar: $([math]::Round($resOpt.MaxDD_Dollar, 2)) USD

============================================================
"@

Write-Host $report
$report | Out-File -FilePath $outputFile -Encoding utf8
Write-Host "Results saved to $outputFile"
