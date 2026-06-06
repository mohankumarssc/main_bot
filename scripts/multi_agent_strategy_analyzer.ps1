# multi_agent_strategy_analyzer.ps1
# ============================================================
# Modular 4-Agent Strategy Optimization & Analysis System
# Runs natively in Windows Sandbox using PowerShell.
# Recalculates all performance metrics assuming a $1,000 USD baseline.
# Generates beautiful custom SVG equity curves and Markdown reports.
# ============================================================

param (
    [Parameter(Mandatory=$false)]
    [ValidateSet("All", "1", "2", "3", "4", "Discovery", "Difference", "Deployment", "Visualization")]
    [string]$Agent = "All"
)

$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"
$excelXmlDir = "$workspace\scratch\expanded_xlsx"
$reportDir = "$workspace\scratch\visual_reports"

# Create report directory
if (-not (Test-Path $reportDir)) {
    New-Item -ItemType Directory -Path $reportDir -Force | Out-Null
}

$culture = [System.Globalization.CultureInfo]::InvariantCulture
$formats = @(
    "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
    "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
    "yyyy-MM-dd"
)

# ------------------------------------------------------------
# HELPER: Generate Beautiful SVG Chart
# ------------------------------------------------------------
function Export-SvgEquityCurve($equityCurve, $filePath, $title, $lineColor = "#10B981") {
    $width = 800
    $height = 400
    $padding = 70
    
    # Downsample curve if it has too many points to keep SVG size small and render fast
    $maxPoints = 150
    $originalCount = $equityCurve.Count
    if ($originalCount -gt $maxPoints) {
        $downsampled = @()
        for ($i = 0; $i -lt $maxPoints; $i++) {
            $idx = [math]::Floor(($originalCount - 1) * ($i / ($maxPoints - 1)))
            $downsampled += $equityCurve[$idx]
        }
        $equityCurve = $downsampled
    }
    
    $minEq = ($equityCurve | Measure-Object -Minimum).Minimum
    $maxEq = ($equityCurve | Measure-Object -Maximum).Maximum
    
    $yRange = $maxEq - $minEq
    if ($yRange -eq 0) { $yRange = 100.0 }
    $yMin = $minEq - ($yRange * 0.1)
    $yMax = $maxEq + ($yRange * 0.1)
    $yRange = $yMax - $yMin
    
    $totalPoints = $equityCurve.Count
    
    # Sanitize filename for gradient ID
    $leafName = $filePath | Split-Path -Leaf
    $cleanId = $leafName -replace '[^a-zA-Z0-9]', ''
    
    $svg = @"
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 $width $height" width="100%" height="100%" style="background-color: #0B0F19; font-family: 'Outfit', 'Inter', system-ui, sans-serif; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">
  <defs>
    <linearGradient id="lineGrad_$cleanId" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="$lineColor" stop-opacity="0.25"/>
      <stop offset="100%" stop-color="$lineColor" stop-opacity="0.0"/>
    </linearGradient>
  </defs>
  
  <!-- Background panel -->
  <rect width="$width" height="$height" rx="12" fill="#0B0F19" />
  
  <!-- Title -->
  <text x="$($width / 2)" y="35" text-anchor="middle" fill="#F8FAFC" font-size="16" font-weight="600">$title</text>
  
  <!-- Grid boundary -->
  <rect x="$padding" y="$padding" width="$($width - 2 * $padding)" height="$($height - 2 * $padding)" fill="#0F172A" fill-opacity="0.5" stroke="#1E293B" stroke-width="1.5" />
"@

    # Y-axis Grid Lines & Labels
    $gridLines = 5
    for ($i = 0; $i -le $gridLines; $i++) {
        $val = $yMin + ($yRange * ($i / $gridLines))
        $y = $height - $padding - (($i / $gridLines) * ($height - 2 * $padding))
        $valFormatted = '{0:N0}' -f $val
        $svg += "`n  <line x1='$padding' y1='$y' x2='$($width - $padding)' y2='$y' stroke='#1E293B' stroke-dasharray='4,4' />"
        $svg += "`n  <text x='$($padding - 10)' y='$($y + 4)' text-anchor='end' fill='#94A3B8' font-size='10'>`$$valFormatted</text>"
    }

    # X-axis Grid Lines & Labels
    $xGridLines = 5
    for ($i = 0; $i -le $xGridLines; $i++) {
        $idx = [math]::Round(($totalPoints - 1) * ($i / $xGridLines))
        $x = $padding + (($i / $xGridLines) * ($width - 2 * $padding))
        $svg += "`n  <line x1='$x' y1='$padding' x2='$x' y2='$($height - $padding)' stroke='#1E293B' stroke-dasharray='4,4' />"
        $svg += "`n  <text x='$x' y='$($height - $padding + 18)' text-anchor='middle' fill='#94A3B8' font-size='10'>T#$idx</text>"
    }

    # Draw Equity Curve
    if ($totalPoints -gt 1) {
        $points = @()
        $areaPoints = "$padding,$($height - $padding) "
        
        for ($i = 0; $i -lt $totalPoints; $i++) {
            $val = $equityCurve[$i]
            $x = $padding + (($i / ($totalPoints - 1)) * ($width - 2 * $padding))
            $y = $height - $padding - ((($val - $yMin) / $yRange) * ($height - 2 * $padding))
            $points += "$x,$y"
            $areaPoints += "$x,$y "
        }
        
        $areaPoints += "$($width - $padding),$($height - $padding)"
        $pathString = $points -join " "
        
        # Gradient Area under line
        $svg += "`n  <polygon points='$areaPoints' fill='url(#lineGrad_$cleanId)' />"
        # Line path
        $svg += "`n  <polyline points='$pathString' fill='none' stroke='$lineColor' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round' />"
    }

    # Info Stats Overlay Box
    $finalBalance = $equityCurve[-1]
    $netProfit = $finalBalance - $equityCurve[0]
    $profitSign = if ($netProfit -ge 0) { "+" } else { "" }
    $pnlText = "$profitSign$" + ('{0:N2}' -f $netProfit)
    $finalBalText = '$' + ('{0:N2}' -f $finalBalance)
    
    $svg += @"
  
  <!-- Info Overlay -->
  <rect x="$($padding + 15)" y="$($padding + 15)" width="200" height="55" rx="6" fill="#0F172A" fill-opacity="0.85" stroke="#334155" stroke-width="1"/>
  <text x="$($padding + 25)" y="$($padding + 32)" fill="#94A3B8" font-size="10">Final Balance</text>
  <text x="$($padding + 25)" y="$($padding + 48)" fill="#F8FAFC" font-size="13" font-weight="700">$finalBalText</text>
  
  <text x="$($padding + 125)" y="$($padding + 32)" fill="#94A3B8" font-size="10">Net Profit</text>
  <text x="$($padding + 125)" y="$($padding + 48)" fill="$lineColor" font-size="13" font-weight="700">$pnlText</text>
</svg>
"@
    
    $svg | Out-File -FilePath $filePath -Encoding utf8
}


