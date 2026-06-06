$workspace = "c:\Users\sanaskri\Desktop\main_bot\AI agents"
$excelFile = "$workspace\Master_Backtest_Registry.xlsx"
$tempDir = "$workspace\scratch\expanded_xlsx"

# Bypassing unzip as files are already extracted
Write-Host "Bypassing unzip, reading from $tempDir directly"

# 1. Parse sharedStrings.xml
$sharedStrings = @()
$ssPath = "$tempDir\xl\sharedStrings.xml"
if (Test-Path $ssPath) {
    [xml]$ssXml = Get-Content -Path $ssPath -Raw -Encoding utf8
    # The structure is <sst><si><t>text</t></si>...</sst>
    # Note: some <si> might have multiple <r> runs instead of a single <t>. Let's handle both.
    foreach ($si in $ssXml.sst.si) {
        if ($si.t) {
            $sharedStrings += $si.t.'#text'
        }
        elseif ($si.r) {
            # Concatenate all runs
            $textRun = ""
            foreach ($r in $si.r) {
                $textRun += $r.t.'#text'
            }
            $sharedStrings += $textRun
        }
        else {
            $sharedStrings += ""
        }
    }
}
Write-Host "Loaded $($sharedStrings.Count) shared strings."

# 2. Parse workbook.xml to match sheet name to sheet id
$wbPath = "$tempDir\xl\workbook.xml"
[xml]$wbXml = Get-Content -Path $wbPath -Raw -Encoding utf8
# Find sheet name "Master Strategy Registry" or sheet index
$targetSheetId = $null
$sheetName = "Master Strategy Registry"
foreach ($sheet in $wbXml.workbook.sheets.sheet) {
    if ($sheet.name -eq $sheetName) {
        $targetSheetId = $sheet.id # e.g. "rId1"
    }
}

# If not found by name, default to rId1
if (-not $targetSheetId) {
    $targetSheetId = $wbXml.workbook.sheets.sheet[0].id
    $sheetName = $wbXml.workbook.sheets.sheet[0].name
}
Write-Host "Target Sheet: $sheetName (ID: $targetSheetId)"

# 3. Find the sheet filename from rels
$relsPath = "$tempDir\xl\_rels\workbook.xml.rels"
[xml]$relsXml = Get-Content -Path $relsPath -Raw -Encoding utf8
$sheetRelFile = $null
foreach ($rel in $relsXml.Relationships.Relationship) {
    if ($rel.Id -eq $targetSheetId) {
        $sheetRelFile = $rel.Target # e.g. "worksheets/sheet1.xml"
    }
}

if (-not $sheetRelFile) {
    $sheetRelFile = "worksheets/sheet1.xml"
}

# 4. Parse the sheet XML
$sheetXmlPath = "$tempDir\xl\$sheetRelFile"
[xml]$sheetXml = Get-Content -Path $sheetXmlPath -Raw -Encoding utf8

# Structure of sheet data: <sheetData><row r="1"><c r="A1" t="s"><v>index</v></c>...</row></sheetData>
# Let's map column index to column letter: 1->A, 2->B, etc.
function Get-CellValue($c) {
    if ($c.t -eq "s") {
        $idx = [int]$c.v
        return $sharedStrings[$idx]
    }
    return $c.v
}

$grid = @()
foreach ($row in $sheetXml.worksheet.sheetData.row) {
    $rowNum = [int]$row.r
    $rowCells = @{}
    foreach ($c in $row.c) {
        # Extract column letter from cell reference (e.g. "A12" -> "A")
        $colLetter = $c.r -replace '\d+'
        $val = Get-CellValue $c
        $rowCells[$colLetter] = $val
    }
    
    if ($rowCells.Count -gt 0) {
        # Check if it has a strategy name in Column A
        $stratName = $rowCells["A"]
        $symbol = $rowCells["B"]
        $status = $rowCells["C"]
        if ($stratName -and $stratName -ne "Strategy Name") {
            $grid += [PSCustomObject]@{
                Row = $rowNum
                StrategyName = $stratName
                Symbol = $symbol
                Status = $status
            }
        }
    }
}

$grid | Out-File -FilePath "$workspace\scratch\excel_strategies_unzipped.txt" -Encoding utf8
Write-Host "Successfully parsed $($grid.Count) strategy entries."
$grid | Format-Table -AutoSize
