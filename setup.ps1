# Slot Finder kurulumu (Windows / PowerShell)
# Çalıştırma:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"

Write-Host "==> adb (platform-tools) ve Tesseract kuruluyor (winget)"
winget install --id Google.PlatformTools -e --accept-source-agreements --accept-package-agreements
winget install --id UB-Mannheim.TesseractOCR -e --accept-source-agreements --accept-package-agreements

Write-Host "==> Python sanal ortamı (.venv)"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

Write-Host ""
Write-Host "==> Kurulum tamam."
Write-Host "adb        -> $((Get-Command adb -ErrorAction SilentlyContinue).Source)"
Write-Host "tesseract  -> $((Get-Command tesseract -ErrorAction SilentlyContinue).Source)"
Write-Host ""
Write-Host "Not: 'tesseract' PATH'te görünmüyorsa config.json icinde tesseract_cmd ayarla, ör:"
Write-Host '  "tesseract_cmd": "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"'
Write-Host ""
Write-Host "Sonra:  .\.venv\Scripts\python.exe slot_watcher.py --image sample.png"
