#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# ── Colors / helpers ──────────────────────────────────────────────────────────
function Write-Info  { param([string]$Msg) Write-Host "[INFO]  $Msg" -ForegroundColor Cyan }
function Write-Ok    { param([string]$Msg) Write-Host "[OK]    $Msg" -ForegroundColor Green }
function Write-Warn  { param([string]$Msg) Write-Host "[WARN]  $Msg" -ForegroundColor Yellow }
function Write-Fail  { param([string]$Msg) Write-Host "[FAIL]  $Msg" -ForegroundColor Red }

function Confirm-Step {
    param([string]$Prompt = "Continue?")
    $reply = Read-Host "$Prompt [y/N]"
    return ($reply -eq 'y' -or $reply -eq 'Y')
}

$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$EnvFile     = Join-Path $ProjectRoot ".env"
$EnvExample  = Join-Path $ProjectRoot ".env.example"

Write-Host ""
Write-Host "=== Omniverse Agent Studio — Windows Installer ===" -ForegroundColor White
Write-Host "Project root: $ProjectRoot"
Write-Host ""
Write-Warn "Isaac Sim container requires Linux. On Windows, Isaac Sim runs inside WSL2 + Docker Desktop."
Write-Warn "Ensure Docker Desktop is installed with WSL2 backend and 'Use the WSL 2 based engine' enabled."
Write-Host ""

# ── Admin check ───────────────────────────────────────────────────────────────
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Warn "Not running as Administrator — some steps may fail."
    Write-Warn "Re-run: Start-Process pwsh -Verb RunAs -ArgumentList '-File', '$($MyInvocation.MyCommand.Path)'"
}

# ── WSL2 check ────────────────────────────────────────────────────────────────
function Check-WSL2 {
    Write-Info "Checking WSL2..."
    $wslList = & wsl --list --verbose 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Fail "WSL2 not found."
        Write-Info "Enable WSL2: run in an elevated PowerShell:"
        Write-Host "    wsl --install" -ForegroundColor Gray
        Write-Host "    wsl --set-default-version 2" -ForegroundColor Gray
        if (Confirm-Step "Enable WSL2 now (requires reboot)?") {
            wsl --install
            Write-Warn "Reboot required. Re-run this script after reboot."
            exit 0
        }
    } else {
        Write-Ok "WSL2 available"
    }
}

# ── Docker Desktop check ──────────────────────────────────────────────────────
function Check-Docker {
    Write-Info "Checking Docker..."
    try {
        $null = & docker version 2>&1
        Write-Ok "Docker found: $(docker --version)"
    } catch {
        Write-Fail "Docker not found."
        Write-Info "Download Docker Desktop from: https://www.docker.com/products/docker-desktop/"
        Write-Warn "Install Docker Desktop with WSL2 backend, then re-run this script."
        if (-not (Confirm-Step "Continue anyway (Docker not installed)?")) { exit 1 }
    }
    if (& docker compose version 2>&1 | Select-String "Docker Compose") {
        Write-Ok "Docker Compose plugin found"
    } else {
        Write-Fail "Docker Compose v2 plugin not found — update Docker Desktop."
    }
}

# ── NVIDIA driver check ───────────────────────────────────────────────────────
function Check-NvidiaDriver {
    Write-Info "Checking NVIDIA driver..."
    try {
        $gpuInfo = Get-WmiObject Win32_VideoController -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like "*NVIDIA*" } | Select-Object -First 1
        if ($gpuInfo) {
            Write-Ok "NVIDIA GPU found: $($gpuInfo.Name)"
            Write-Info "Driver: $($gpuInfo.DriverVersion)"
            Write-Warn "Ensure driver >= 580.88 for Isaac Sim 6.0 (Windows)."
        } else {
            Write-Fail "No NVIDIA GPU detected — Isaac Sim requires RTX 30xx+ (16GB VRAM recommended)."
        }
    } catch {
        Write-Warn "Could not query GPU info: $_"
    }
}

