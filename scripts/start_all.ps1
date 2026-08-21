# Start everything on Windows, in three windows.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "Care Companion - starting" -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root'; python care.py dashboard"
Start-Sleep -Seconds 2
Write-Host "Dashboard:  http://127.0.0.1:8770"
Write-Host ""
Write-Host "Now start talking:" -ForegroundColor Green
Write-Host "   python care.py talk      (text)"
Write-Host "   python care.py listen    (voice)"
