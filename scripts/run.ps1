# Launch the workbench on Windows: .\scripts\run.ps1 [-Reset] [-Port 8000]
param([switch]$Reset, [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    Write-Host 'Creating .venv and installing the service...'
    python -m venv .venv
    & .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
    & .venv\Scripts\python.exe -m pip install --quiet -e '.[dev]'
}
if (-not (Test-Path 'web\dist\index.html')) {
    Write-Host 'Building the workbench UI...'
    Push-Location web
    npm ci --no-audit --no-fund
    npm run build
    Pop-Location
}
$args = @('-m', 'missingapi.serve', '--host', '127.0.0.1', '--port', "$Port")
if ($Reset) { $args += '--reset-demo' }
Write-Host "Open http://127.0.0.1:$Port"
& .venv\Scripts\python.exe @args
