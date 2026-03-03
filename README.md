# CARLA Installer 🚗

Un set di installer automatici per **CARLA Simulator** che gestiscono download, installazione, avvio del server e integrazione con Docker containers.

## 📋 Panoramica

CARLA (Car Learning to Act) è un simulatore open-source per la ricerca di veicoli autonomi. Questi installer automatizzano:

- ✅ **Download automatico** di CARLA dalla repository ufficiale
- ✅ **Installazione** con estrazione e configurazione permessi
- ✅ **Avvio server CARLA** con parametri ottimizzati
- ✅ **Integrazione Docker** per microservizi aggiuntivi
- ✅ **Controlli prerequisiti** completi per ogni piattaforma

## 🗂️ Versioni Disponibili

### Windows
- **`setup_carla_windows.ps1`** - PowerShell (consigliato)
- **`setup_carla_windows.bat`** - Batch script (compatibilità)

### Linux  
- **`setup_carla_linux.sh`** - Bash standard
- **`setup_carla_linux_aria2c.sh`** - Con aria2c per download accelerato

## 🚀 Quick Start

### Windows (PowerShell)
```powershell
# Esegui come Amministratore o con permessi Docker
.\setup_carla_windows.ps1
```

### Windows (Batch)
```cmd
# Esegui dal prompt comandi
setup_carla_windows.bat
```

### Linux (Standard)
```bash
# Rendi eseguibile e avvia
chmod +x setup_carla_linux.sh
./setup_carla_linux.sh
```

### Linux (Download Accelerato)
```bash
# Installa aria2 per download più veloce
sudo apt-get install aria2  # Ubuntu/Debian
chmod +x setup_carla_linux_aria2c.sh
./setup_carla_linux_aria2c.sh
```

## 📋 Prerequisiti

