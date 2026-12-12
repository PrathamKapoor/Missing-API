# Launch the workbench on Windows: .\scripts\run.ps1 [-Reset] [-Live] [-Port 8000]
# -Live uses the Gemini investigator when GEMINI_API_KEY is set (in the shell or in .env); otherwise the recorded replay runs.
param([switch]$Reset, [switch]$Live, [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (Test-Path '.env') {
    foreach ($line in Get-Content '.env') {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$' -and $Matches[2] -ne '') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
        }
    }
}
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
$serveArgs = @('-m', 'missingapi.serve', '--host', '127.0.0.1', '--port', "$Port")
if ($Reset) { $serveArgs += '--reset-demo' }
if ($Live) { $serveArgs += '--live' }
Write-Host "Open http://127.0.0.1:$Port"
& .venv\Scripts\python.exe @serveArgs
