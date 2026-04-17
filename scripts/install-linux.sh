#!/usr/bin/env bash
set -euo pipefail

# ── Colors ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BOLD='\033[1m'; NC='\033[0m'

info()  { echo -e "${BOLD}[INFO]${NC}  $*"; }
ok()    { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
die()   { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

confirm() {
    local prompt="${1:-Continue?} [y/N] "
    local reply
    read -r -p "$prompt" reply
    [[ "${reply,,}" == "y" ]]
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# ── Detect distro ─────────────────────────────────────────────────────────────
detect_distro() {
    if [ -f /etc/os-release ]; then
        # shellcheck source=/dev/null
        source /etc/os-release
        echo "${ID:-unknown}"
    else
        echo "unknown"
    fi
}

DISTRO=$(detect_distro)

# ── Docker ────────────────────────────────────────────────────────────────────
install_docker() {
    if command -v docker &>/dev/null; then
        ok "Docker already installed: $(docker --version)"
        return
    fi
    info "Installing Docker via get.docker.com..."
    warn "This will download and run the official Docker install script."
    confirm "Proceed with Docker installation?" || die "Aborted."
    curl -fsSL https://get.docker.com | sh
    sudo usermod -aG docker "$USER"
    ok "Docker installed. You may need to log out and back in for group changes."
}

# ── Docker Compose plugin ──────────────────────────────────────────────────────
install_docker_compose() {
    if docker compose version &>/dev/null 2>&1; then
        ok "Docker Compose plugin already installed"
        return
    fi
    info "Docker Compose v2 plugin not found."
    warn "Install via your package manager or update Docker Desktop."
    die "Please install Docker Compose v2 and re-run this script."
}

# ── nvidia-container-toolkit ──────────────────────────────────────────────────
install_nvidia_container_toolkit() {
    if docker info 2>/dev/null | grep -q "nvidia"; then
        ok "nvidia-container-toolkit already configured in Docker"
        return
    fi
    if command -v nvidia-ctk &>/dev/null; then
        info "nvidia-ctk found but Docker runtime may not be configured."
        warn "Configuring Docker runtime for NVIDIA GPU support..."
        confirm "Run: sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker?" || {
            warn "Skipping nvidia-container-toolkit configuration."
            return
        }
        sudo nvidia-ctk runtime configure --runtime=docker
        sudo systemctl restart docker
        ok "NVIDIA container runtime configured."
        return
    fi
    info "Installing nvidia-container-toolkit..."
    warn "This adds NVIDIA's GPG key and apt/yum repository."
    confirm "Proceed with nvidia-container-toolkit installation?" || die "Aborted."

    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
        | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
    curl -fsSL "https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list" \
        | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
        | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

    sudo apt-get update
    sudo apt-get install -y nvidia-container-toolkit
    sudo nvidia-ctk runtime configure --runtime=docker
    sudo systemctl restart docker
    ok "nvidia-container-toolkit installed and Docker runtime configured."
}

# ── .env setup ────────────────────────────────────────────────────────────────
setup_env() {
    cd "$PROJECT_ROOT"
    if [ ! -f .env ]; then
        cp .env.example .env
        info "Created .env from .env.example"
    else
        ok ".env already exists"
    fi

    # Auto-detect host IP
    local host_ip
    host_ip=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "127.0.0.1")
    info "Detected host IP: $host_ip"

    # Prompt for ISAACSIM_HOST
    local current_ip
    current_ip=$(grep "^ISAACSIM_HOST=" .env | cut -d= -f2 || echo "127.0.0.1")
    if [ "$current_ip" = "127.0.0.1" ]; then
        warn "ISAACSIM_HOST is set to 127.0.0.1 — WebRTC requires a real network interface IP."
        confirm "Set ISAACSIM_HOST to $host_ip?" && \
            sed -i "s|^ISAACSIM_HOST=.*|ISAACSIM_HOST=${host_ip}|" .env && \
            ok "ISAACSIM_HOST set to $host_ip"
    fi

    # Prompt for NGC_API_KEY
    local ngc_key
    ngc_key=$(grep "^NGC_API_KEY=" .env | cut -d= -f2 || echo "")
    if [ -z "$ngc_key" ]; then
        warn "NGC_API_KEY is not set. Get a free key at: https://ngc.nvidia.com/setup/api-key"
        read -r -p "Enter your NGC API key (or press Enter to skip): " ngc_key
        if [ -n "$ngc_key" ]; then
            sed -i "s|^NGC_API_KEY=.*|NGC_API_KEY=${ngc_key}|" .env
            ok "NGC_API_KEY saved to .env"
        else
            warn "NGC_API_KEY not set — you will not be able to pull Isaac Sim image."
        fi
    else
        ok "NGC_API_KEY already set"
    fi

    # Prompt for ANTHROPIC_API_KEY
    local anthropic_key
    anthropic_key=$(grep "^ANTHROPIC_API_KEY=" .env | cut -d= -f2 || echo "")
    if [ -z "$anthropic_key" ]; then
        warn "ANTHROPIC_API_KEY is not set."
        read -r -p "Enter your Anthropic API key (or press Enter to skip): " anthropic_key
        if [ -n "$anthropic_key" ]; then
            sed -i "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${anthropic_key}|" .env
            ok "ANTHROPIC_API_KEY saved to .env"
        fi
    else
        ok "ANTHROPIC_API_KEY already set"
    fi
}

# ── Pull images ────────────────────────────────────────────────────────────────
pull_images() {
    cd "$PROJECT_ROOT"
    info "Pulling Docker images (this may take a while on first run)..."
    confirm "Pull all Docker images now?" || { warn "Skipping image pull. Run 'make build' later."; return; }
    docker compose pull --ignore-pull-failures || warn "Some images could not be pulled (expected if Isaac Sim key not set yet)."
    ok "Image pull complete."
}

# ── Run preflight ──────────────────────────────────────────────────────────────
run_preflight() {
    cd "$PROJECT_ROOT"
    info "Running preflight checks..."
    bash scripts/preflight-check.sh || warn "Preflight warnings above — review before starting services."
}

# ── Main ──────────────────────────────────────────────────────────────────────
echo -e "\n${BOLD}=== Omniverse Agent Studio — Linux Installer ===${NC}\n"
info "Project root: $PROJECT_ROOT"
info "Detected distro: $DISTRO"
echo ""

install_docker
install_docker_compose
install_nvidia_container_toolkit
setup_env
run_preflight
pull_images

echo ""
ok "Installation complete!"
info "Next steps:"
echo "  1. Run 'make login-ngc'     to authenticate with NGC (for Isaac Sim)"
echo "  2. Run 'make build'          to build service images"
echo "  3. Run 'make up'             to start all services"
echo "  4. Open http://localhost:3000 in your browser"
