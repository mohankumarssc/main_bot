$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"

$strategyFiles = @{
    "XAUUSD_Fabio" = "$workspace\XAUUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD_Fabio" = "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
    "XAUUSD_Model2" = "$workspace\XAUUSD_AMT_Model_2_Trades.csv"
    "BTCUSD_Model2" = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
    "BTCUSD_EMA" = "$workspace\BTCUSD_9_15_EMA_Scalping_Trades.csv"
    "XAUUSD_EMA" = "$workspace\XAUUSD_9_15_EMA_Scalping_Trades.csv"
    "BTCUSD_Model1" = "$workspace\BTCUSD_AMT_Model_1_Trades.csv"
    "XAUUSD_Model1" = "$workspace\XAUUSD_AMT_Model_1_Trades.csv"
}

$culture = [System.Globalization.CultureInfo]::InvariantCulture
$formats = @(
    "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
    "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
    "yyyy-MM-dd"
)

function Optimize-Strategy($name, $file) {
    if (-not (Test-Path $file)) {
        return $null
    }
    
    # Load all trades into memory
    $csv = Import-Csv -Path $file
    $trades = @()
    foreach ($row in $csv) {
        $exitTime = $null
        $entryTime = $null
        $pnl = $null
        $dir = $null
        
        foreach ($prop in $row.PSObject.Properties) {
            $pname = $prop.Name.ToLower().Trim()
            if ($pname -eq "exit_time" -or $pname -eq "time" -or $pname -eq "exit") {
                $exitTime = $prop.Value
            }
            elseif ($pname -eq "entry_time" -or $pname -eq "entry") {
                $entryTime = $prop.Value
            }
            elseif ($pname -eq "pnl") {
                $pnl = [double]$prop.Value
            }
            elseif ($pname -eq "direction" -or $pname -eq "dir") {
                $dir = $prop.Value.ToUpper().Trim()
            }
        }
        
        if ($entryTime -and ($pnl -ne $null)) {
            $parsedDate = $null
            try {
                $parsedDate = [datetime]::ParseExact($entryTime.Trim(), $formats, $culture, [System.Globalization.DateTimeStyles]::None)
            } catch {
                try {
                    $parsedDate = [datetime]::Parse($entryTime, $culture)
                } catch {}
            }
            
            if ($parsedDate) {
                $trades += [PSCustomObject]@{
                    EntryTime = $parsedDate
                    PnL = $pnl
                    Direction = $dir
                }
            }
        }
    }
    
    if ($trades.Count -eq 0) {
        return $null
    }
    
    # Baseline Metrics
    $baseProfit = 0.0
    $baseWins = 0
    foreach ($t in $trades) {
        $baseProfit += $t.PnL
        if ($t.PnL -gt 0) { $baseWins++ }
    }
    $baseWinRate = ($baseWins / $trades.Count) * 100.0
    
    # Sweep Filters
    $bestFilter = $null
    $bestScore = -1e9  # We want to maximize profit factor * net profit, or profit efficiency
    
    # Filter Types:
    # 1. Direction: BOTH, LONG-ONLY, SHORT-ONLY
    # 2. Session: ALL, LONDON-NY (07:00 - 18:00 UTC), NY-ONLY (12:00 - 20:00 UTC), ASIA-LONDON (00:00 - 12:00 UTC)
    # 3. Days: ALL, WEEKDAYS-ONLY (Mon-Fri)
    
    $directions = @("BOTH", "LONG", "SHORT")
    $sessions = @(
        @{ Name = "ALL"; Start = 0; End = 24 },
        @{ Name = "LONDON-NY"; Start = 7; End = 18 },
        @{ Name = "NY-ONLY"; Start = 12; End = 20 },
        @{ Name = "ASIA-LONDON"; Start = 0; End = 12 }
    )
    $dayFilters = @("ALL", "WEEKDAYS")
    
    foreach ($dirOpt in $directions) {
        foreach ($sess in $sessions) {
            foreach ($dayOpt in $dayFilters) {
                # Apply filter
                $filtered = @()
                $wins = 0
                $losses = 0
                $netProfit = 0.0
                $grossProfit = 0.0
                $grossLoss = 0.0
                
                foreach ($t in $trades) {
                    # Direction Filter
                    if ($dirOpt -ne "BOTH" -and $t.Direction -ne $dirOpt) {
                        continue
                    }
                    
                    # Session Hour Filter
                    $hour = $t.EntryTime.Hour
                    if ($sess.Name -ne "ALL") {
                        if ($hour -lt $sess.Start -or $hour -gt $sess.End) {
                            continue
                        }
                    }
                    
                    # Day of Week Filter
                    $day = $t.EntryTime.DayOfWeek
                    if ($dayOpt -eq "WEEKDAYS") {
                        if ($day -eq [DayOfWeek]::Saturday -or $day -eq [DayOfWeek]::Sunday) {
                            continue
                        }
                    }
                    
                    $filtered += $t
                    $netProfit += $t.PnL
                    if ($t.PnL -gt 0) {
                        $wins++
                        $grossProfit += $t.PnL
                    } else {
                        $losses++
                        $grossLoss += [math]::Abs($t.PnL)
                    }
                }
                
                $count = $filtered.Count
                if ($count -ge 10) {
                    $winRate = ($wins / $count) * 100.0
                    $pf = if ($grossLoss -gt 0) { $grossProfit / $grossLoss } else { 999.0 }
                    
                    # Score function: we want high win rate and high profit factor, and decent profit
                    # Score = NetProfit * PF * (WinRate / 100)
                    $score = $netProfit * $pf
                    
                    if ($score -gt $bestScore) {
                        $bestScore = $score
                        $bestFilter = @{
                            Direction = $dirOpt
                            Session = $sess.Name
                            DayFilter = $dayOpt
                            Trades = $count
                            WinRate = $winRate
                            NetProfit = $netProfit
                            ProfitFactor = $pf
                        }
                    }
                }
            }
        }
    }
    
    return @{
        Strategy = $name
        BaseTrades = $trades.Count
        BaseProfit = $baseProfit
        BaseWinRate = $baseWinRate
        Best = $bestFilter
    }
}

