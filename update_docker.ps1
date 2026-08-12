# Script untuk update Docker container dengan perubahan terbaru
#
# Cara pakai:
#   .\update_docker.ps1 web     <- Update web app saja (tanpa Airflow)
#   .\update_docker.ps1 full    <- Update semua (web + Airflow)
#   .\update_docker.ps1         <- Default: web saja

param(
    [string]$Mode = "web"
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Update Docker Container - ProjectTA" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if ($Mode -eq "web") {
    Write-Host "Mode: Web App Only (Flask + MySQL)" -ForegroundColor Yellow
    Write-Host "File: docker-compose.web.yaml" -ForegroundColor Yellow
    Write-Host ""
    
    Write-Host "[1/4] Stopping containers..." -ForegroundColor Green
    docker compose -f docker-compose.web.yaml down
    
    Write-Host ""
    Write-Host "[2/4] Building new image..." -ForegroundColor Green
    docker compose -f docker-compose.web.yaml build --no-cache web
    
    Write-Host ""
    Write-Host "[3/4] Starting containers..." -ForegroundColor Green
    docker compose -f docker-compose.web.yaml up -d
    
    Write-Host ""
    Write-Host "[4/4] Checking status..." -ForegroundColor Green
    docker compose -f docker-compose.web.yaml ps
    
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "Update Selesai!" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Akses aplikasi:" -ForegroundColor Yellow
    Write-Host "  Web App: http://localhost:5000" -ForegroundColor White
    Write-Host ""
    Write-Host "Untuk melihat logs:" -ForegroundColor Yellow
    Write-Host "  docker compose -f docker-compose.web.yaml logs -f web" -ForegroundColor White
    
} elseif ($Mode -eq "full") {
    Write-Host "Mode: Full Stack (Flask + MySQL + Airflow)" -ForegroundColor Yellow
    Write-Host "File: docker-compose.full.yaml" -ForegroundColor Yellow
    Write-Host ""
    
    Write-Host "[1/4] Stopping containers..." -ForegroundColor Green
    docker compose -f docker-compose.full.yaml down
    
    Write-Host ""
    Write-Host "[2/4] Building new images..." -ForegroundColor Green
    docker compose -f docker-compose.full.yaml build --no-cache web airflow-webserver airflow-scheduler
    
    Write-Host ""
    Write-Host "[3/4] Starting containers..." -ForegroundColor Green
    docker compose -f docker-compose.full.yaml up -d
    
    Write-Host ""
    Write-Host "[4/4] Checking status..." -ForegroundColor Green
    docker compose -f docker-compose.full.yaml ps
    
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "Update Selesai!" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Akses aplikasi:" -ForegroundColor Yellow
    Write-Host "  Web App: http://localhost:5000" -ForegroundColor White
    Write-Host "  Airflow: http://localhost:8080 (admin/admin)" -ForegroundColor White
    Write-Host ""
    Write-Host "Untuk melihat logs:" -ForegroundColor Yellow
    Write-Host "  docker compose -f docker-compose.full.yaml logs -f web" -ForegroundColor White
    
} else {
    Write-Host "Error: Mode tidak valid. Gunakan 'web' atau 'full'" -ForegroundColor Red
    exit 1
}

Write-Host ""
