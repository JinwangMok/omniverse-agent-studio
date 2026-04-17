#!/usr/bin/env bash
set -euo pipefail

# ── Colors ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BOLD='\033[1m'; NC='\033[0m'

PASS() { echo -e "${GREEN}[PASS]${NC} $*"; }
WARN() { echo -e "${YELLOW}[WARN]${NC} $*"; }
FAIL() { echo -e "${RED}[FAIL]${NC} $*"; }
INFO() { echo -e "${BOLD}[INFO]${NC} $*"; }

ERRORS=0
WARNINGS=0

check_cmd() {
    local cmd="$1" label="${2:-$1}"
    if command -v "$cmd" &>/dev/null; then
        local ver
        ver=$("$cmd" --version 2>&1 | head -1 || true)
        PASS "$label found: $ver"
    else
        FAIL "$label not found"
        ERRORS=$((ERRORS + 1))
    fi
}

check_docker_version() {
    if ! command -v docker &>/dev/null; then
        FAIL "Docker not found"
        ERRORS=$((ERRORS + 1))
        return
    fi
    local ver
    ver=$(docker version --format '{{.Server.Version}}' 2>/dev/null || echo "unknown")
    local major
    major=$(echo "$ver" | cut -d. -f1)
    if [ "$major" -ge 24 ] 2>/dev/null; then
        PASS "Docker $ver (>= 24 required)"
    else
        WARN "Docker $ver found but >= 24 recommended"
        WARNINGS=$((WARNINGS + 1))
    fi
}

check_docker_compose() {
    if docker compose version &>/dev/null 2>&1; then
        local ver
        ver=$(docker compose version --short 2>/dev/null || echo "unknown")
        PASS "Docker Compose plugin $ver"
    else
        FAIL "Docker Compose plugin not found (docker compose v2 required)"
        ERRORS=$((ERRORS + 1))
    fi
}

check_nvidia_driver() {
    if command -v nvidia-smi &>/dev/null; then
        local driver_ver
        driver_ver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader 2>/dev/null | head -1 || echo "unknown")
        local driver_major
        driver_major=$(echo "$driver_ver" | cut -d. -f1)
        if [ "$driver_major" -ge 580 ] 2>/dev/null; then
            PASS "NVIDIA driver $driver_ver (>= 580 required for Isaac Sim 6.0)"
        else
            WARN "NVIDIA driver $driver_ver found but >= 580.65.06 required for Isaac Sim 6.0"
            WARNINGS=$((WARNINGS + 1))
        fi
    else
        FAIL "nvidia-smi not found — NVIDIA driver required"
        ERRORS=$((ERRORS + 1))
    fi
}

check_gpu_vram() {
    if ! command -v nvidia-smi &>/dev/null; then
        return
    fi
    local vram_mib
    vram_mib=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ' || echo "0")
    local vram_gib=$(( vram_mib / 1024 ))
    if [ "$vram_gib" -ge 16 ] 2>/dev/null; then
        PASS "GPU VRAM ${vram_gib}GB (>= 16GB recommended for Isaac Sim 6.0)"
    elif [ "$vram_gib" -ge 8 ] 2>/dev/null; then
        WARN "GPU VRAM ${vram_gib}GB — Isaac Sim 6.0 recommends 16GB minimum (RTX 4080). 8GB may work with Isaac Sim 4.5 fallback."
        WARNINGS=$((WARNINGS + 1))
    else
        FAIL "GPU VRAM ${vram_gib}GB — minimum 8GB required"
        ERRORS=$((ERRORS + 1))
    fi
}

check_nvidia_container_toolkit() {
    if docker info 2>/dev/null | grep -q "nvidia"; then
        PASS "nvidia-container-toolkit detected in Docker runtime"
    elif command -v nvidia-ctk &>/dev/null; then
        WARN "nvidia-ctk found but Docker runtime may not be configured. Run: nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker"
        WARNINGS=$((WARNINGS + 1))
    else
        FAIL "nvidia-container-toolkit not found — required for GPU containers"
        ERRORS=$((ERRORS + 1))
    fi
}

check_ram() {
    local ram_kb ram_gb
    ram_kb=$(grep MemTotal /proc/meminfo 2>/dev/null | awk '{print $2}' || echo "0")
    ram_gb=$(( ram_kb / 1024 / 1024 ))
    if [ "$ram_gb" -ge 32 ] 2>/dev/null; then
        PASS "RAM ${ram_gb}GB (>= 32GB required)"
    else
        WARN "RAM ${ram_gb}GB — Isaac Sim 6.0 requires 32GB minimum"
        WARNINGS=$((WARNINGS + 1))
    fi
}

check_disk() {
    local avail_kb avail_gb
    avail_kb=$(df -k . 2>/dev/null | awk 'NR==2 {print $4}' || echo "0")
    avail_gb=$(( avail_kb / 1024 / 1024 ))
    if [ "$avail_gb" -ge 50 ] 2>/dev/null; then
        PASS "Disk space ${avail_gb}GB available (>= 50GB required)"
    else
        WARN "Disk space ${avail_gb}GB available — >= 50GB SSD recommended"
        WARNINGS=$((WARNINGS + 1))
    fi
}

check_env_file() {
    if [ -f .env ]; then
        PASS ".env file exists"
        if grep -q "^NGC_API_KEY=$" .env || grep -q "^NGC_API_KEY=\"\"$" .env 2>/dev/null; then
            WARN ".env NGC_API_KEY is not set — required to pull Isaac Sim from NGC. Run: make login-ngc"
            WARNINGS=$((WARNINGS + 1))
        fi
        if grep -q "^ANTHROPIC_API_KEY=$" .env && grep -q "^OPENAI_API_KEY=$" .env 2>/dev/null; then
            WARN ".env: neither ANTHROPIC_API_KEY nor OPENAI_API_KEY is set — at least one required for agent service"
            WARNINGS=$((WARNINGS + 1))
        fi
    else
        WARN ".env not found — copy .env.example to .env and fill in secrets"
        WARNINGS=$((WARNINGS + 1))
    fi
}

check_ports() {
    local ports=(49100 47998 8001 8002 8080 3000 8210)
    for port in "${ports[@]}"; do
        if ss -tlnp 2>/dev/null | grep -q ":${port} " || \
           netstat -tlnp 2>/dev/null | grep -q ":${port} "; then
            WARN "Port $port is already in use"
            WARNINGS=$((WARNINGS + 1))
        fi
    done
    PASS "Port availability checked (${ports[*]})"
}

# ── Run checks ────────────────────────────────────────────────────────────────
echo -e "\n${BOLD}=== Omniverse Agent Studio — Preflight Check ===${NC}\n"

INFO "── System ──────────────────────────────────"
check_ram
check_disk

INFO "── NVIDIA GPU ──────────────────────────────"
check_nvidia_driver
check_gpu_vram
check_nvidia_container_toolkit

INFO "── Docker ──────────────────────────────────"
check_docker_version
check_docker_compose

INFO "── CLI Tools ───────────────────────────────"
check_cmd curl
check_cmd git

INFO "── Project Config ──────────────────────────"
check_env_file
check_ports

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
if [ "$ERRORS" -gt 0 ]; then
    FAIL "Preflight FAILED — $ERRORS error(s), $WARNINGS warning(s). Fix errors before continuing."
    exit 1
elif [ "$WARNINGS" -gt 0 ]; then
    WARN "Preflight passed with $WARNINGS warning(s). Review above before proceeding."
    exit 0
else
    PASS "All preflight checks passed."
    exit 0
fi
