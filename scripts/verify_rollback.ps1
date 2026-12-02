# Verify deploy rollback procedure without destroying DB volume.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:Path = "C:\Program Files\Docker\Docker\resources\bin;$env:Path"

function Wait-Health([int]$seconds = 90) {
  $deadline = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $deadline) {
    try {
      $r = Invoke-WebRequest -Uri http://127.0.0.1:8080/api/health -UseBasicParsing -TimeoutSec 5
      if ($r.StatusCode -eq 200) { return $true }
    } catch { Start-Sleep -Seconds 3 }
    Start-Sleep -Seconds 2
  }
  return $false
}

Write-Host "1) Baseline health..."
if (-not (Wait-Health 30)) { throw "Baseline health failed" }

Write-Host "2) Simulate failed deploy (stop API replicas)..."
docker compose -p carepulse stop api | Out-Host
Start-Sleep -Seconds 3

Write-Host "3) Run rollback procedure (compose up without -v)..."
docker compose -p carepulse up -d db api controller nginx prometheus | Out-Host

Write-Host "4) Wait for health after rollback..."
if (-not (Wait-Health 120)) { throw "Rollback health failed" }

Write-Host "5) Confirm login/API still works..."
$body = '{"email":"elena.carter@example.test","password":"CarePulseDemo2026!"}'
$login = Invoke-RestMethod -Uri http://127.0.0.1:8080/api/auth/login -Method Post -ContentType "application/json" -Body $body
if (-not $login.access_token) { throw "Login failed after rollback" }
$patients = Invoke-RestMethod -Uri http://127.0.0.1:8080/api/patients -Headers @{ Authorization = "Bearer $($login.access_token)" }
$adminBody = '{"email":"admin@example.test","password":"CarePulseDemo2026!"}'
$admin = Invoke-RestMethod -Uri http://127.0.0.1:8080/api/auth/login -Method Post -ContentType "application/json" -Body $adminBody
$metrics = Invoke-RestMethod -Uri http://127.0.0.1:8080/api/metrics -Headers @{ Authorization = "Bearer $($admin.access_token)" }
Write-Host "ROLLBACK_OK patients=$($patients.Count) replicas=$($metrics.replicas)"
