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
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\XAUUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\BTCUSD_AMT_Model_1_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\XAUUSD_AMT_Model_1_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\XAUUSD_AMT_Model_2_Trades.csv"
}

$culture = [System.Globalization.CultureInfo]::InvariantCulture

$results = @()

foreach ($key in $allStrategyFiles.Keys) {
    $file = $allStrategyFiles[$key]
    if (Test-Path $file) {
        $csv = Import-Csv -Path $file
        $totalTrades = $csv.Count
        if ($totalTrades -gt 0) {
            $wins = 0
            $losses = 0
            $netProfit = 0.0
            
            foreach ($row in $csv) {
                $pnl = $null
                foreach ($prop in $row.PSObject.Properties) {
                    if ($prop.Name.ToLower().Trim() -eq "pnl") {
                        $pnl = [double]$prop.Value
                    }
                }
                
                if ($pnl -ne $null) {
                    $netProfit += $pnl
                    if ($pnl -gt 0) {
                        $wins++
                    } else {
                        $losses++
                    }
                }
            }
            
            $winRate = ($wins / $totalTrades) * 100.0
            $avgPnl = $netProfit / $totalTrades
            
            $results += [PSCustomObject]@{
                StrategyName = $key
                TotalTrades = $totalTrades
                WinRate = $winRate
                NetProfit = $netProfit
                AvgProfitPerTrade = $avgPnl
            }
        }
    }
}

# Output sorted results to review
$sortedResults = $results | Sort-Object TotalTrades -Descending

$outputString = "StrategyName,TotalTrades,WinRate,NetProfit,AvgProfitPerTrade`r`n"
foreach ($r in $sortedResults) {
    $outputString += "$($r.StrategyName),$($r.TotalTrades),$($r.WinRate),$($r.NetProfit),$($r.AvgProfitPerTrade)`r`n"
}

$outputFile = "$workspace\scratch\strategy_pnl_breakdown.csv"
$outputString | Out-File -FilePath $outputFile -Encoding utf8
Write-Host "PnL breakdown completed. Sorted results:"
$sortedResults | Format-Table -AutoSize
