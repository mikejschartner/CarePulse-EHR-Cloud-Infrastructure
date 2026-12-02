# One-time GitHub Actions self-hosted runner setup (Windows).
# Create a registration token in: Repo → Settings → Actions → Runners → New runner
param(
  [Parameter(Mandatory = $true)][string]$RepoUrl,
  [Parameter(Mandatory = $true)][string]$Token,
  [string]$RunnerDir = "$env:USERPROFILE\actions-runner-carepulse"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $RunnerDir | Out-Null
Set-Location $RunnerDir

if (-not (Test-Path .\config.cmd)) {
  $zip = "actions-runner-win-x64-2.321.0.zip"
  Invoke-WebRequest -Uri "https://github.com/actions/runner/releases/download/v2.321.0/$zip" -OutFile $zip
  Expand-Archive -Path $zip -DestinationPath . -Force
}

.\config.cmd --url $RepoUrl --token $Token --name carepulse-local --labels carepulse-local,Windows --work _work --unattended --replace
Write-Host "Install as service (admin): .\svc.cmd install && .\svc.cmd start"
Write-Host "Or run interactively: .\run.cmd"
