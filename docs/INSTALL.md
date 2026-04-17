# Installation Guide — Omniverse Agent Studio

## Prerequisites

### Minimum System Requirements

- **OS:** Linux (Ubuntu 22.04/24.04) or Windows 10/11 + WSL2
- **GPU:** NVIDIA with NVENC (RTX 30xx+; RTX 4080/16GB officially recommended for Isaac Sim 6.0)
- **GPU VRAM:** 16 GB recommended (8 GB minimum, may work on Isaac Sim 4.5 only)
- **RAM:** 32 GB system RAM
- **Storage:** 50 GB SSD free
- **Driver:** NVIDIA 580.65.06+ (Linux), 580.88+ (Windows)
- **Docker:** Docker 24+, Docker Compose plugin, nvidia-container-toolkit

### Rejected GPU Classes

- **A100, H100:** No NVENC hardware → WebRTC streaming fails silently.

## Linux (Ubuntu 22.04/24.04)

### Automated Installation

Run the provided install script from the project root:

```bash
bash scripts/install-linux.sh
```

This script:
1. Checks preflight requirements (GPU, driver, Docker, nvidia-container-toolkit)
2. Installs Docker, NVIDIA container toolkit, uv, Node 20, Blender 4.2.10, usd-core
3. Prompts for NGC API key and logs into `nvcr.io`
4. Pulls the Isaac Sim image `nvcr.io/nvidia/isaac-sim:6.0.0-dev2`
5. Copies `.env.example` → `.env`

### Manual Steps

If you prefer manual setup:

```bash
# 1. Install Docker (if not present)
curl -fsSL https://get.docker.com -o get-docker.sh && sh get-docker.sh

# 2. Install NVIDIA Container Toolkit
distribution=$(. /etc/os-release; echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker

# 3. Get NGC API key
# Visit https://ngc.nvidia.com/setup/api-key, copy your key

# 4. Log into NGC
docker login nvcr.io
# Username: $oauthtoken
# Password: <your-api-key>

# 5. Pull Isaac Sim image
docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2

# 6. Install uv (Python package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 7. Install Node 20 (e.g., via nvm)
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash
nvm install 20

# 8. Clone and configure project
git clone <repo-url> omniverse-agent-studio
cd omniverse-agent-studio
cp .env.example .env
# Edit ISAACSIM_HOST to your LAN IP (run: hostname -I | awk '{print $1}')
```

## Windows 10/11 (WSL2 + Docker Desktop)

### Automated Installation

Run the PowerShell script from project root (run as Administrator):

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.\scripts\install-windows.ps1
```

This script:
1. Checks for admin privileges
2. Enables WSL2 feature and installs Ubuntu 22.04 distro
3. Installs Docker Desktop for Windows
4. Checks NVIDIA driver (via WMI)
5. Installs Blender 4.2.10 and Python 3.11
6. Prompts for NGC key and configures docker login in WSL
7. Advises running the Linux install script inside WSL to complete setup

### Manual Steps (Windows)

```powershell
# 1. Enable WSL2
wsl --install -d Ubuntu-22.04

# 2. Install Docker Desktop for Windows
# Download: https://www.docker.com/products/docker-desktop

# 3. In Docker Desktop settings:
#    - Enable WSL2 backend
#    - Enable Ubuntu-22.04 integration

# 4. Inside WSL2 (Ubuntu terminal):
wsl -d Ubuntu-22.04

# 5. Then follow Linux manual steps above
```

## macOS (Not Supported for Isaac Sim)

Isaac Sim containers require Linux. For local development only:

```bash
# Install dependencies (no Isaac Sim container support)
brew install docker docker-compose node python@3.11 blender
# Run USD MCP and Blender MCP only (no Isaac Sim)
```

## Environment Configuration

After installation, edit `.env` in the project root:

```bash
# Isaac Sim
ISAAC_SIM_IMAGE=nvcr.io/nvidia/isaac-sim:6.0.0-dev2
ISAACSIM_HOST=<your-machine-ip>  # e.g., 192.168.1.100, or 127.0.0.1 for localhost
ISAACSIM_SIGNAL_PORT=49100
ISAACSIM_STREAM_PORT=47998

# NGC and LLM
NGC_API_KEY=<your-api-key>
ANTHROPIC_API_KEY=<your-claude-key>
OPENAI_API_KEY=<your-openai-key>  # optional fallback

# Service Ports
USD_MCP_PORT=8001
BLENDER_MCP_PORT=8002
AGENT_PORT=8080
WEB_PORT=3000

# Shared Stage
DEFAULT_STAGE=/workspace/stages/default.usda
```

## Starting Services

```bash
# Preflight check
bash scripts/preflight-check.sh

# Bring up all services
docker compose up

# Or individual services
docker compose up usd-mcp blender-mcp agent web
# (isaac-sim requires GPU and NGC login)

# Check logs
docker compose logs -f agent
docker compose logs -f web
```

Once running:
- **Web:** http://localhost:3000
- **Agent API:** http://localhost:8080/docs
- **Isaac Sim:** http://<ISAACSIM_HOST>:8210 (if WebRTC connected)

## Troubleshooting Installation

### Docker permission denied
```bash
sudo usermod -aG docker $USER
# Restart terminal or: newgrp docker
```

### NVIDIA GPU not detected in container
```bash
docker run --rm --gpus all nvidia/cuda:12.4.1-runtime-ubuntu22.04 nvidia-smi
# If this fails, reinstall nvidia-container-toolkit
```

### NGC login fails
```bash
# Verify NGC key at https://ngc.nvidia.com/setup/api-key
docker logout nccr.io
docker login nccr.io  # try again
```

### Isaac Sim image pull timeout (large image ~4GB)
```bash
# Use retry with longer timeout
timeout 3600 docker pull nccr.io/nvidia/isaac-sim:6.0.0-dev2
```

See `TROUBLESHOOTING.md` for more details.
