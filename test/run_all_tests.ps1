param(
    [string]$LiveUrl = "",
    [switch]$SkipFrontend,
    [switch]$Push,
    [string]$CommitMessage = "chore: update tests, i18n auth portal, and CI concurrency"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== [1/3] Running Backend Pytest Suite ===" -ForegroundColor Cyan
python -m pytest backend/tests -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $SkipFrontend) {
    Write-Host "`n=== [2/3] Building React Frontend (TypeScript + Vite) ===" -ForegroundColor Cyan
    Push-Location "$Root\frontend"
    npm run build
    $feCode = $LASTEXITCODE
    Pop-Location
    if ($feCode -ne 0) { exit $feCode }
} else {
    Write-Host "`n=== [2/3] Skipping Frontend Build ===" -ForegroundColor Yellow
}

if ($LiveUrl) {
    Write-Host "`n=== [3/3] Running Live Smoke Tests: $LiveUrl ===" -ForegroundColor Cyan
    python test/smoke_test_live.py --url $LiveUrl
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "`n=== [3/3] Live Smoke Test skipped (pass -LiveUrl https://... to run) ===" -ForegroundColor Yellow
}

if ($Push) {
    Write-Host "`n=== Committing & Pushing to origin main ===" -ForegroundColor Green
    git status -s
    git add .
    git commit -m $CommitMessage
    git push origin main
}

Write-Host "`nAll checks completed!" -ForegroundColor Green