Write-Host "Optimizing 5 inefficient strategies..."
$reports = @()

foreach ($key in $strategyFiles.Keys) {
    if ($key -match "Fabio" -or $key -match "Model2" -or $key -match "EMA" -or $key -match "Model1") {
        Write-Host "Analyzing $key..."
        $opt = Optimize-Strategy -name $key -file $strategyFiles[$key]
        if ($opt -and $opt.Best) {
            $reports += $opt
        }
    }
}

$outputFile = "$workspace\scratch\optimized_strategies_results.txt"

$reportString = "============================================================`r`n"
$reportString += "STRATEGY OPTIMIZATION RESULTS`r`n"
$reportString += "============================================================`r`n`r`n"

foreach ($r in $reports) {
    $reportString += "Strategy: $($r.Strategy)`r`n"
    $reportString += "------------------------------------------------------------`r`n"
    $reportString += "BASELINE (No Filters):`r`n"
    $reportString += "  Trades: $($r.BaseTrades)`r`n"
    $reportString += "  Win Rate: $([math]::Round($r.BaseWinRate, 2))%`r`n"
    $reportString += "  Net Profit: $#[math]::Round($r.BaseProfit, 2) USD`r`n`r`n"
    $reportString += "OPTIMIZED (Best Filters found):`r`n"
    $reportString += "  Filters: Direction=$($r.Best.Direction) | Session=$($r.Best.Session) | Days=$($r.Best.DayFilter)`r`n"
    $reportString += "  Trades: $($r.Best.Trades) (Cut: $([math]::Round((1 - ($r.Best.Trades / $r.BaseTrades)) * 100, 1))%)`r`n"
    $reportString += "  Win Rate: $([math]::Round($r.Best.WinRate, 2))% (Improvement: +$([math]::Round($r.Best.WinRate - $r.BaseWinRate, 2))%)`r`n"
    $reportString += "  Net Profit: $([math]::Round($r.Best.NetProfit, 2)) USD`r`n"
    $reportString += "  Profit Factor: $([math]::Round($r.Best.ProfitFactor, 2))`r`n"
    $reportString += "============================================================`r`n`r`n"
}

Write-Host $reportString
$reportString | Out-File -FilePath $outputFile -Encoding utf8
Write-Host "Results saved to $outputFile"
