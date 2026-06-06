$p = 'c:\Users\sanaskri\Desktop\main_bot\AI agents\scratch\visual_reports\combined_portfolio_equity_curve.svg'
$c = Get-Content $p -Raw
$s = $c -replace '(?<=\d) ', " `r`n"
$out = 'c:\Users\sanaskri\Desktop\main_bot\AI agents\scratch\combined_portfolio_equity_curve_split.svg'
$s | Out-File -FilePath $out -Encoding utf8
