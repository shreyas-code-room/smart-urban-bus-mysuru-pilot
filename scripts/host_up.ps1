param(
    [switch]$Rebuild
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $PSScriptRoot ".host_pids.json"
$TunnelLog = Join-Path $PSScriptRoot ".cloudflared.log"
$BackendLog = Join-Path $PSScriptRoot ".uvicorn.log"
$BackendErr = Join-Path $PSScriptRoot ".uvicorn.err.log"
$DistIndex = Join-Path $RepoRoot "apps\web\dist\index.html"

# Stop any previous managed session first
if (Test-Path $PidFile) {
    & (Join-Path $PSScriptRoot "host_down.ps1") | Out-Null
}

if ($Rebuild -or -not (Test-Path $DistIndex)) {
    Write-Host "Building web bundle (apps/web/dist)..." -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "apps\web")
    try {
        node ./node_modules/vite/bin/vite.js build
    } finally {
        Pop-Location
    }
}

$UvicornExe = Join-Path $RepoRoot "backend\.venv\Scripts\uvicorn.exe"
$CloudflaredExe = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
if (-not (Test-Path $CloudflaredExe)) {
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) { $CloudflaredExe = $cmd.Source }
}

if (-not (Test-Path $UvicornExe)) {
    throw "Backend virtualenv uvicorn not found at $UvicornExe"
}
if (-not (Test-Path $CloudflaredExe)) {
    throw "cloudflared.exe not found. Install Cloudflare Tunnel first."
}

Write-Host "Starting Smart Urban Bus backend + web on port 8000..." -ForegroundColor Cyan
$uvProc = Start-Process -FilePath $UvicornExe `
    -ArgumentList "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000" `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput $BackendLog `
    -RedirectStandardError $BackendErr `
    -WindowStyle Hidden `
    -PassThru

Start-Sleep -Seconds 2

if (Test-Path $TunnelLog) { Remove-Item $TunnelLog -Force }
$TunnelErr = Join-Path $PSScriptRoot ".cloudflared.err.log"
if (Test-Path $TunnelErr) { Remove-Item $TunnelErr -Force }

Write-Host "Starting free Cloudflare Quick Tunnel..." -ForegroundColor Cyan
$cfProc = Start-Process -FilePath $CloudflaredExe `
    -ArgumentList "tunnel", "--url", "http://localhost:8000", "--no-autoupdate" `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput $TunnelLog `
    -RedirectStandardError $TunnelErr `
    -WindowStyle Hidden `
    -PassThru

@{
    uvicorn_pid = $uvProc.Id
    cloudflared_pid = $cfProc.Id
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

$publicUrl = $null
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    $combined = ""
    if (Test-Path $TunnelErr) { $combined += (Get-Content $TunnelErr -Raw -ErrorAction SilentlyContinue) }
    if (Test-Path $TunnelLog) { $combined += (Get-Content $TunnelLog -Raw -ErrorAction SilentlyContinue) }
    if ($combined -match "https://[a-zA-Z0-9-]+\.trycloudflare\.com") {
        $publicUrl = $Matches[0]
        break
    }
}

Write-Host ""
if ($publicUrl) {
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host " LIVE CLIENT DEMO URL: $publicUrl" -ForegroundColor Green
    Write-Host " Control Centre      : $publicUrl/control-centre" -ForegroundColor Cyan
    Write-Host " Conference Demo     : $publicUrl/demo" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "To take the site DOWN anytime, run:" -ForegroundColor Yellow
    Write-Host "  .\scripts\host_down.ps1" -ForegroundColor Yellow
} else {
    Write-Warning "Tunnel started (PID $($cfProc.Id)), but URL not detected yet. Check $TunnelErr"
}
