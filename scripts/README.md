# scripts/

Helper scripts for installing, configuring, and bootstrapping Omniverse Agent Studio.

| Script | Platform | Purpose |
|--------|----------|---------|
| `preflight-check.sh` | Linux | Validate system requirements before starting services |
| `install-linux.sh` | Linux | Install Docker, nvidia-container-toolkit, set up `.env` |
| `install-windows.ps1` | Windows | Install prerequisites, configure WSL2 + Docker Desktop |
| `login-ngc.sh` | Linux/WSL2 | Authenticate with NVIDIA NGC to pull Isaac Sim image |
| `bootstrap-dev.sh` | Linux | Set up Python venvs, Node modules, and git hooks for local dev |

## Quick start (Linux)

```bash
# 1. Install prerequisites
bash scripts/install-linux.sh

# 2. Log in to NGC (required to pull Isaac Sim)
bash scripts/login-ngc.sh

# 3. Verify system requirements
bash scripts/preflight-check.sh

# 4. (Optional) Set up local dev environment
bash scripts/bootstrap-dev.sh

# 5. Build and start
make build && make up
```

## Quick start (Windows)

Run in PowerShell **as Administrator**:

```powershell
Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
.\scripts\install-windows.ps1
```

Then inside your WSL2 Ubuntu distro:

```bash
bash scripts/login-ngc.sh
make build && make up
```

## Preflight check colors

| Color | Meaning |
|-------|---------|
| `[PASS]` green | Requirement met |
| `[WARN]` yellow | Optional or degraded — services may still work |
| `[FAIL]` red | Blocking — must be resolved before starting |

## NGC API key

A free NGC API key is required to pull the Isaac Sim container image.

1. Sign up at <https://ngc.nvidia.com>
2. Go to **Setup → API Key → Generate API Key**
3. Set `NGC_API_KEY=<your-key>` in `.env`, or run `bash scripts/login-ngc.sh`

## GPU requirements

Isaac Sim 6.0 officially requires **RTX 4080 / 16 GB VRAM** and NVIDIA driver **>= 580.65.06** (Linux) / **580.88** (Windows). GPUs without RT Cores (A100, H100) are not supported because WebRTC streaming requires NVENC.

RTX 30xx series with 8 GB VRAM may work using the Isaac Sim 4.5 fallback path — set `ISAAC_SIM_IMAGE=nvcr.io/nvidia/isaac-sim:4.5.0` in `.env`.
