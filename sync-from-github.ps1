# Синхронизация проекта с GitHub
param(
    [switch]$NoRebuild,
    [switch]$NoRestart
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root

Write-Host "=== Синхронизация с GitHub ===" -ForegroundColor Cyan

# 1. Stash локальных изменений (кроме .env, dist)
git stash push -- .env.example nginx-wrapper.bat sync-from-github.ps1
git pull origin main --rebase
git stash pop

# 2. Восстановить .env.development (всегда localhost)
Copy-Item "$root\.env.development" -Destination "$root\.env.development" -Force -ErrorAction SilentlyContinue

# 3. Python зависимости
pip install -r backend/requirements.txt -q

# 4. Node зависимости и сборка
npm install --omit=dev
npm run build

# 5. Миграции БД
alembic upgrade head

# 6. Перезапуск FastAPI
if (-not $NoRestart) {
    Get-Process -Name "uvicorn" -ErrorAction SilentlyContinue | Stop-Process -Force
    Write-Host "FastAPI будет перезапущен вручную командой:" -ForegroundColor Yellow
    Write-Host "  python server_wrapper.py" -ForegroundColor Green
}

Write-Host "=== Синхронизация завершена ===" -ForegroundColor Cyan
