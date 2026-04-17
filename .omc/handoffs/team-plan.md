## Handoff: team-plan → team-exec

- **Project**: `omniverse-agent-studio` — web-based Agentic AI editor for Isaac Sim with OpenUSD + Blender round-tripping.

### Decided

**Top-level architecture** (all services orchestrated via `docker-compose.yml`):

```
Browser (Next.js 15)
  ├── <SimViewer/>   ── WebRTC ──▶ Isaac Sim Kit (runheadless.sh --livestream)
  │                                 ports: 49100/tcp signal, 47998/udp media
  └── <ChatPanel/>   ── SSE/HTTP ─▶ Agent service (FastAPI, port 8080)
                                     │
                                     ├── MCP HTTP client ─▶ usd-mcp     (:8001)
                                     ├── MCP HTTP client ─▶ blender-mcp (:8002)
                                     └── WebSocket ─▶ Isaac Sim custom events (AppStreamer.sendMessage)
```

**Shared volume**: `./stages/` mounted into all containers so USD files are co-edited by Isaac Sim, Blender, and the USD MCP server.

**Tech stack decisions**:
- Isaac Sim container: `nvcr.io/nvidia/isaac-sim:6.0.0-dev2` (from Isaac Sim 6.0 — WebRTC streaming restored after being absent in 5.0).
- Browser WebRTC client: `@nvidia/omniverse-webrtc-streaming-library` from NVIDIA edge registry.
- USD MCP: `usd-core==26.3` + `mcp` Python SDK with `FastMCP(stateless_http=True)` + `transport="streamable-http"`.
- Blender MCP: adapt **ahujasid/blender-mcp** socket-bridge pattern (Blender addon + TCP port 9876 + MCP server layer) + Blender 4.2.10 LTS headless.
- Agent runtime: FastAPI + `anthropic` SDK (Claude tool-use loop), fallback OpenAI. MCP clients via `mcp` Python SDK `streamablehttp_client`.
- Frontend: Next.js 15 App Router, React 19, Tailwind v4.

**Ports (all configurable via `.env`)**:
| Service | Port | Note |
|---|---|---|
| Next.js web | 3000 | |
| Agent API | 8080 | |
| USD MCP | 8001 | streamable-http |
| Blender MCP | 8002 | streamable-http (wraps 9876 TCP bridge) |
| Isaac Sim signaling | 49100 | TCP — host networking required |
| Isaac Sim media | 47998 | UDP — host networking required |
| Isaac Sim web viewer | 8210 | optional debug |

### Rejected

- **Isaac Sim 5.0**: no WebRTC streaming at launch — use 6.0.
- **SSE-only MCP transport**: deprecated in MCP 1.8+; we use streamable-http.
- **Running Blender in same container as MCP server**: separates Blender install from the Python service; instead we co-locate and use `subprocess` + `bpy.app.timers` socket bridge.
- **A100/H100 GPU instances**: no NVENC → WebRTC silently fails. Require RTX 30xx+ (8GB min per user spec; NVIDIA officially recommends 16GB for Isaac 6).
- **Windows-native Isaac Sim containers**: not supported; Windows users run Isaac Sim via WSL2 + Docker Desktop or install natively.
- **Full Omniverse Nucleus LiveSync**: requires paid/heavy infra; we use file-based USD sharing on a shared volume and per-save change notifications.

### Risks

- **GPU floor conflict**: user said "min 8GB", but Isaac Sim 6 officially requires RTX 4080/16GB. We document both: 8GB may work on Isaac Sim 4.5 fallback path, 16GB recommended. Add an `ISAAC_SIM_VERSION` env var defaulting to `6.0.0-dev2`.
- **NGC auth**: pulling `nvcr.io/nvidia/isaac-sim` requires NGC API key. Install script must prompt for it.
- **Blender ↔ Isaac Sim USD fidelity**: collision meshes, materials, armatures drift on round-trip. Document known gotchas.
- **Windows install**: complex (WSL2 + nvidia-container-toolkit-in-WSL + Docker Desktop). Provide PowerShell installer with clear checkpoints.

### Files to be produced

Root: `README.md`, `docker-compose.yml`, `.env.example`, `Makefile`, `.gitignore`, `LICENSE`
`services/isaac-sim/`: `Dockerfile`, `compose.fragment.yml`, `runheadless.webrtc.sh`, `kit-app/` (custom Kit extension loading a default stage)
`services/usd-mcp/`: `Dockerfile`, `pyproject.toml`, `src/usd_mcp/server.py` (FastMCP with 10+ tools), `tests/`
`services/blender-mcp/`: `Dockerfile`, `pyproject.toml`, `src/blender_mcp/server.py`, `src/blender_mcp/addon.py` (Blender TCP bridge addon), `tests/`
`services/agent/`: `Dockerfile`, `pyproject.toml`, `src/agent/main.py` (FastAPI + tool-use loop), `src/agent/mcp_clients.py`, `tests/`
`web/`: `package.json`, `.npmrc`, `next.config.mjs`, `app/`, `components/SimViewer.tsx`, `components/ChatPanel.tsx`, `components/SceneGraphPanel.tsx`, `lib/api.ts`
`scripts/`: `install-linux.sh`, `install-windows.ps1`, `preflight-check.sh`, `login-ngc.sh`
`docs/`: `ARCHITECTURE.md`, `INSTALL.md`, `USAGE.md`, `AGENT-TOOLS.md`, `TROUBLESHOOTING.md`
`stages/`: `default.usda` (example stage with a ground plane and one xform)

### Remaining for team-exec

8 parallel workers, one per task. Dependencies:
1. infra (root scaffolding) — no blockers
2. isaac-sim — blocked by 1
3. web frontend — blocked by 1
4. usd-mcp — blocked by 1
5. blender-mcp — blocked by 1
6. agent orchestrator — blocked by 4, 5
7. install scripts — blocked by 1
8. docs — blocked by 2,3,4,5,6,7
