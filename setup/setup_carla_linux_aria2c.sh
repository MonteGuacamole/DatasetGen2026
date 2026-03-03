#!/bin/bash
set -e

# === CONFIG ===
CARLA_VERSION="0-9-12"
CARLA_URL="https://tiny.carla.org/carla-${CARLA_VERSION}-linux"
INSTALL_DIR="./carla"
CARLA_FOLDER="CARLA_${CARLA_VERSION}"

echo "🚗 CARLA Installer per Linux v${CARLA_VERSION} (aria2c)"

# === VERIFICA PREREQUISITI ===
echo ""
echo "🔍 Verifica prerequisiti Linux..."

# Verifica Docker
if command -v docker &> /dev/null; then
    docker_version=$(docker --version)
    echo "✅ Docker trovato: $docker_version"
    
    # Verifica se Docker è in esecuzione
    if docker info &> /dev/null; then
        echo "✅ Docker Engine è in esecuzione"
    else
        echo "❌ Docker Engine non è in esecuzione!"
        echo "   Avvia Docker con: sudo systemctl start docker"
        exit 1
    fi
    
    # Verifica permessi Docker (se non root)
    if [ "$EUID" -ne 0 ] && ! docker ps &> /dev/null; then
        echo "⚠️  Permessi Docker: aggiungi il tuo utente al gruppo docker"
        echo "   sudo usermod -aG docker \$USER && newgrp docker"
    fi
else
    echo "❌ Docker non trovato!"
    echo "   Ubuntu/Debian: sudo apt-get install docker.io"
    echo "   CentOS/RHEL: sudo yum install docker"
    echo "   Arch: sudo pacman -S docker"
    exit 1
fi

# Verifica Docker Compose
if command -v docker-compose &> /dev/null; then
    compose_version=$(docker-compose --version)
    echo "✅ Docker Compose trovato: $compose_version"
elif docker compose version &> /dev/null; then
    compose_version=$(docker compose version)
    echo "✅ Docker Compose (plugin) trovato: $compose_version"
    # Crea alias per compatibilità
    alias docker-compose='docker compose'
else
    echo "❌ Docker Compose non trovato!"
    echo "   Ubuntu/Debian: sudo apt-get install docker-compose"
    echo "   O usa: pip install docker-compose"
    exit 1
fi

# Verifica aria2c
if command -v aria2c &> /dev/null; then
    aria2_version=$(aria2c --version | head -1)
    echo "✅ aria2c trovato: $aria2_version"
else
    echo "❌ aria2c non trovato!"
    echo "   Ubuntu/Debian: sudo apt-get install aria2"
    echo "   CentOS/RHEL: sudo yum install aria2"
    echo "   Arch: sudo pacman -S aria2"
    echo ""
    echo "🔄 Fallback: uso curl..."
    DOWNLOAD_CMD="curl -L"
    DOWNLOAD_OUTPUT="-o"
fi

# Verifica tar
if command -v tar &> /dev/null; then
    echo "✅ tar disponibile"
else
    echo "❌ tar richiesto per l'estrazione!"
    exit 1
fi

# Verifica dipendenze grafiche Linux
echo ""
echo "🖥️  Verifica dipendenze grafiche..."

# Verifica display
if [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ]; then
    echo "⚠️  Nessun display rilevato (headless mode)"
    export DISPLAY=:99
    echo "   Impostato DISPLAY=:99 per headless"
else
    echo "✅ Display configurato: ${DISPLAY:-$WAYLAND_DISPLAY}"
fi

# Verifica librerie essenziali
echo "🔍 Verifica librerie sistema..."
libs_to_check=("libvulkan" "libomp" "libc++")
missing_libs=()

for lib in "${libs_to_check[@]}"; do
    if ldconfig -p 2>/dev/null | grep -q "$lib"; then
        echo "✅ $lib trovata"
    else
        missing_libs+=("$lib")
    fi
done

