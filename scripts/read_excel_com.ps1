$excel = $null
try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $workbook = $excel.Workbooks.Open("c:\Users\sanaskri\Desktop\main_bot\AI agents\Master_Backtest_Registry.xlsx")
    $sheet = $workbook.Sheets.Item("Master Strategy Registry")
    $rows = $sheet.UsedRange.Rows.Count
    
    # Let's inspect headers first
    $headers = @()
    for ($col = 1; $col -le 15; $col++) {
        $headers += $sheet.Cells.Item(1, $col).Text
    }
    Write-Host "Headers: $($headers -join ', ')"
    
    $strategies = @()
    for ($row = 2; $row -le $rows; $row++) {
        # Assuming Column 1 is Strategy Name, let's also grab Column 2 (Symbol) and Status
        $name = $sheet.Cells.Item($row, 1).Text
        $symbol = $sheet.Cells.Item($row, 2).Text
        $status = $sheet.Cells.Item($row, 3).Text
        if ($name) {
            $strategies += "$name|$symbol|$status"
        }
    }
    $workbook.Close($false)
    $strategies | Out-File -FilePath "c:\Users\sanaskri\Desktop\main_bot\AI agents\scratch\excel_names.txt" -Encoding utf8
    Write-Host "Success: Dumped $($strategies.Count) strategy records to excel_names.txt"
}
catch {
    Write-Error $_.Exception.Message
}
finally {
    if ($excel) {
        $excel.Quit()
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
    }
}
