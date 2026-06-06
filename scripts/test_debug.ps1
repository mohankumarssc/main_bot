$file = "c:\Users\sanaskri\Desktop\main_bot\AI agents\trading_agents\results\history\XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"
$csv = Import-Csv $file
Write-Host "Total rows read: $($csv.Count)"
foreach ($row in $csv) {
    try {
        $exitTime = $row.exit_time
        $pnl = $row.pnl
        Write-Host "Raw: exitTime='$exitTime' (Length: $($exitTime.Length)), pnl='$pnl'"
        $parsed = [datetime]::ParseExact($exitTime.Trim(), "yyyy-MM-dd HH:mm:ss", [System.Globalization.CultureInfo]::InvariantCulture)
        Write-Host "Parsed date: $parsed"
    } catch {
        Write-Host "ERROR: $_"
    }
}