if [ ${#missing_libs[@]} -gt 0 ]; then
    echo "⚠️  Librerie mancanti: ${missing_libs[*]}"
    echo "   Ubuntu/Debian: sudo apt-get install vulkan-utils libomp5 libc++1"
    echo "   CentOS/RHEL: sudo yum install vulkan-loader libomp libcxx"
    echo "   Il programma continuerà, ma CARLA potrebbe non funzionare correttamente"
fi

# Informazioni GPU (solo informativo, non vincolante)
echo ""
echo "🎮 Informazioni GPU (opzionale)..."
if command -v nvidia-smi &> /dev/null; then
    gpu_info=$(nvidia-smi --query-gpu=name --format=csv,noheader,nounits 2>/dev/null | head -1)
    echo "🚀 GPU NVIDIA rilevata: $gpu_info"
    echo "   Prestazioni ottime attese"
elif command -v lspci &> /dev/null && lspci | grep -i "vga\|3d\|display" | grep -qi "amd"; then
    gpu_info=$(lspci | grep -i "vga\|3d\|display" | grep -i "amd" | head -1 | cut -d: -f3)
    echo "🚀 GPU AMD rilevata:$gpu_info"
    echo "   Prestazioni buone attese"
elif command -v lspci &> /dev/null && lspci | grep -i "vga\|3d\|display" | grep -qi "intel"; then
    gpu_info=$(lspci | grep -i "vga\|3d\|display" | grep -i "intel" | head -1 | cut -d: -f3)
    echo "💡 GPU Intel integrata rilevata:$gpu_info"
    echo "   CARLA funzionerà ma con prestazioni ridotte"
else
    echo "💡 GPU non rilevata o informazioni non disponibili"
    echo "   CARLA funzionerà comunque in modalità software rendering"
fi

# Verifica spazio disco (6GB per CARLA)
available_space=$(df . | tail -1 | awk '{print $4}')
available_gb=$((available_space / 1024 / 1024))
if [ $available_gb -lt 8 ]; then
    echo "⚠️  Spazio disco: ${available_gb}GB disponibili, 8GB consigliati"
else
    echo "✅ Spazio disco sufficiente: ${available_gb}GB disponibili"
fi

echo ""
echo "📦 Controllo installazione CARLA..."

if [ -d "$INSTALL_DIR/$CARLA_FOLDER" ]; then
    echo "✅ CARLA è già installato in $INSTALL_DIR/$CARLA_FOLDER"
else
    echo "📥 Scaricando CARLA $CARLA_VERSION con aria2c..."
    mkdir -p "$INSTALL_DIR"
    cd "$INSTALL_DIR"
    
    echo "🌐 Download da: $CARLA_URL"
    
    # Usa aria2c se disponibile, altrimenti fallback a curl
    if command -v aria2c &> /dev/null; then
        echo "🚀 Download accelerato con aria2c (16 connessioni)..."
        if ! aria2c -x 16 -s 16 --file-allocation=none --continue=true "$CARLA_URL" -o carla.tar.gz; then
            echo "❌ Errore download con aria2c"
            exit 1
        fi
    else
        echo "🚀 Download con curl..."
        if ! curl -L "$CARLA_URL" -o carla.tar.gz --progress-bar; then
            echo "❌ Errore download CARLA"
            exit 1
        fi
    fi
    echo "✅ Download completato"

    echo "📦 Estraendo CARLA..."
    mkdir -p "./$CARLA_FOLDER"
    if ! tar -xzf carla.tar.gz -C "./$CARLA_FOLDER" --strip-components=1; then
        echo "❌ Errore estrazione archivio"
        exit 1
    fi
    rm carla.tar.gz
    echo "✅ Estrazione completata"
    
    # Impostazione permessi
    echo "🔧 Impostazione permessi..."
    chmod +x "./$CARLA_FOLDER/CarlaUE4.sh" 2>/dev/null || true
    chmod +x "./$CARLA_FOLDER/CarlaUE4" 2>/dev/null || true
    find "./$CARLA_FOLDER" -name "*.so" -exec chmod +x {} \; 2>/dev/null || true
    find "./$CARLA_FOLDER/PythonAPI" -name "*.egg" -exec chmod +r {} \; 2>/dev/null || true
    
    cd ..
fi

echo ""
echo "🚀 Avviando CARLA server..."
cd "$INSTALL_DIR/$CARLA_FOLDER"

# Verifica eseguibile
if [ ! -f "./CarlaUE4.sh" ]; then
    echo "❌ CarlaUE4.sh non trovato!"
    exit 1
fi

echo "✅ Avvio CARLA Server con parametri ottimizzati..."
./CarlaUE4.sh -RenderOffScreen -carla-server -fps=20 -quality-level=Low -opengl &
CARLA_PID=$!
echo "✅ CARLA avviato (PID: $CARLA_PID)"

# Salva PID per cleanup
echo $CARLA_PID > /tmp/carla.pid

echo ""
echo "⏳ Attesa avvio server (10 secondi)..."
sleep 10

# Verifica se CARLA server risponde con retry
echo "🔄 Test connessione CARLA Server..."
max_attempts=5
attempt=1

while [ $attempt -le $max_attempts ]; do
    if curl -s --connect-timeout 5 http://localhost:2000 >/dev/null 2>&1; then
        echo "✅ CARLA Server online"
        break
    else
        echo "🔄 Tentativo $attempt/$max_attempts..."
        sleep 3
        ((attempt++))
    fi
done

if [ $attempt -gt $max_attempts ]; then
    echo "⚠️  CARLA Server potrebbe non essere ancora pronto"
    echo "   Il server continuerà ad avviarsi in background"
fi

echo ""
echo "🧱 Verifica docker-compose.yml..."
cd "$(dirname "$0")"

if [ ! -f "docker-compose.yml" ]; then
    echo "❌ docker-compose.yml non trovato nella directory corrente!"
    echo "   Directory corrente: $(pwd)"
    echo "   Assicurati che il file sia presente e riprova"
    exit 1
fi

echo "✅ docker-compose.yml trovato"
echo "🧱 Avvio dei container Docker..."

# Usa docker-compose o docker compose in base a quello disponibile
if command -v docker-compose &> /dev/null; then
    docker-compose up -d
elif docker compose version &> /dev/null; then
    docker compose up -d
else
    echo "❌ Errore: Docker Compose non disponibile"
    exit 1
fi

if [ $? -eq 0 ]; then
    echo "✅ Container Docker avviati"
else
    echo "❌ Errore avvio container Docker"
    kill $CARLA_PID 2>/dev/null || true
    exit 1
fi

echo ""
echo "🎉 Setup completato con successo!"
echo "📋 Riepilogo:"
echo "   • CARLA Server: http://localhost:2000 (PID: $CARLA_PID)"
echo "   • Container Docker: avviati in background"
echo "   • Log container: docker compose logs -f"
echo "   • Fermare container: docker compose down"
echo "   • Fermare CARLA: kill $CARLA_PID"
echo ""
echo "💡 Per cleanup completo:"
echo "   docker compose down && kill \$(cat /tmp/carla.pid 2>/dev/null) 2>/dev/null || true"