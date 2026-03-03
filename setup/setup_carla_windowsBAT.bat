@echo off
setlocal enabledelayedexpansion

:: === CONFIG ===
set "CARLA_VERSION=0-9-12"
set "CARLA_URL=https://tiny.carla.org/carla-!CARLA_VERSION!-windows"
set "INSTALL_DIR=.\carla"
set "CARLA_FOLDER=CARLA_!CARLA_VERSION!"

echo 🚗 CARLA Installer per Windows v!CARLA_VERSION!

:: === VERIFICA PREREQUISITI ===
echo.
echo 🔍 Verifica prerequisiti Windows...

:: Verifica Docker
docker --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Desktop non trovato!
    echo    Installa Docker Desktop da: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
) else (
    for /f "tokens=*" %%a in ('docker --version 2^>nul') do echo ✅ Docker trovato: %%a
)

:: Verifica Docker Compose
docker compose version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Compose non trovato!
    pause
    exit /b 1
) else (
    for /f "tokens=*" %%a in ('docker compose version 2^>nul') do echo ✅ Docker Compose trovato: %%a
)

:: Verifica se Docker è in esecuzione
docker info >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Engine non è in esecuzione!
    echo    Avvia Docker Desktop e riprova
    pause
    exit /b 1
) else (
    echo ✅ Docker Engine è in esecuzione
)

:: Verifica curl
curl --version >nul 2>&1
if errorlevel 1 (
    echo ❌ curl non trovato!
    echo    curl è richiesto per il download. Installa Git for Windows o usa Windows 10 1803+
    pause
    exit /b 1
) else (
    echo ✅ curl disponibile
)

:: Verifica PowerShell per estrazione ZIP
powershell -Command "Get-Command Expand-Archive" >nul 2>&1
if errorlevel 1 (
    echo ❌ PowerShell 5.0+ richiesto per l'estrazione
    pause
    exit /b 1
) else (
    echo ✅ PowerShell con Expand-Archive disponibile
)

:: Verifica spazio disco (stima 6GB per CARLA)
for /f "tokens=3" %%a in ('dir /-c ^| find "bytes free"') do set "freeBytes=%%a"
set "freeBytes=!freeBytes:,=!"
set /a "freeGB=!freeBytes! / 1073741824"
if !freeGB! LSS 8 (
    echo ⚠️  Spazio disco: !freeGB!GB disponibili, 8GB consigliati
) else (
    echo ✅ Spazio disco sufficiente: !freeGB!GB disponibili
)

echo.
echo ⚠️  Prerequisiti consigliati (non bloccanti):
echo    • Visual C++ Redistributable 2019+
echo    • DirectX End-User Runtime
echo    • GPU compatibile DirectX 11/12

echo.
echo 📦 Controllo installazione CARLA...

if exist "%INSTALL_DIR%\%CARLA_FOLDER%\" (
    echo ✅ CARLA è già installato in %INSTALL_DIR%\%CARLA_FOLDER%
) else (
    echo 📥 Scaricando CARLA !CARLA_VERSION!...
    if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
    cd /d "%INSTALL_DIR%"
    
    echo 🌐 Download da: !CARLA_URL!
    curl -L "!CARLA_URL!" -o carla.zip --progress-bar
    if errorlevel 1 (
        echo ❌ Errore download CARLA
        pause
        exit /b 1
    )
    echo ✅ Download completato
    
    echo 📦 Estraendo CARLA...
    powershell -Command "try { Expand-Archive -Path 'carla.zip' -DestinationPath '.\!CARLA_FOLDER!' -Force; Write-Host '✅ Estrazione completata' } catch { Write-Host '❌ Errore estrazione:' $_.Exception.Message -ForegroundColor Red; exit 1 }"
    if errorlevel 1 (
        echo ❌ Errore durante l'estrazione
        pause
        exit /b 1
    )
    
    del carla.zip
    cd ..
)

echo.
echo 🚀 Avviando CARLA server...
cd /d "%INSTALL_DIR%\%CARLA_FOLDER%"

if not exist "CarlaUE4.exe" (
    echo ❌ CarlaUE4.exe non trovato!
    pause
    exit /b 1
)

echo ✅ Avvio CARLA Server con parametri ottimizzati...
start "" CarlaUE4.exe -RenderOffScreen -carla-server -fps=20 -quality-level=Low

echo.
echo ⏳ Attesa avvio server (10 secondi)...
timeout /t 10 /nobreak >nul

:: Verifica se CARLA server risponde
echo 🔄 Test connessione CARLA Server...
curl -s http://localhost:2000 >nul 2>&1
if errorlevel 1 (
    echo ⚠️  CARLA Server potrebbe non essere ancora pronto
    echo    Il server continuerà ad avviarsi in background
) else (
    echo ✅ CARLA Server online
)

echo.
echo 🧱 Verifica docker-compose.yml...
cd /d "%~dp0"

if not exist "docker-compose.yml" (
    echo ❌ docker-compose.yml non trovato nella directory corrente!
    echo    Directory corrente: %CD%
    echo    Assicurati che il file sia presente e riprova
    pause
    exit /b 1
)

echo ✅ docker-compose.yml trovato
echo 🧱 Avvio dei container Docker...
docker compose up -d
if errorlevel 1 (
    echo ❌ Errore avvio container Docker
    pause
    exit /b 1
)

echo.
echo 🎉 Setup completato con successo!
echo 📋 Riepilogo:
echo    • CARLA Server: http://localhost:2000
echo    • Container Docker: avviati in background  
echo    • Log container: docker compose logs -f
echo    • Fermare tutto: docker compose down
echo.
pause