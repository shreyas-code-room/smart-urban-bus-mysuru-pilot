$ErrorActionPreference = "SilentlyContinue"
$PidFile = Join-Path $PSScriptRoot ".host_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No active hosted session found ($PidFile missing)." -ForegroundColor Yellow
    exit 0
}

$info = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($key in @("cloudflared_pid", "uvicorn_pid")) {
    $procId = $info.$key
    if ($procId) {
        $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($p) {
            Stop-Process -Id $procId -Force
            Write-Host "Stopped $key (PID $procId)" -ForegroundColor Green
        }
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Hosted demo link is now DOWN." -ForegroundColor Cyan
