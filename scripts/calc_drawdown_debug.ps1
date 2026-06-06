$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$file = "$workspace\BTCUSD_AMT_Model_2_Trades.csv"
$csv = Import-Csv $file
Write-Host "Total rows: $($csv.Count)"
$row = $csv[0]

$exitTime = $null
$pnl = $null
foreach ($prop in $row.PSObject.Properties) {
    $name = $prop.Name.ToLower().Trim()
    if ($name -eq "exit_time" -or $name -eq "time" -or $name -like "*exit*") {
        $exitTime = $prop.Value
    }
    elseif ($name -eq "pnl") {
        $pnl = $prop.Value
    }
}

Write-Host "exitTime='$exitTime', pnl='$pnl'"

try {
    $culture = [System.Globalization.CultureInfo]::InvariantCulture
    $formats = [string[]]@(
        "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff", "yyyy-MM-dd HH:mm:ss.ffffff",
        "yyyy/MM/dd HH:mm:ss", "yyyy-MM-ddTHH:mm:ss", "yyyy-MM-ddTHH:mm:ss.fff",
        "yyyy-MM-dd"
    )
    $parsedDate = [datetime]::ParseExact($exitTime.Trim(), $formats, $culture, [System.Globalization.DateTimeStyles]::None)
    Write-Host "Parsed successfully: $parsedDate"
} catch {
    Write-Host "ERROR ParseExact: $_"
    try {
        $parsedDate = [datetime]::Parse($exitTime, $culture)
        Write-Host "Parsed via Parse: $parsedDate"
    } catch {
        Write-Host "ERROR Parse: $_"
    }
}
