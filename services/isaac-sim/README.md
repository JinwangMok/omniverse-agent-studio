# services/isaac-sim

Isaac Sim 6.0 WebRTC streaming service for omniverse-agent-studio.

## Contents

| File | Purpose |
|---|---|
| `Dockerfile` | Extends the NGC isaac-sim image; bundles `omni.studio.agent` extension and launch wrapper |
| `runheadless.webrtc.sh` | Wrapper around `runheadless.sh` that passes WebRTC CLI flags from env vars |
| `healthcheck.sh` | TCP probe against the WebRTC signaling port |
| `compose.fragment.yml` | Compose override that builds the custom image instead of pulling vanilla NGC |
| `kit-app/omni.studio.agent/extension.toml` | Kit extension manifest |
| `kit-app/omni.studio.agent/__init__.py` | Extension entry point — opens `DEFAULT_STAGE` at startup |

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `ISAAC_SIM_IMAGE` | `nvcr.io/nvidia/isaac-sim:6.0.0-dev2` | Base NGC image tag |
| `ISAACSIM_HOST` | `127.0.0.1` | Public IP passed to WebRTC signaling |
| `ISAACSIM_SIGNAL_PORT` | `49100` | TCP signaling port |
| `ISAACSIM_STREAM_PORT` | `47998` | UDP media port |
| `DEFAULT_STAGE` | `/workspace/stages/default.usda` | USD stage opened on startup |

## Requirements

- Linux x86_64, NVIDIA driver 580.65.06+
- GPU with NVENC (RTX 30xx minimum; RTX 4080/16 GB officially recommended for Isaac Sim 6.0)
- NGC API key (`docker login nvcr.io`)
- `network_mode: host` — required so the WebRTC UDP socket binds to a real interface

## Quick start

```bash
# From project root
cp .env.example .env
# Edit ISAACSIM_HOST to your machine's LAN IP
docker compose up isaac-sim
```

Browser WebRTC viewer (built into the container): `http://<ISAACSIM_HOST>:8210`

## Using the compose fragment (custom build)

```bash
docker compose -f docker-compose.yml -f services/isaac-sim/compose.fragment.yml up isaac-sim
```

## Notes

- Only one WebRTC client can connect at a time (NVIDIA SDK constraint).
- The `omni.studio.agent` extension loads `DEFAULT_STAGE` after Kit finishes initializing.
  Pass a different path via `DEFAULT_STAGE` env var or the `--/app/defaultScene` CLI flag.