### Windows
| Componente | Stato | Come installare |
|------------|-------|-----------------|
| **Docker Desktop** | ✅ Obbligatorio | [Download](https://www.docker.com/products/docker-desktop/) |
| **PowerShell 5.0+** | ✅ Obbligatorio | Incluso in Windows 10+ |
| **Visual C++ Redistributable** | ⚠️ Consigliato | [Download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) |
| **DirectX End-User Runtime** | ⚠️ Consigliato | [Download](https://www.microsoft.com/en-us/download/details.aspx?id=35) |
| **8GB spazio disco** | ⚠️ Consigliato | - |

### Linux
| Componente | Stato | Come installare |
|------------|-------|-----------------|
| **Docker Engine** | ✅ Obbligatorio | `sudo apt-get install docker.io` |
| **Docker Compose** | ✅ Obbligatorio | `sudo apt-get install docker-compose` |
| **curl/wget** | ✅ Obbligatorio | `sudo apt-get install curl` |
| **tar** | ✅ Obbligatorio | Preinstallato |
| **aria2c** | 🚀 Opzionale | `sudo apt-get install aria2` |
| **Librerie grafiche** | ⚠️ Consigliate | `sudo apt-get install vulkan-utils libomp5 libc++1` |
| **8GB spazio disco** | ⚠️ Consigliato | - |

## ⚙️ Configurazione

### Parametri CARLA
```bash
CARLA_VERSION="0-9-12"                                    # Versione CARLA
CARLA_URL="https://tiny.carla.org/carla-{version}"       # URL download ufficiale
INSTALL_DIR="./carla"                                     # Directory installazione
```

### Parametri Avvio Server
```bash
# Parametri ottimizzati per performance e stabilità
-RenderOffScreen      # Nessuna GUI (headless)
-carla-server        # Modalità server
-fps=20              # 20 FPS (bilanciamento performance)
-quality-level=Low   # Qualità grafica ridotta
-opengl              # Rendering OpenGL (Linux)
```

## 🐳 Integrazione Docker

Gli installer cercano automaticamente `docker-compose.yml` nella directory corrente e avviano i container specificati.

### Esempio docker-compose.yml
```yaml
volumes:
  shared_sync:

services:
  world_setup:
    build:
      context: .
      dockerfile: world_setup/dockerfile
    environment:
      - CARLA_HOST=host.docker.internal
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./common:/app/common:ro
      - ./spawned_shoulder_vehicles.json:/app/spawned_shoulder_vehicles.json
      - shared_sync:/app/shared_sync
    networks:
      - carla-net

  gen_dataset:
    build:
      context: .
      dockerfile: gen_dataset/dockerfile
    depends_on:
      - world_setup
    environment:
      - CARLA_HOST=host.docker.internal
      - PYTHONUNBUFFERED=1
      - DATASET_ROOT=/app/output/
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./common:/app/common:ro
      - ./spawned_shoulder_vehicles.json:/app/spawned_shoulder_vehicles.json:ro
      - ./dataset_output:/app/output
      - shared_sync:/app/shared_sync
    networks:
      - carla-net

networks:
  carla-net:
    driver: bridge
```

**Spiegazione componenti:**
- **`world_setup`**: Configurazione iniziale del mondo CARLA
- **`gen_dataset`**: Generazione dataset per training ML
- **`shared_sync`**: Volume condiviso per sincronizzazione dati
- **`host.docker.internal`**: Connessione al CARLA server locale
- **`carla-net`**: Rete dedicata per comunicazione container

## 🔧 Struttura Directory

```
project/
├── carla/                                    # Directory installazione CARLA
│   └── CARLA_0-9-12/                        # CARLA estratto
│       ├── CarlaUE4.exe                     # Eseguibile Windows
│       ├── CarlaUE4.sh                      # Script Linux
│       └── PythonAPI/                       # API Python
├── world_setup/                             # Container setup mondo
│   └── dockerfile                          
├── gen_dataset/                             # Container generazione dataset
│   └── dockerfile
├── common/                                  # Codice condiviso
├── dataset_output/                          # Output dataset generati
├── spawned_shoulder_vehicles.json          # Configurazione veicoli
├── docker-compose.yml                      # Configurazione container
├── setup_carla_windows.ps1                 # Installer Windows
├── setup_carla_linux.sh                    # Installer Linux
└── README.md                               # Questa documentazione
```

## 🌐 Endpoint e Porte

| Servizio | URL | Descrizione |
|----------|-----|-------------|
| **CARLA Server** | `http://localhost:2000` | Server principale CARLA |
| **CARLA RPC** | `localhost:2000` | API Remote Procedure Call |
| **Container custom** | Varie | Definite in `docker-compose.yml` |

## 🐛 Troubleshooting

### Windows

**Docker Desktop non si avvia**
```powershell
# Verifica Hyper-V e WSL2
dism.exe /online /enable-feature /featurename:Microsoft-Hyper-V /all
wsl --update
```

**Errore "Expand-Archive"**
```powershell
# Verifica versione PowerShell
$PSVersionTable.PSVersion
# Aggiorna se < 5.0
```

**CARLA non si avvia**
```powershell
# Verifica DirectX e Visual C++
dxdiag
# Reinstalla Visual C++ Redistributable
```

### Linux

**Permessi Docker**
```bash
# Aggiungi utente al gruppo docker
sudo usermod -aG docker $USER
newgrp docker
```

**Librerie mancanti**
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install vulkan-utils libomp5 libc++1

# CentOS/RHEL
sudo yum install vulkan-loader libomp libcxx
```

**Display headless**
```bash
# Configura Xvfb per rendering headless
sudo apt-get install xvfb
export DISPLAY=:99
Xvfb :99 -screen 0 1024x768x24 &
```

**CARLA non risponde**
```bash
# Verifica processi CARLA
ps aux | grep Carla
# Verifica porte
netstat -tlnp | grep 2000
# Log CARLA
tail -f ~/.config/Epic/CarlaUE4/Saved/Logs/CarlaUE4.log
```

## 📊 Requisiti Sistema

### Minimi
- **RAM**: 8GB
- **Storage**: 8GB liberi
- **CPU**: Quad-core 2.0GHz+
- **GPU**: Qualsiasi (anche integrata)
- **OS**: Windows 10+ / Ubuntu 18.04+ / CentOS 7+

### Consigliati
- **RAM**: 16GB+
- **Storage**: SSD con 20GB+ liberi
- **CPU**: 8-core 3.0GHz+
- **GPU**: GTX 1070+ / RX 580+ / 6GB VRAM
- **Network**: Banda larga per download iniziale

## 🎯 Casi d'Uso

### Sviluppo e Test
```bash
# Avvio rapido per sviluppo
./setup_carla_linux.sh
# CARLA + container di sviluppo pronti in ~5 minuti
```

### Produzione/Ricerca
```bash
# Download accelerato + setup completo
./setup_carla_linux_aria2c.sh
# Ambiente completo per simulazioni intensive
```

### CI/CD Pipeline
```yaml
# GitHub Actions / GitLab CI
- name: Setup CARLA
  run: |
    chmod +x setup_carla_linux.sh
    ./setup_carla_linux.sh
    # CARLA pronto per test automatici
```

## 🔄 Gestione Lifecycle

### Avvio Manuale
```bash
# Solo CARLA server
cd carla/CARLA_0-9-12
./CarlaUE4.sh -RenderOffScreen &

# Solo container Docker  
docker compose up -d
```

### Stop e Cleanup
```bash
# Ferma container
docker compose down

# Ferma CARLA server
kill $(cat /tmp/carla.pid)  # Linux
# oppure TaskManager su Windows

# Cleanup completo
docker compose down --volumes --remove-orphans
docker system prune -f
```

## 🛠️ Personalizzazione

### Modifica Versione CARLA
```bash
# Nei file di configurazione
CARLA_VERSION="0-9-13"  # Nuova versione
```

### Parametri Server Custom
```bash
# Aggiungi parametri personalizzati
./CarlaUE4.sh -RenderOffScreen -carla-server \
  -fps=30 \                    # FPS più alti
  -quality-level=High \        # Qualità migliore
  -world-port=2000 \          # Porta custom
  -no-rendering-thread        # Single thread
```

### Docker Compose Custom
```yaml
# Configurazione per generazione dataset
volumes:
  shared_sync:

services:
  world_setup:
    build:
      context: .
      dockerfile: world_setup/dockerfile
    environment:
      - CARLA_HOST=host.docker.internal
    volumes:
      - ./common:/app/common:ro
      - shared_sync:/app/shared_sync
    networks:
      - carla-net

  custom_service:
    image: your-custom-image:latest
    environment:
      - CARLA_HOST=host.docker.internal
      - CUSTOM_CONFIG=value
    volumes:
      - ./your_data:/app/data
    networks:
      - carla-net
```

## 📚 Risorse Utili

- **CARLA Documentation**: https://carla.readthedocs.io/
- **CARLA GitHub**: https://github.com/carla-simulator/carla
- **Python API**: https://carla.readthedocs.io/en/latest/python_api/
- **Docker Hub**: https://hub.docker.com/u/carlasim
- **Community Forum**: https://github.com/carla-simulator/carla/discussions

## 📄 Licenza

CARLA è distribuito sotto licenza MIT. Questi installer sono forniti "as-is" per facilitare l'installazione.

## 🤝 Contributi

Per miglioramenti o segnalazioni:
1. Testa su diverse distribuzioni Linux / versioni Windows
2. Segnala problemi di compatibilità
3. Proponi ottimizzazioni per casi d'uso specifici

---

**💡 Tip**: Per progetti di ricerca, considera l'uso della versione `aria2c` su Linux per download più veloci dei dataset CARLA aggiuntivi.