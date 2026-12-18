# DBD Practice — one-command launcher (Windows PowerShell).
# First run: creates a Python virtual environment, installs dependencies,
# downloads PostgreSQL 18 portable binaries if missing, then starts everything.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creating Python environment..."
    python -m venv .venv
    & $py -m pip install --quiet fastapi "uvicorn[standard]" "psycopg[binary]"
}
$pg = Join-Path $PSScriptRoot "runtime\pgsql\bin\postgres.exe"
if (-not (Test-Path $pg)) {
    Write-Host "Downloading PostgreSQL 18 binaries (about 320 MB, once)..."
    New-Item -ItemType Directory -Force runtime | Out-Null
    $zip = "runtime\pg18.zip"
    Invoke-WebRequest "https://get.enterprisedb.com/postgresql/postgresql-18.4-1-windows-x64-binaries.zip" -OutFile $zip
    Expand-Archive $zip -DestinationPath runtime -Force
    Remove-Item $zip
}
if ($args.Count -gt 0 -and $args[0] -eq "check") {
    # Self-test: runs every reference solution and every known wrong answer against PostgreSQL.
    & $py server\verify_bank.py @($args | Select-Object -Skip 1)
    exit $LASTEXITCODE
}
& $py server\main.py @args
