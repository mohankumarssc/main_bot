$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"

$allStrategyFiles = @{
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI)" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD_M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI)" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD_M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_YES_Trades.csv"
    "BTCUSD_M30 Range Low Vol Day Trading (VOLUxATRxMACD)" = "$history\BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_NO_Trades.csv"
    "BTCUSD_M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter" = "$history\BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_YES_Trades.csv"
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD)" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"
    "BTCUSD_M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"
    "XAUUSD_The Mechanical 4-Hour Range Framework" = "$workspace\XAUUSD_NY_Range_Backtest_Trades.csv"
    "BTCUSD_The Mechanical 4-Hour Range Framework" = "$workspace\BTCUSD_NY_Range_Backtest_Trades.csv"
    "XAUUSD_Precision Price Action: 3-Step Profit Formula" = "$workspace\XAUUSD_PPA_Backtest_Trades.csv"
    "BTCUSD_Precision Price Action: 3-Step Profit Formula" = "$workspace\BTCUSD_PPA_Backtest_Trades.csv"
    "BTCUSD_The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\BTCUSD_MTF_Trend_Backtest_Trades.csv"
    "XAUUSD_The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\XAUUSD_MTF_Trend_Backtest_Trades.csv"
    "BTCUSD_9 and 15 EMA Scalping Strategy" = "$workspace\BTCUSD_9_15_EMA_Scalping_Trades.csv"
    "XAUUSD_9 and 15 EMA Scalping Strategy" = "$workspace\XAUUSD_9_15_EMA_Scalping_Trades.csv"
    "XAUUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\XAUUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\BTCUSD_AMT_Model_1_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\XAUUSD_AMT_Model_1_Trades.csv"
    "BTCUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
    "XAUUSD_AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\XAUUSD_AMT_Model_2_Trades.csv"
    "XAUUSD_Mastering Gold: The Three Pillar Strategy (H1)" = "$workspace\XAUUSD_Gold_Strategy_H1_Trades.csv"
    "BTCUSD_Mastering Gold: The Three Pillar Strategy (H1)" = "$workspace\BTCUSD_Gold_Strategy_H1_Trades.csv"
}

$culture = [System.Globalization.CultureInfo]::InvariantCulture
$formats = @(
    "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
    "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
    "yyyy-MM-dd"
)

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
            $grossProfit = 0.0
            $grossLoss = 0.0
            $allPnL = @()
            
            foreach ($row in $csv) {
                $pnl = $null
                foreach ($prop in $row.PSObject.Properties) {
                    if ($prop.Name.ToLower().Trim() -eq "pnl") {
                        $pnl = [double]$prop.Value
                    }
                }
                
                if ($pnl -ne $null) {
                    $netProfit += $pnl
                    $allPnL += $pnl
                    if ($pnl -gt 0) {
                        $wins++
                        $grossProfit += $pnl
                    } else {
                        $losses++
                        $grossLoss += [math]::Abs($pnl)
                    }
                }
            }
            
            # Reconstruct equity curve for Max Drawdown calculation starting at $1000
            $equity = 1000.0
            $peak = 1000.0
            $maxDD = 0.0
            foreach ($p in $allPnL) {
                $equity += $p
                if ($equity -gt $peak) {
                    $peak = $equity
                }
                $dd = ($equity - $peak) / $peak * 100.0
                if ($dd -lt $maxDD) {
                    $maxDD = $dd
                }
            }
            
            $winRate = ($wins / $totalTrades) * 100.0
            $avgPnl = $netProfit / $totalTrades
            $pf = if ($grossLoss -gt 0) { $grossProfit / $grossLoss } else { 999.0 }
            
            # Split symbol and strategy name correctly using split on '_'
            $parts = $key -split '_', 2
            $symbol = $parts[0]
            $stratName = $parts[1]
            
            $results += [PSCustomObject]@{
                Symbol = $symbol
                Strategy = $stratName
                Trades = $totalTrades
                WinRate = $winRate
                NetProfit = $netProfit
                AvgProfit = $avgPnl
                ProfitFactor = $pf
                MaxDD = $maxDD
            }
        }
    }
}

$sortedResults = $results | Sort-Object Symbol, Strategy

# Write markdown table
$md = @"
# Complete Strategy Scorecard (Individual Results)
Starting Balance: **`$1,000 USD** per strategy

Below is the complete scorecard for all 18 strategy configurations, calculated directly from their backtest trade log CSVs.

| Symbol | Strategy Name | Trades | Win Rate % | Net Profit | Avg Profit/Trade | Profit Factor | Max Drawdown % |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
"@

foreach ($r in $sortedResults) {
    $symbol = $r.Symbol
    $strat = $r.Strategy
    $trades = $r.Trades
    $wr = '{0:N2}%' -f $r.WinRate
    $profitVal = $r.NetProfit
    $profit = if ($profitVal -ge 0) { '$' + ('{0:N2}' -f $profitVal) } else { '-$' + ('{0:N2}' -f [math]::Abs($profitVal)) }
    $avgVal = $r.AvgProfit
    $avg = if ($avgVal -ge 0) { '$' + ('{0:N2}' -f $avgVal) } else { '-$' + ('{0:N2}' -f [math]::Abs($avgVal)) }
    $pf = '{0:N2}' -f $r.ProfitFactor
    $dd = '{0:N2}%' -f $r.MaxDD
    
    $md += "`n| $symbol | $strat | $trades | $wr | **$profit** | $avg | $pf | $dd |"
}

$mdFile = "$workspace\scratch\all_strategies_scorecard.md"
$md | Out-File -FilePath $mdFile -Encoding utf8
Write-Host "All strategy metrics calculated and saved to $mdFile"

$sortedResults | Format-Table -AutoSize
