@echo off
REM Script untuk update Docker container dengan perubahan terbaru
REM 
REM Cara pakai:
REM   update_docker.cmd web     <- Update web app saja (tanpa Airflow)
REM   update_docker.cmd full    <- Update semua (web + Airflow)
REM   update_docker.cmd         <- Default: web saja

echo ========================================
echo Update Docker Container - ProjectTA
echo ========================================
echo.

set MODE=%1
if "%MODE%"=="" set MODE=web

if "%MODE%"=="web" (
    echo Mode: Web App Only (Flask + MySQL)
    echo File: docker-compose.web.yaml
    echo.
    
    echo [1/4] Stopping containers...
    docker compose -f docker-compose.web.yaml down
    
    echo.
    echo [2/4] Building new image...
    docker compose -f docker-compose.web.yaml build --no-cache web
    
    echo.
    echo [3/4] Starting containers...
    docker compose -f docker-compose.web.yaml up -d
    
    echo.
    echo [4/4] Checking status...
    docker compose -f docker-compose.web.yaml ps
    
) else if "%MODE%"=="full" (
    echo Mode: Full Stack (Flask + MySQL + Airflow)
    echo File: docker-compose.full.yaml
    echo.
    
    echo [1/4] Stopping containers...
    docker compose -f docker-compose.full.yaml down
    
    echo.
    echo [2/4] Building new images...
    docker compose -f docker-compose.full.yaml build --no-cache web airflow-webserver airflow-scheduler
    
    echo.
    echo [3/4] Starting containers...
    docker compose -f docker-compose.full.yaml up -d
    
    echo.
    echo [4/4] Checking status...
    docker compose -f docker-compose.full.yaml ps
    
) else (
    echo Error: Mode tidak valid. Gunakan 'web' atau 'full'
    exit /b 1
)

echo.
echo ========================================
echo Update Selesai!
echo ========================================
echo.
echo Akses aplikasi:
echo   Web App: http://localhost:5000
if "%MODE%"=="full" (
    echo   Airflow: http://localhost:8080 (admin/admin)
)
echo.
echo Untuk melihat logs:
if "%MODE%"=="web" (
    echo   docker compose -f docker-compose.web.yaml logs -f web
) else (
    echo   docker compose -f docker-compose.full.yaml logs -f web
)
echo.

pause
