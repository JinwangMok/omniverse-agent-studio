#!/usr/bin/env bash
set -euo pipefail

# ── Colors ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BOLD='\033[1m'; NC='\033[0m'

info() { echo -e "${BOLD}[INFO]${NC}  $*"; }
ok()   { echo -e "${GREEN}[OK]${NC}    $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC}  $*"; }
die()  { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

confirm() {
    local prompt="${1:-Continue?} [y/N] "
    local reply
    read -r -p "$prompt" reply
    [[ "${reply,,}" == "y" ]]
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo -e "\n${BOLD}=== Omniverse Agent Studio — Dev Bootstrap ===${NC}\n"
info "Project root: $PROJECT_ROOT"

# ── Python virtual environments ────────────────────────────────────────────────
setup_python_venvs() {
    local services=("usd-mcp" "blender-mcp" "agent")
    for svc in "${services[@]}"; do
        local svc_dir="$PROJECT_ROOT/services/$svc"
        if [ ! -d "$svc_dir" ]; then
            warn "Service directory not found: $svc_dir — skipping"
            continue
        fi
        local venv_dir="$svc_dir/.venv"
        if [ -d "$venv_dir" ]; then
            ok "venv already exists: services/$svc/.venv"
        else
            info "Creating venv for services/$svc..."
            python3 -m venv "$venv_dir"
            ok "Created: services/$svc/.venv"
        fi
        if [ -f "$svc_dir/pyproject.toml" ]; then
            info "Installing services/$svc in editable mode..."
            "$venv_dir/bin/pip" install -q --upgrade pip
            "$venv_dir/bin/pip" install -q -e "${svc_dir}[dev]" 2>/dev/null || \
                "$venv_dir/bin/pip" install -q -e "$svc_dir"
            ok "services/$svc installed"
        fi
    done
}

# ── Node / web frontend ────────────────────────────────────────────────────────
setup_web() {
    local web_dir="$PROJECT_ROOT/web"
    if [ ! -d "$web_dir" ]; then
        warn "web/ directory not found — skipping Node setup"
        return
    fi
    if ! command -v node &>/dev/null; then
        warn "node not found — skipping web setup. Install Node >= 18 and re-run."
        return
    fi
    local node_ver
    node_ver=$(node --version | sed 's/v//' | cut -d. -f1)
    if [ "$node_ver" -lt 18 ] 2>/dev/null; then
        warn "Node $(node --version) found but >= 18 required. Please upgrade."
        return
    fi
    ok "Node $(node --version) found"
    if [ ! -d "$web_dir/node_modules" ]; then
        info "Installing web dependencies..."
        confirm "Run npm install in web/?" && (cd "$web_dir" && npm install)
        ok "web/node_modules installed"
    else
        ok "web/node_modules already present"
    fi
}

# ── Git hooks ──────────────────────────────────────────────────────────────────
setup_git_hooks() {
    local hooks_dir="$PROJECT_ROOT/.git/hooks"
    if [ ! -d "$hooks_dir" ]; then
        warn ".git/hooks not found — not a git repo root?"
        return
    fi
    local pre_commit="$hooks_dir/pre-commit"
    if [ -f "$pre_commit" ]; then
        ok "pre-commit hook already exists"
        return
    fi
    info "Installing pre-commit hook (ruff + shellcheck)..."
    cat > "$pre_commit" <<'HOOK'
#!/usr/bin/env bash
set -e
if command -v ruff &>/dev/null; then
    ruff check services/ || { echo "[pre-commit] ruff errors — fix before committing"; exit 1; }
fi
if command -v shellcheck &>/dev/null; then
    shellcheck scripts/*.sh || { echo "[pre-commit] shellcheck errors — fix before committing"; exit 1; }
fi
HOOK
    chmod +x "$pre_commit"
    ok "pre-commit hook installed"
}

# ── Stages directory ───────────────────────────────────────────────────────────
setup_stages() {
    local stages_dir="$PROJECT_ROOT/stages"
    mkdir -p "$stages_dir"
    if [ ! -f "$stages_dir/default.usda" ]; then
        warn "stages/default.usda not found — the USD worker should create it."
    else
        ok "stages/default.usda present"
    fi
}

# ── Run all ────────────────────────────────────────────────────────────────────
setup_stages
setup_python_venvs
setup_web
setup_git_hooks

echo ""
ok "Dev bootstrap complete!"
info "Start all services with: make up"
info "Or start individual services with: docker compose up <service>"
