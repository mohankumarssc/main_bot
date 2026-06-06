$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"

$strategyFiles = @{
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
}

$allTrades = @()
$culture = [System.Globalization.CultureInfo]::InvariantCulture

foreach ($key in $strategyFiles.Keys) {
    $file = $strategyFiles[$key]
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
                $formats = @(
                    "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
                    "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
                    "yyyy-MM-dd"
                )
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

# Sort chronologically by exit time
$sortedTrades = $allTrades | Sort-Object ExitTime

# Run simulation with 1000 baseline
$equity = 1000.0
$peak = 1000.0
$minEquity = 1000.0
$maxDD = 0.0
$maxDD_dollar = 0.0
$ddDate = $null

foreach ($trade in $sortedTrades) {
    $equity += $trade.PnL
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

Write-Host "-------------------------------"
Write-Host "SIMULATION RESULTS WITH START BALANCE = $1,000 USD"
Write-Host "Total Trades: $($sortedTrades.Count)"
Write-Host "Starting Balance: $1000.00 USD"
Write-Host "Final Balance: $equity USD"
Write-Host "Minimum Equity Reached: $minEquity USD"
Write-Host "Net Profit: $($equity - 1000.0) USD"
Write-Host "Return %: $((($equity - 1000.0) / 1000.0) * 100.0) %"
Write-Host "Peak Equity: $peak USD"
Write-Host "Max Drawdown %: $maxDD % (occurred around $($ddDate))"
Write-Host "Max Drawdown Dollar: $maxDD_dollar USD"
Write-Host "-------------------------------"