# ── Blender install (optional, for local dev) ─────────────────────────────────
function Install-Blender {
    Write-Info "Blender 4.2.10 LTS (optional — only needed for local Blender dev outside Docker)..."
    $blenderExe = "$env:PROGRAMFILES\Blender Foundation\Blender 4.2\blender.exe"
    if (Test-Path $blenderExe) {
        Write-Ok "Blender 4.2 already installed at $blenderExe"
        return
    }
    if (-not (Confirm-Step "Download and install Blender 4.2.10 LTS MSI (~250MB)?")) {
        Write-Warn "Skipping Blender install. Blender MCP service runs inside Docker."
        return
    }
    $blenderUrl = "https://download.blender.org/release/Blender4.2/blender-4.2.10-windows-x64.msi"
    $tmpMsi = Join-Path $env:TEMP "blender-4.2.10-windows-x64.msi"
    Write-Info "Downloading from $blenderUrl ..."
    Invoke-WebRequest -Uri $blenderUrl -OutFile $tmpMsi -UseBasicParsing
    Write-Info "Running MSI installer (silent)..."
    Start-Process msiexec.exe -ArgumentList "/i `"$tmpMsi`" /qn /norestart" -Wait
    Remove-Item $tmpMsi -Force -ErrorAction SilentlyContinue
    if (Test-Path $blenderExe) {
        Write-Ok "Blender 4.2.10 installed"
    } else {
        Write-Warn "Blender install may have completed — verify at $blenderExe"
    }
}

# ── .env setup ────────────────────────────────────────────────────────────────
function Setup-Env {
    Write-Info "Setting up .env..."
    if (-not (Test-Path $EnvFile)) {
        Copy-Item $EnvExample $EnvFile
        Write-Ok ".env created from .env.example"
    } else {
        Write-Ok ".env already exists"
    }

    $envContent = Get-Content $EnvFile -Raw

    # NGC_API_KEY
    if ($envContent -match "^NGC_API_KEY=$" -or $envContent -match "^NGC_API_KEY=`"?`"?$") {
        Write-Warn "NGC_API_KEY is not set. Get a free key at: https://ngc.nvidia.com/setup/api-key"
        $ngcKey = Read-Host "Enter NGC API key (or press Enter to skip)"
        if ($ngcKey) {
            (Get-Content $EnvFile) -replace "^NGC_API_KEY=.*", "NGC_API_KEY=$ngcKey" |
                Set-Content $EnvFile
            Write-Ok "NGC_API_KEY saved to .env"
        }
    } else {
        Write-Ok "NGC_API_KEY already set"
    }

    # ANTHROPIC_API_KEY
    if ($envContent -match "^ANTHROPIC_API_KEY=$") {
        $apiKey = Read-Host "Enter Anthropic API key (or press Enter to skip)"
        if ($apiKey) {
            (Get-Content $EnvFile) -replace "^ANTHROPIC_API_KEY=.*", "ANTHROPIC_API_KEY=$apiKey" |
                Set-Content $EnvFile
            Write-Ok "ANTHROPIC_API_KEY saved to .env"
        }
    } else {
        Write-Ok "ANTHROPIC_API_KEY already set"
    }

    # ISAACSIM_HOST — on Windows/WSL2, host.docker.internal resolves to Windows host
    Write-Warn "On Windows with Docker Desktop + WSL2, set ISAACSIM_HOST=host.docker.internal"
    Write-Info "Current ISAACSIM_HOST: $((Get-Content $EnvFile | Select-String '^ISAACSIM_HOST=').Line)"
}

# ── nvidia-container-toolkit in WSL2 ─────────────────────────────────────────
function Info-NvidiaWSL {
    Write-Info "nvidia-container-toolkit in WSL2:"
    Write-Host "  Inside your WSL2 Ubuntu distro, run:" -ForegroundColor Gray
    Write-Host "    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg" -ForegroundColor Gray
    Write-Host '    curl -fsSL "https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list" \' -ForegroundColor Gray
    Write-Host '      | sed "s#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g" \' -ForegroundColor Gray
    Write-Host '      | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list' -ForegroundColor Gray
    Write-Host "    sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit" -ForegroundColor Gray
    Write-Host "    sudo nvidia-ctk runtime configure --runtime=docker" -ForegroundColor Gray
    Write-Host "  Then restart Docker Desktop." -ForegroundColor Gray
}

# ── Pull images ────────────────────────────────────────────────────────────────
function Pull-Images {
    Write-Info "Pulling Docker images..."
    if (-not (Confirm-Step "Pull all Docker images now (large download)?")) {
        Write-Warn "Skipping image pull. Run 'docker compose pull' later."
        return
    }
    Push-Location $ProjectRoot
    try {
        & docker compose pull --ignore-pull-failures
        Write-Ok "Image pull complete"
    } catch {
        Write-Warn "Image pull had errors (expected if NGC key not set): $_"
    } finally {
        Pop-Location
    }
}

# ── Main ──────────────────────────────────────────────────────────────────────
Check-WSL2
Check-Docker
Check-NvidiaDriver
Install-Blender
Setup-Env
Info-NvidiaWSL
Pull-Images

Write-Host ""
Write-Ok "Installation steps complete!"
Write-Info "Next steps:"
Write-Host "  1. Run scripts\login-ngc.sh (in WSL2) or: docker login nvcr.io -u `$`oauthtoken" -ForegroundColor Gray
Write-Host "  2. docker compose build" -ForegroundColor Gray
Write-Host "  3. docker compose up -d" -ForegroundColor Gray
Write-Host "  4. Open http://localhost:3000" -ForegroundColor Gray
