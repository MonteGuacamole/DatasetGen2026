# setup_carla_windows.ps1
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# === CONFIG ===
$CARLA_VERSION = "0-9-12"
$CARLA_URL = "https://tiny.carla.org/carla-$CARLA_VERSION-windows"
$INSTALL_DIR = ".\carla"
$CARLA_FOLDER = "CARLA_$CARLA_VERSION"

Write-Host "🚗 CARLA Installer per Windows v$CARLA_VERSION" -ForegroundColor Green

# === VERIFICA PREREQUISITI ===
Write-Host "`n🔍 Verifica prerequisiti Windows..." -ForegroundColor Yellow

# Verifica Docker Desktop
try {
    $dockerVersion = docker --version 2>$null
    if ($dockerVersion) {
        Write-Host "✅ Docker trovato: $dockerVersion" -ForegroundColor Green
    }
} catch {
    Write-Host "❌ Docker Desktop non trovato!" -ForegroundColor Red
    Write-Host "   Installa Docker Desktop da: https://www.docker.com/products/docker-desktop/" -ForegroundColor Yellow
    exit 1
}

# Verifica Docker Compose
try {
    $composeVersion = docker compose version 2>$null
    if ($composeVersion) {
        Write-Host "✅ Docker Compose trovato: $composeVersion" -ForegroundColor Green
    }
} catch {
    Write-Host "❌ Docker Compose non trovato!" -ForegroundColor Red
    exit 1
}

# Verifica se Docker è in esecuzione
try {
    docker info 2>$null | Out-Null
    Write-Host "✅ Docker Engine è in esecuzione" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker Engine non è in esecuzione!" -ForegroundColor Red
    Write-Host "   Avvia Docker Desktop e riprova" -ForegroundColor Yellow
    exit 1
}

# Verifica PowerShell 5.0+ per Expand-Archive
if ($PSVersionTable.PSVersion.Major -lt 5) {
    Write-Host "❌ PowerShell 5.0+ richiesto per Expand-Archive" -ForegroundColor Red
    exit 1
} else {
    Write-Host "✅ PowerShell $($PSVersionTable.PSVersion) supportato" -ForegroundColor Green
}

# Verifica Visual C++ Redistributable (opzionale ma consigliato)
$vcRedist = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*" | 
            Where-Object { $_.DisplayName -like "*Visual C++*Redistributable*" -and $_.DisplayName -like "*2019*" -or $_.DisplayName -like "*2022*" }
if ($vcRedist) {
    Write-Host "✅ Visual C++ Redistributable trovato" -ForegroundColor Green
} else {
    Write-Host "⚠️  Visual C++ Redistributable 2019+ consigliato" -ForegroundColor Yellow
    Write-Host "   Download da: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist" -ForegroundColor Yellow
}

# Verifica spazio disco (stima 6GB per CARLA)
$drive = (Get-Location).Drive
$freeSpace = (Get-WmiObject -Class Win32_LogicalDisk -Filter "DeviceID='$($drive.Name)'").FreeSpace / 1GB
if ($freeSpace -lt 8) {
    Write-Host "⚠️  Spazio disco insufficiente: ${freeSpace:F1}GB disponibili, 8GB consigliati" -ForegroundColor Yellow
} else {
    Write-Host "✅ Spazio disco sufficiente: ${freeSpace:F1}GB disponibili" -ForegroundColor Green
}

Write-Host "`n📦 Controllo installazione CARLA..." -ForegroundColor Cyan

if (Test-Path "$INSTALL_DIR\$CARLA_FOLDER") {
    Write-Host "✅ CARLA è già installato in $INSTALL_DIR\$CARLA_FOLDER" -ForegroundColor Green
}
else {
    Write-Host "📥 Scaricando CARLA $CARLA_VERSION..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Path $INSTALL_DIR -Force | Out-Null
    Set-Location $INSTALL_DIR
    
    # Progress bar per download
    Write-Host "🌐 Download da: $CARLA_URL" -ForegroundColor Cyan
    try {
        Invoke-WebRequest -Uri $CARLA_URL -OutFile "carla.zip" -UseBasicParsing
        Write-Host "✅ Download completato" -ForegroundColor Green
    } catch {
        Write-Host "❌ Errore download: $($_.Exception.Message)" -ForegroundColor Red
        exit 1
    }

    Write-Host "📦 Estraendo CARLA..." -ForegroundColor Yellow
    try {
        # Verifica integrità ZIP
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead("carla.zip")
        $zip.Dispose()
        
        # Estrazione
        Expand-Archive -Path "carla.zip" -DestinationPath ".\$CARLA_FOLDER" -Force
        Remove-Item "carla.zip"
        Write-Host "✅ Estrazione completata" -ForegroundColor Green
    } catch {
        Write-Host "❌ Errore estrazione: $($_.Exception.Message)" -ForegroundColor Red
        exit 1
    }
    
    Set-Location ..
}

Write-Host "`n🚀 Avviando CARLA server..." -ForegroundColor Cyan
Set-Location "$INSTALL_DIR\$CARLA_FOLDER"

# Verifica eseguibile
if (-not (Test-Path ".\CarlaUE4.exe")) {
    Write-Host "❌ CarlaUE4.exe non trovato!" -ForegroundColor Red
    exit 1
}

try {
    $carlaProcess = Start-Process -FilePath ".\CarlaUE4.exe" -ArgumentList "-RenderOffScreen", "-carla-server", "-fps=20" -PassThru
    Write-Host "✅ CARLA avviato (PID: $($carlaProcess.Id))" -ForegroundColor Green
} catch {
    Write-Host "❌ Errore avvio CARLA: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "`n⏳ Attesa avvio server (10 secondi)..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Verifica se CARLA server risponde
try {
    $response = Invoke-WebRequest -Uri "http://localhost:2000" -TimeoutSec 5 -UseBasicParsing 2>$null
    Write-Host "✅ CARLA Server online" -ForegroundColor Green
} catch {
    Write-Host "⚠️  CARLA Server potrebbe non essere ancora pronto" -ForegroundColor Yellow
}

Write-Host "`n🧱 Verifica docker-compose.yml..." -ForegroundColor Cyan
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)

if (-not (Test-Path "docker-compose.yml")) {
    Write-Host "❌ docker-compose.yml non trovato nella directory corrente!" -ForegroundColor Red
    Write-Host "   Assicurati che il file sia presente e riprova" -ForegroundColor Yellow
    exit 1
}

Write-Host "🧱 Avvio dei container Docker..." -ForegroundColor Cyan
try {
    docker compose up -d
    Write-Host "✅ Container Docker avviati" -ForegroundColor Green
} catch {
    Write-Host "❌ Errore avvio container: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "`n🎉 Setup completato!" -ForegroundColor Green
Write-Host "📋 Riepilogo:" -ForegroundColor White
Write-Host "   • CARLA Server: http://localhost:2000" -ForegroundColor White
Write-Host "   • Container Docker: avviati in background" -ForegroundColor White
Write-Host "   • Per fermare: docker compose down" -ForegroundColor White