# run_bot.ps1
# Master Launcher for AI Trading Bot and Autonomous Healer Suite

$ErrorActionPreference = "Stop"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "🚀 AI TRADING BOT ENGINE — LAUNCHER SYSTEM" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. Path definitions
$python314 = "C:\Users\sanaskri\AppData\Local\Programs\Python\Python314\python.exe"
$projectRoot = "C:\Users\sanaskri\Desktop\main_bot"
$doctorScript = "$projectRoot\agents\environment_doctor.py"
$watchdogScript = "$projectRoot\agents\watchdog_healer.py"

# 2. Verify custom Python 3.14 exists
if (-not (Test-Path $python314)) {
    Write-Host "❌ Python 3.14 executable not found at: $python314" -ForegroundColor Red
    Write-Host "Please check the path spelling or reinstall Python 3.14." -ForegroundColor Yellow
    exit 1
}

# 3. Run Environment Doctor pre-checks
Write-Host "`n🩺 Running Environment Doctor..." -ForegroundColor Yellow
& $python314 $doctorScript

# 4. Activate virtual environment
$venvActivate = "$projectRoot\venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvActivate)) {
    Write-Host "❌ Virtual environment activation script not found!" -ForegroundColor Red
    exit 1
}

Write-Host "`n📂 Activating Virtual Environment..." -ForegroundColor Yellow
. $venvActivate

# 5. Start Watchdog Healer
Write-Host "`n🐕 Launching Watchdog Healer to monitor the bot execution..." -ForegroundColor Green
Write-Host "Watchdog will auto-restart the bot and heal any crashes automatically." -ForegroundColor Gray
Write-Host "To stop, press Ctrl+C." -ForegroundColor Cyan

& python $watchdogScript
