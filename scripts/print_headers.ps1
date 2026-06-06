$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$history = "$workspace\trading_agents\results\history"

$files = Get-ChildItem -Path $workspace, $history -Filter *.csv
foreach ($f in $files) {
    $firstLine = Get-Content $f.FullName -TotalCount 1
    Write-Host "$($f.Name) : $firstLine"
}