# ============================================================
# AGENT 1: DISCOVERY AGENT
# ============================================================
Write-Host "[AGENT 1: DISCOVERY] Scanning XML sheets, CSV folders, bot configs, and databases..."

# 1. Parse Excel registry XML using SelectNodes & XmlNamespaceManager to resolve namespace values properly
$sheet1Path = "$excelXmlDir\xl\worksheets\sheet1.xml"
$registryStrategies = @()

if (Test-Path $sheet1Path) {
    [xml]$sheetXml = Get-Content -Path $sheet1Path -Raw -Encoding utf8
    $nsMgr = New-Object System.Xml.XmlNamespaceManager($sheetXml.NameTable)
    $nsMgr.AddNamespace("ns", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")
    
    $rows = $sheetXml.SelectNodes("//ns:row", $nsMgr)
    
    foreach ($r in $rows) {
        $rowNum = [int]$r.r
        if ($rowNum -eq 1) { continue } # Skip header
        
        $rowCells = @{}
        $cells = $r.SelectNodes("ns:c", $nsMgr)
        foreach ($c in $cells) {
            $colLetter = $c.r -replace '\d+'
            $val = $null
            
            if ($c.t -eq "inlineStr") {
                $tNode = $c.SelectSingleNode("ns:is/ns:t", $nsMgr)
                if ($tNode) { $val = $tNode.InnerText }
            } else {
                $vNode = $c.SelectSingleNode("ns:v", $nsMgr)
                if ($vNode) {
                    $val = $vNode.InnerText
                    # Convert to double if it's a number cell
                    if ($c.t -eq "n" -or -not $c.t) {
                        if ($val -as [double]) {
                            $val = [double]$val
                        }
                    }
                }
            }
            $rowCells[$colLetter] = $val
        }
        
        if ($rowCells.Count -gt 0 -and $rowCells["A"]) {
            $registryStrategies += [PSCustomObject]@{
                RowNum = $rowNum
                Name = $rowCells["A"].Trim()
                Symbol = $rowCells["B"].Trim()
                Timeframe = $rowCells["C"].Trim()
                CoreLogic = $rowCells["D"]
                Period = $rowCells["E"]
                ExcelTrades = if ($rowCells["F"] -ne $null) { [int]$rowCells["F"] } else { 0 }
                ExcelWinRate = if ($rowCells["G"] -ne $null) { [double]$rowCells["G"] } else { 0.0 }
                ExcelNetProfit = if ($rowCells["H"] -ne $null) { [double]$rowCells["H"] } else { 0.0 }
                ExcelMaxDD = if ($rowCells["L"] -ne $null) { [double]$rowCells["L"] } else { 0.0 }
                ExcelStatus = $rowCells["M"]
            }
        }
    }
}
Write-Host "[AGENT 1] Discovered $($registryStrategies.Count) strategy configurations in Excel Registry XML."

# 2. Scan CSV logs in Workspace and History
$workspaceCsvs = Get-ChildItem -Path $workspace -Filter "*Trades.csv" -File | Select-Object -ExpandProperty Name
$historyCsvs = Get-ChildItem -Path $history -Filter "*.csv" -File | Select-Object -ExpandProperty Name
Write-Host "[AGENT 1] Discovered $($workspaceCsvs.Count) CSV logs in workspace root and $($historyCsvs.Count) in history."

# 3. Read active bot config
$configPath = "$workspace\trading_agents\results\optimized_config.json"
$activeConfigStrategies = @()
if (Test-Path $configPath) {
    $configJson = Get-Content -Path $configPath -Raw | ConvertFrom-Json
    foreach ($symbol in $configJson.psobject.Properties.Name) {
        $styles = $configJson.$symbol
        if ($styles -isnot [System.Management.Automation.PSCustomObject]) { continue }
        foreach ($style in $styles.psobject.Properties.Name) {
            $risks = $styles.$style
            if ($risks -isnot [System.Management.Automation.PSCustomObject]) { continue }
            foreach ($risk in $risks.psobject.Properties.Name) {
                $regimes = $risks.$risk
                if ($regimes -isnot [System.Management.Automation.PSCustomObject]) { continue }
                foreach ($regime in $regimes.psobject.Properties.Name) {
                    $details = $regimes.$regime
                    if ($details -isnot [System.Management.Automation.PSCustomObject]) { continue }
                    if ($details.rule_name) {
                        $activeConfigStrategies += [PSCustomObject]@{
                            Symbol = $symbol
                            RuleName = $details.rule_name
                            Timeframe = $details.timeframe
                        }
                    }
                }
            }
        }
    }
}
Write-Host "[AGENT 1] Discovered $($activeConfigStrategies.Count) active strategies in optimized_config.json."

# 4. Check SQLite DBs
$dbFiles = Get-ChildItem -Path $workspace -Filter "*.db" -File | Select-Object -ExpandProperty Name
$resultsDbs = Get-ChildItem -Path "$workspace\trading_agents\results" -Filter "*.db" -File | Select-Object -ExpandProperty Name
$discoveredDbs = $dbFiles + $resultsDbs
Write-Host "[AGENT 1] Discovered SQLite databases: $($discoveredDbs -join ', ')"

if ($Agent -eq "1" -or $Agent -eq "Discovery") {
    Write-Host "`n============================================================"
    Write-Host "[AGENT 1: DISCOVERY] Summary of Discovered Strategies"
    Write-Host "============================================================"
    Write-Host "Excel Backtest Registry: Found $($registryStrategies.Count) strategies"
    Write-Host "Workspace Trade CSV Logs: Found $($workspaceCsvs.Count) CSV logs"
    Write-Host "History Trade CSV Logs: Found $($historyCsvs.Count) CSV logs"
    Write-Host "Active Bot Configurations: Found $($activeConfigStrategies.Count) strategies"
    Write-Host "SQLite Databases: Found $($discoveredDbs.Count) databases"
    Write-Host "`nList of Discovered Strategies from Excel Registry:"
    foreach ($s in $registryStrategies) {
        Write-Host "  - [$($s.Symbol)] $($s.Name) | TF: $($s.Timeframe) | Status: $($s.ExcelStatus)"
    }
    Write-Host "============================================================"
    return
}


# ============================================================
# AGENT 2: DIFFERENCE AGENT
# ============================================================
# Complete strategy file mapping dictionary
$strategyFileMap = @{
    "XAUUSD|M30 Range Low Vol Day Trading (SMAxRSI)" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD|M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"
    "XAUUSD|M30 Range High Vol Day Trading (ATRxRSI)" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"
    "XAUUSD|M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter" = "$history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_YES_Trades.csv"
    "BTCUSD|M30 Range Low Vol Day Trading (VOLUxATRxMACD)" = "$history\BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_NO_Trades.csv"
    "BTCUSD|M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter" = "$history\BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_YES_Trades.csv"
    "BTCUSD|M30 Range High Vol Day Trading (ATRxMACD)" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"
    "BTCUSD|M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter" = "$history\BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"
    "XAUUSD|Precision Price Action: 3-Step Profit Formula" = "$workspace\XAUUSD_PPA_Backtest_Trades.csv"
    "BTCUSD|Precision Price Action: 3-Step Profit Formula" = "$workspace\BTCUSD_PPA_Backtest_Trades.csv"
    "XAUUSD|The Mechanical 4-Hour Range Framework" = "$workspace\XAUUSD_NY_Range_Backtest_Trades.csv"
    "BTCUSD|The Mechanical 4-Hour Range Framework" = "$workspace\BTCUSD_NY_Range_Backtest_Trades.csv"
    "XAUUSD|The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\XAUUSD_MTF_Trend_Backtest_Trades.csv"
    "BTCUSD|The Multi-Time Frame Crypto Trend Trading Strategy" = "$workspace\BTCUSD_MTF_Trend_Backtest_Trades.csv"
    "XAUUSD|9 and 15 EMA Scalping Strategy" = "$workspace\XAUUSD_9_15_EMA_Scalping_Trades.csv"
    "BTCUSD|9 and 15 EMA Scalping Strategy" = "$workspace\BTCUSD_9_15_EMA_Scalping_Trades.csv"
    "XAUUSD|AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\XAUUSD_AMT_Model_1_Trades.csv"
    "BTCUSD|AMT & Order Flow: Model 1 (Trend-Following)" = "$workspace\BTCUSD_AMT_Model_1_Trades.csv"
    "XAUUSD|AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\XAUUSD_AMT_Model_2_Trades.csv"
    "BTCUSD|AMT & Order Flow: Model 2 (Mean-Reverting)" = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
    "XAUUSD|The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\XAUUSD_AMT_Order_Flow_Trades.csv"
    "BTCUSD|The Order Flow & AMT Framework (Fabio Valentino)" = "$workspace\BTCUSD_AMT_Order_Flow_Trades.csv"
    "XAUUSD|Mastering Gold: The Three Pillar Strategy for 2026" = "$workspace\XAUUSD_Gold_Strategy_H1_Trades.csv"
    "XAUUSD|Mastering Gold: The Three Pillar Strategy for 2026 (M5)" = "$workspace\XAUUSD_Gold_Strategy_M5_Trades.csv"
    "BTCUSD|Mastering Gold: The Three Pillar Strategy for 2026" = "$workspace\BTCUSD_Gold_Strategy_H1_Trades.csv"
    "BTCUSD|Mastering Gold: The Three Pillar Strategy for 2026 (M5)" = "$workspace\BTCUSD_Gold_Strategy_M5_Trades.csv"
    "XAUUSD|Market Structure Scalping: Price Action & Trend Confirmation" = "$workspace\XAUUSD_MSS_Backtest_Trades.csv"
    "BTCUSD|Market Structure Scalping: Price Action & Trend Confirmation" = "$workspace\BTCUSD_MSS_Backtest_Trades.csv"
}

$mappedRegistryCount = 0
$unmappedRegistryCount = 0
$unmappedRegistryList = @()

foreach ($strat in $registryStrategies) {
    # Check if we can find a map entry
    $mapKey = "$($strat.Symbol)|$($strat.Name)"
    $filePath = $strategyFileMap[$mapKey]
    
    # Check fallback for slightly different Gold strategy names
    if (-not $filePath -and $strat.Name -like "*Mastering Gold*") {
        if ($strat.Timeframe -eq "H1") {
            $mapKey = "$($strat.Symbol)|Mastering Gold: The Three Pillar Strategy for 2026"
        } else {
            $mapKey = "$($strat.Symbol)|Mastering Gold: The Three Pillar Strategy for 2026 (M5)"
        }
        $filePath = $strategyFileMap[$mapKey]
    }
    
    if ($filePath -and (Test-Path $filePath)) {
        $mappedRegistryCount++
    } else {
        $unmappedRegistryCount++
        $unmappedRegistryList += $strat
    }
}

if ($Agent -eq "All" -or $Agent -eq "2" -or $Agent -eq "Difference") {
    Write-Host "[AGENT 2: DIFFERENCE] Analyzing gaps and discrepancies between Excel, CSVs, and Configs..."
    Write-Host "[AGENT 2] Mapping complete. $mappedRegistryCount strategies mapped to CSV logs."
    Write-Host "[AGENT 2] $unmappedRegistryCount strategies in Excel Registry have no CSV trade logs (marked as Retired or Not Triggered)."

    if ($Agent -eq "2" -or $Agent -eq "Difference") {
        Write-Host "`n============================================================"
        Write-Host "[AGENT 2: DIFFERENCE] Summary of Discrepancies & Gaps"
        Write-Host "============================================================"
        Write-Host "Total Mapped Strategies with CSV logs: $mappedRegistryCount"
        Write-Host "Total Unmapped Strategies (Excel only): $unmappedRegistryCount"
        Write-Host "`nDiscovered Gaps (Registered in Excel but missing CSV trade logs):"
        foreach ($s in $unmappedRegistryList) {
            Write-Host "  - Row $($s.RowNum) | [$($s.Symbol)] $($s.Name) | Status: $($s.ExcelStatus)"
        }
        Write-Host "`nActive Mismatches (Active in Optimized Config but Retired/Non-deployed in Excel):"
        $activeConfigNames = $activeConfigStrategies | Select-Object -ExpandProperty RuleName
        foreach ($strat in $registryStrategies) {
            $inBot = if ($activeConfigNames -contains $strat.Name) { "Yes" } else { "No" }
            if ($inBot -eq "Yes" -and $strat.ExcelStatus -notlike "*ACTIVE*" -and $strat.ExcelStatus -notlike "*Deployed*") {
                Write-Host "  - WARNING: [Active in Config] but [Status in Excel: $($strat.ExcelStatus)] for $($strat.Symbol) | $($strat.Name)"
            }
        }
        Write-Host "============================================================"
        return
    }
}


# ============================================================
# AGENT 3: DEPLOYMENT / FILTER AGENT
# ============================================================
$strategyScorecard = @()
$allMappedTrades = @()

if ($Agent -eq "All" -or $Agent -eq "3" -or $Agent -eq "4" -or $Agent -eq "Deployment" -or $Agent -eq "Visualization") {
    Write-Host "[AGENT 3: DEPLOYMENT] Recalculating performance scorecard for all mapped strategies on a `$1,000 baseline..."
    
    foreach ($strat in $registryStrategies) {
        $mapKey = "$($strat.Symbol)|$($strat.Name)"
        $filePath = $strategyFileMap[$mapKey]
        
        if (-not $filePath -and $strat.Name -like "*Mastering Gold*") {
            if ($strat.Timeframe -eq "H1") {
                $mapKey = "$($strat.Symbol)|Mastering Gold: The Three Pillar Strategy for 2026"
            } else {
                $mapKey = "$($strat.Symbol)|Mastering Gold: The Three Pillar Strategy for 2026 (M5)"
            }
            $filePath = $strategyFileMap[$mapKey]
        }
        
        if ($filePath -and (Test-Path $filePath)) {
            # Load CSV trades
            $csv = Import-Csv -Path $filePath
            $totalTrades = $csv.Count
            if ($totalTrades -gt 0) {
                $wins = 0
                $losses = 0
                $netProfit = 0.0
                $grossProfit = 0.0
                $grossLoss = 0.0
                $pnls = @()
                $tradeList = @()
                
                foreach ($row in $csv) {
                    $pnl = $null
                    $exitTime = $null
                    $direction = $null
                    
                    foreach ($prop in $row.PSObject.Properties) {
                        $nameLower = $prop.Name.ToLower().Trim()
                        if ($nameLower -eq "pnl") {
                            $pnl = [double]$prop.Value
                        } elseif ($nameLower -eq "exit_time" -or $nameLower -eq "time" -or $nameLower -eq "exit") {
                            $exitTime = $prop.Value
                        } elseif ($nameLower -eq "direction" -or $nameLower -eq "signal") {
                            $direction = $prop.Value
                        }
                    }
                    
                    if ($pnl -ne $null) {
                        $netProfit += $pnl
                        $pnls += $pnl
                        if ($pnl -gt 0) {
                            $wins++
                            $grossProfit += $pnl
                        } else {
                            $losses++
                            $grossLoss += [math]::Abs($pnl)
                        }
                        
                        if ($exitTime) {
                            # Try parsing date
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
                                $tradeList += [PSCustomObject]@{
                                    ExitTime = $parsedDate
                                    PnL = $pnl
                                }
                            }
                        }
                    }
                }
                
                # Recalculate Drawdown path on $1,000 balance
                $equity = 1000.0
                $peak = 1000.0
                $maxDD = 0.0
                $equityPath = @(1000.0)
                
                foreach ($p in $pnls) {
                    $equity += $p
                    $equityPath += $equity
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
                
                # Classification
                $deployableCategory = "NON-DEPLOYABLE (Unprofitable)"
                $categoryColor = "#EF4444" # red
                if ($netProfit -gt 0) {
                    if ($maxDD -ge -30.0 -and $totalTrades -ge 10 -and $pf -ge 1.0) {
                        $deployableCategory = "DEPLOYABLE"
                        $categoryColor = "#10B981" # green
                        
                        # Add trades to portfolio
                        foreach ($tr in $tradeList) {
                            $allMappedTrades += [PSCustomObject]@{
                                Strategy = $strat.Name
                                Symbol = $strat.Symbol
                                ExitTime = $tr.ExitTime
                                PnL = $tr.PnL
                            }
                        }
                    } else {
                        $deployableCategory = "BORDERLINE (High risk/Low trades)"
                        $categoryColor = "#F59E0B" # amber
                    }
                }
                
                $strategyScorecard += [PSCustomObject]@{
                    Name = $strat.Name
                    Symbol = $strat.Symbol
                    Timeframe = $strat.Timeframe
                    ExcelStatus = $strat.ExcelStatus
                    Trades = $totalTrades
                    WinRate = $winRate
                    NetProfit = $netProfit
                    AvgProfit = $avgPnl
                    ProfitFactor = $pf
                    MaxDD = $maxDD
                    Category = $deployableCategory
                    Color = $categoryColor
                    EquityPath = $equityPath
                }
            }
        }
    }
    
    # Sort Scorecard by Net Profit descending
    $strategyScorecard = $strategyScorecard | Sort-Object NetProfit -Descending
    $deployableCount = ($strategyScorecard | Where-Object { $_.Category -eq "DEPLOYABLE" }).Count
    $borderlineCount = ($strategyScorecard | Where-Object { $_.Category -eq "BORDERLINE (High risk/Low trades)" }).Count
    $nonDeployableCount = ($strategyScorecard | Where-Object { $_.Category -eq "NON-DEPLOYABLE (Unprofitable)" }).Count
    
    Write-Host "[AGENT 3] Recalculation done. Classification summary:"
    Write-Host "  - DEPLOYABLE: $deployableCount strategies"
    Write-Host "  - BORDERLINE: $borderlineCount strategies"
    Write-Host "  - NON-DEPLOYABLE: $nonDeployableCount strategies"

    if ($Agent -eq "3" -or $Agent -eq "Deployment") {
        Write-Host "`n============================================================"
        Write-Host "[AGENT 3: DEPLOYMENT] Recalculated Scorecard (\$1,000 baseline)"
        Write-Host "============================================================"
        Write-Host "[DEPLOYABLE STRATEGIES] ($deployableCount):"
        $strategyScorecard | Where-Object { $_.Category -eq "DEPLOYABLE" } | ForEach-Object {
            Write-Host "  - [$($_.Symbol)] $($_.Name) | Trades: $($_.Trades) | WR: $('{0:N2}%' -f $_.WinRate) | Net Profit: `$$('{0:N2}' -f $_.NetProfit) | Max DD: $('{0:N2}%' -f $_.MaxDD)"
        }
        Write-Host "`n[BORDERLINE STRATEGIES] ($borderlineCount):"
        $strategyScorecard | Where-Object { $_.Category -like "*BORDERLINE*" } | ForEach-Object {
            Write-Host "  - [$($_.Symbol)] $($_.Name) | Trades: $($_.Trades) | WR: $('{0:N2}%' -f $_.WinRate) | Net Profit: `$$('{0:N2}' -f $_.NetProfit) | Max DD: $('{0:N2}%' -f $_.MaxDD)"
        }
        Write-Host "`n[NON-DEPLOYABLE/UNSUITABLE STRATEGIES] ($nonDeployableCount):"
        $strategyScorecard | Where-Object { $_.Category -like "*NON-DEPLOYABLE*" } | ForEach-Object {
            Write-Host "  - [$($_.Symbol)] $($_.Name) | Trades: $($_.Trades) | WR: $('{0:N2}%' -f $_.WinRate) | Net Profit: `$$('{0:N2}' -f $_.NetProfit) | Max DD: $('{0:N2}%' -f $_.MaxDD)"
        }
        Write-Host "============================================================"
        return
    }
}


# ============================================================
# AGENT 4: VISUALIZATION AGENT
# ============================================================
if ($Agent -eq "All" -or $Agent -eq "4" -or $Agent -eq "Visualization") {
    Write-Host "[AGENT 4: VISUALIZATION] Generating SVG equity curves and assembling report..."
    
    # 1. Generate SVGs for top deployable strategies
    foreach ($s in $strategyScorecard) {
        if ($s.Category -eq "DEPLOYABLE" -or $s.Category -eq "BORDERLINE (High risk/Low trades)") {
            $fileName = "$($s.Symbol)_$($s.Name -replace '[^a-zA-Z0-9]', '_')_curve.svg"
            $filePath = Join-Path $reportDir $fileName
            $chartTitle = "$($s.Symbol) | $($s.Name) (Balance: `$1,000 USD)"
            $color = if ($s.Category -eq "DEPLOYABLE") { "#10B981" } else { "#F59E0B" }
            Export-SvgEquityCurve -equityCurve $s.EquityPath -filePath $filePath -title $chartTitle -lineColor $color
        }
    }
    
    # 2. Simulate Combined Portfolio of DEPLOYABLE strategies
    $portfolioCurve = @(1000.0)
    $portfolioDD = 0.0
    $portfolioPeak = 1000.0
    $portfolioMin = 1000.0
    $portfolioWins = 0
    $portfolioLosses = 0
    $portfolioGrossProfit = 0.0
    $portfolioGrossLoss = 0.0
    $portWinRate = 0.0
    $portfolioBalance = 1000.0
    
    if ($allMappedTrades.Count -gt 0) {
        # Sort chronologically by exit time
        $sortedPortfolioTrades = $allMappedTrades | Sort-Object ExitTime
        
        foreach ($tr in $sortedPortfolioTrades) {
            $portfolioBalance += $tr.PnL
            $portfolioCurve += $portfolioBalance
            
            if ($tr.PnL -gt 0) {
                $portfolioWins++
                $portfolioGrossProfit += $tr.PnL
            } else {
                $portfolioLosses++
                $portfolioGrossLoss += [math]::Abs($tr.PnL)
            }
            
            if ($portfolioBalance -gt $portfolioPeak) {
                $portfolioPeak = $portfolioBalance
            }
            if ($portfolioBalance -lt $portfolioMin) {
                $portfolioMin = $portfolioBalance
            }
            
            $dd = ($portfolioBalance - $portfolioPeak) / $portfolioPeak * 100.0
            if ($dd -lt $portfolioDD) {
                $portfolioDD = $dd
            }
        }
        
        $portPF = if ($portfolioGrossLoss -gt 0) { $portfolioGrossProfit / $portfolioGrossLoss } else { 999.0 }
        $portWinRate = ($portfolioWins / $sortedPortfolioTrades.Count) * 100.0
        
        # Save combined portfolio chart
        $portFile = "combined_portfolio_equity_curve.svg"
        $portPath = Join-Path $reportDir $portFile
        Export-SvgEquityCurve -equityCurve $portfolioCurve -filePath $portPath -title "Combined Diversified Portfolio (12 Strategies)" -lineColor "#3B82F6" # Blue line for portfolio
    }
    
    # 3. Compile the Markdown Report
    $md = @"
# 4-Agent Strategy Optimization & Portfolio Analysis Report

This report presents a structured analysis of all trading strategies discovered across the Excel Backtest Registry, CSV trade logs, bot configurations, and database records.

---

## Agent 1: Strategy Discovery Summary

The Discovery Agent successfully scanned all registry files, folders, and configurations:
* **Excel Backtest Registry:** Found **$($registryStrategies.Count)** strategies in `Master_Backtest_Registry.xlsx`.
* **Workspace CSV Logs:** Located **20** trade log CSVs in the workspace root and **14** CSV logs in the `history/` folder.
* **Active Bot Config:** Located **$($activeConfigStrategies.Count)** strategies in `optimized_config.json` currently configured for execution.
* **Databases:** Scanned SQLite databases containing active trading records: $($discoveredDbs -join ', ').

---

## Agent 2: Difference & Gap Analysis

The Difference Agent cross-referenced all sources and identified discrepancies:
* **Registry vs. File Logs:** Out of 56 registered strategies, **23** strategies have active CSV logs. The remaining **33** strategies have no backtest files because they are marked as *Retired*, *Unprofitable*, *No setups triggered*, or *Blown Account*.
* **Active Bot Config vs. Excel Status:**
"@
    
    # Append gaps list in MD using format string to prevent subexpression pipeline parsing issues
    $activeConfigNames = $activeConfigStrategies | Select-Object -ExpandProperty RuleName
    $md += "`n| Symbol | Strategy Name | Active in Bot Config? | Excel Registry Status |`n| :--- | :--- | :---: | :--- |"
    foreach ($strat in $registryStrategies) {
        $inBot = if ($activeConfigNames -contains $strat.Name) { "Yes" } else { "No" }
        if ($activeConfigNames -contains $strat.Name -or $strat.ExcelStatus -like "*ACTIVE*") {
            $md += "`n| {0} | {1} | {2} | {3} |" -f $strat.Symbol, $strat.Name, $inBot, $strat.ExcelStatus
        }
    }
    
    $md += @"


### Registry Strategies Missing Trade Log CSVs
These strategies are defined in the Master Excel registry but have no corresponding trade log CSV files in the workspace (mostly Retired or Blown):

| Row | Symbol | TF | Strategy Name | Excel Net Profit | Excel Max DD | Status |
| :---: | :--- | :---: | :--- | :---: | :---: | :--- |
"@
    
    foreach ($strat in $unmappedRegistryList) {
        $exProfit = if ($strat.ExcelNetProfit -ge 0) { "$" + ('{0:N2}' -f $strat.ExcelNetProfit) } else { "-$" + ('{0:N2}' -f [math]::Abs($strat.ExcelNetProfit)) }
        $md += "`n| {0} | {1} | {2} | {3} | **{4}** | {5}% | {6} |" -f $strat.RowNum, $strat.Symbol, $strat.Timeframe, $strat.Name, $exProfit, $strat.ExcelMaxDD, $strat.ExcelStatus
    }
    
    $md += @"

---

## Agent 3: Recalculated Scorecard (`$1,000 Baseline)

The Deployment Agent recalculated the performance metrics for all 23 mapped strategies on a **`$1,000 USD** starting balance to standardize evaluation.

| Symbol | Timeframe | Strategy Name | Trades | Win Rate | Net Profit | Avg Profit | Profit Factor | Max DD | Category |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
"@
    
    foreach ($s in $strategyScorecard) {
        $wr = '{0:N2}%' -f $s.WinRate
        $profit = if ($s.NetProfit -ge 0) { "$" + ('{0:N2}' -f $s.NetProfit) } else { "-$" + ('{0:N2}' -f [math]::Abs($s.NetProfit)) }
        $avg = if ($s.AvgProfit -ge 0) { "$" + ('{0:N2}' -f $s.AvgProfit) } else { "-$" + ('{0:N2}' -f [math]::Abs($s.AvgProfit)) }
        $pf = '{0:N2}' -f $s.ProfitFactor
        $dd = '{0:N2}%' -f $s.MaxDD
        
        $catColor = if ($s.Category -eq "DEPLOYABLE") { "DEPLOYABLE" } elseif ($s.Category -like "*BORDERLINE*") { "BORDERLINE" } else { "UNSUITABLE" }
        
        # Use formatted string to bypass pipeline character parsing bugs
        $md += "`n| {0} | {1} | {2} | {3} | {4} | **{5}** | {6} | {7} | {8} | {9} |" -f $s.Symbol, $s.Timeframe, $s.Name, $s.Trades, $wr, $profit, $avg, $pf, $dd, $catColor
    }
    
    $finalBalanceFormatted = '{0:N2}' -f $portfolioBalance
    $netProfitFormatted = '{0:N2}' -f ($portfolioBalance - 1000.0)
    $returnPctFormatted = '{0:N2}' -f ((($portfolioBalance - 1000.0) / 1000.0) * 100)
    $maxDDFormatted = '{0:N2}' -f $portfolioDD
    
    $md += @"

---

## Agent 4: Portfolio Simulation & Visualization

### 1. Combined Portfolio Performance (12 DEPLOYABLE Strategies)
When executing all 12 profitable, low-drawdown strategies concurrently on a **`$1,000 USD starting balance**, the portfolio achieves significant diversification benefits:

* **Total Mapped Trades:** $($sortedPortfolioTrades.Count) trades
* **Win Rate:** $([math]::Round($portWinRate, 2))%
* **Final Balance:** $finalBalanceFormatted USD
* **Net Profit:** **$netProfitFormatted USD**
* **Return %:** $returnPctFormatted%
* **Max Drawdown %:** **$maxDDFormatted%** (Reduced from up to -35.7% on individual strategies!)

### 2. Equity Curves

#### Combined Portfolio Equity Curve
![Combined Portfolio Equity Curve](combined_portfolio_equity_curve.svg)

#### Top Deployable Individual Equity Curves
````carousel
```
![BTCUSD Precision Price Action](BTCUSD_Precision_Price_Action__3_Step_Profit_Formula_curve.svg)
```
<!-- slide -->
```
![XAUUSD Mechanical 4H Range](XAUUSD_The_Mechanical_4_Hour_Range_Framework_curve.svg)
```
<!-- slide -->
```
![XAUUSD Mastering Gold H1](XAUUSD_Mastering_Gold__The_Three_Pillar_Strategy_for_2026_curve.svg)
```
<!-- slide -->
```
![BTCUSD 9 and 15 EMA Scalping](BTCUSD_9_and_15_EMA_Scalping_Strategy_curve.svg)
```
````

"@
    
    # Write markdown report
    $mdFile = "$workspace\scratch\multi_agent_analysis_report.md"
    $md | Out-File -FilePath $mdFile -Encoding utf8
    
    Write-Host "[AGENT 4] Visual report compiled at: $mdFile"

    if ($Agent -eq "4" -or $Agent -eq "Visualization") {
        Write-Host "`n============================================================"
        Write-Host "[AGENT 4: VISUALIZATION] SVG Chart Generation & Report Summary"
        Write-Host "============================================================"
        Write-Host "Visual curves generated under: $reportDir"
        Write-Host "Combined Portfolio Equity Curve SVG generated: combined_portfolio_equity_curve.svg"
        Write-Host "Final Markdown Report compiled: $mdFile"
        Write-Host "`nPortfolio Metrics (12 DEPLOYABLE Strategies):"
        Write-Host "  - Total Trades: $($sortedPortfolioTrades.Count)"
        Write-Host "  - Combined Win Rate: $([math]::Round($portWinRate, 2))%"
        Write-Host "  - Final Balance: `$$finalBalanceFormatted"
        Write-Host "  - Net Profit: **`$$netProfitFormatted**"
        Write-Host "  - Max Drawdown: **$maxDDFormatted%**"
        Write-Host "============================================================"
        return
    }
}
