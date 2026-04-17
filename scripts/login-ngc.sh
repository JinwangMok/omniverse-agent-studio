#!/usr/bin/env bash
set -euo pipefail

# ── Colors ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BOLD='\033[1m'; NC='\033[0m'

info() { echo -e "${BOLD}[INFO]${NC}  $*"; }
ok()   { echo -e "${GREEN}[OK]${NC}    $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC}  $*"; }
die()  { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_ROOT/.env"

NGC_REGISTRY="nvcr.io"

echo -e "\n${BOLD}=== NGC Container Registry Login ===${NC}\n"

# ── Load NGC_API_KEY from .env ─────────────────────────────────────────────────
NGC_API_KEY=""
if [ -f "$ENV_FILE" ]; then
    NGC_API_KEY=$(grep "^NGC_API_KEY=" "$ENV_FILE" | cut -d= -f2- | tr -d '"' || echo "")
fi

if [ -z "$NGC_API_KEY" ]; then
    warn "NGC_API_KEY not found in .env"
    info "Get a free API key at: https://ngc.nvidia.com/setup/api-key"
    read -r -s -p "Enter NGC API key: " NGC_API_KEY
    echo ""
fi

if [ -z "$NGC_API_KEY" ]; then
    die "NGC_API_KEY is required to pull Isaac Sim from NGC."
fi

# ── Docker login ───────────────────────────────────────────────────────────────
info "Logging in to $NGC_REGISTRY..."
echo "$NGC_API_KEY" | docker login "$NGC_REGISTRY" -u "\$oauthtoken" --password-stdin

ok "Successfully authenticated with NGC ($NGC_REGISTRY)"
info "You can now pull Isaac Sim: docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2"

# ── Optionally save key to .env ───────────────────────────────────────────────
if [ -f "$ENV_FILE" ]; then
    local_key=$(grep "^NGC_API_KEY=" "$ENV_FILE" | cut -d= -f2- | tr -d '"' || echo "")
    if [ -z "$local_key" ] && [ -n "$NGC_API_KEY" ]; then
        read -r -p "Save NGC_API_KEY to .env for future use? [y/N] " reply
        if [[ "${reply,,}" == "y" ]]; then
            sed -i "s|^NGC_API_KEY=.*|NGC_API_KEY=${NGC_API_KEY}|" "$ENV_FILE"
            ok "NGC_API_KEY saved to .env"
        fi
    fi
fi
