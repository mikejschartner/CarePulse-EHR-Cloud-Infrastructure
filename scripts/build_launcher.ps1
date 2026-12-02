# Rebuild CarePulse.exe (run from repo root or scripts/)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

python -m pip install -r launcher/requirements.txt
python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name CarePulse `
  --distpath $Root `
  --workpath launcher/build `
  --specpath launcher `
  launcher/carepulse_launcher.py

Write-Host "Built: $Root\CarePulse.exe"
Write-Host "Keep CarePulse.exe next to docker-compose.yml, carepulse-ui/, backend/, etc."
