# Terraform

## Live stack (optional)

`terraform/main.tf` can write `.env` and run `docker compose up`. Prefer **not** applying it against an already-running lab if you need to keep the current `.env`.

## Isolated sandbox (verified)

Does **not** touch the live Compose project, Postgres volume, or repo `.env`:

```powershell
$dir = Join-Path $env:TEMP "carepulse-tf-sandbox"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
cd terraform\sandbox
terraform init
terraform apply -auto-approve -var="sandbox_dir=$($dir -replace '\\','/')"
```

Verified: `local_file` + PowerShell `local-exec` wrote marker files under `%TEMP%\carepulse-tf-sandbox` while live `.env` remained unchanged.
