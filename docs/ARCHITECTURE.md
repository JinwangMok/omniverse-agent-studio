# Architecture — Omniverse Agent Studio

**Omniverse Agent Studio** is a web-based agentic AI editor for Isaac Sim with real-time WebRTC streaming, OpenUSD editing via MCP servers, and Blender round-trip integration.

## High-Level Design

```
Browser (Next.js 15)
  ├── SimViewer (React)  ←──────── WebRTC ─────────→  Isaac Sim 6.0.0
  │                                (ports 49100/TCP, 47998/UDP)
  │
  ├── ChatPanel (React)  ←──────── SSE/HTTP ──────→  Agent Service (FastAPI, port 8080)
  │                                                     │
  ├── SceneGraphPanel (React)  ←─────────────────┘     ├→ USD MCP (port 8001)
  │                                                     │   └ usd-core 26.3
  └─ Shared /stages volume                             │
                                                       └→ Blender MCP (port 8002)
                                                           └ Blender 4.2.10 + addon
```

## Services

### 1. Isaac Sim (Linux container only)

**Image:** `nvcr.io/nvidia/isaac-sim:6.0.0-dev2`

**Mode:** Headless with WebRTC streaming enabled via `omni.services.livestream.webrtc` extension.

**Networking:** Host networking (required for UDP media streaming).

**Extension:** Custom Kit extension `omni.studio.agent` loads `DEFAULT_STAGE` environment variable at startup.

**Ports:**
- **49100/TCP:** WebRTC signaling (custom NVIDIA protocol)
- **47998/UDP:** Media stream (H.264 + Opus audio)
- **8210/TCP:** Optional web viewer (debug only)

### 2. USD MCP Server (Python)

**Port:** 8001  
**Transport:** MCP streamable-http (`/mcp` endpoint)  
**Python:** 3.11+, `usd-core==26.3`

**13 Tools:**
| Tool | Purpose |
|------|---------|
| `create_stage` | Create new USD stage file |
| `open_stage` | Open existing stage, return metadata |
| `save_stage` | Save stage to disk |
| `list_prims` | List all prim paths in stage |
| `get_prim_info` | Get prim type, attributes, children |
| `create_xform` | Create transform (Xform) prim |
| `create_mesh` | Create mesh (cube/sphere/plane/cylinder) |
| `set_transform` | Set translate/rotate/scale |
| `get_transform` | Get current transform |
| `add_variant_set` | Add variant set to prim |
| `set_variant_selection` | Switch active variant |
| `list_variants` | List all variant sets |
| `add_reference` | Add USD file reference |

**Shared Volume:** `/workspace/stages` (rw) — co-edited by Isaac Sim and Blender.

### 3. Blender MCP Server (Python + Blender 4.2 addon)

**Port:** 8002  
**Transport:** MCP streamable-http (`/mcp` endpoint)  
**Bridge:** TCP socket on 9876 (internal, Blender addon ↔ MCP server)  
**Blender:** 4.2.10 LTS, headless via subprocess launcher

**11 Tools:**
| Tool | Purpose |
|------|---------|
| `get_scene_info` | Scene summary (objects, lights, cameras) |
| `get_object_info` | Details on named object |
| `execute_blender_code` | Run arbitrary `bpy` Python code |
| `get_viewport_screenshot` | Capture viewport as base64 PNG |
| `create_object` | Create mesh/light/camera |
| `delete_object` | Remove object |
| `set_object_transform` | Set location/rotation/scale |
| `assign_material` | Create/assign material |
| `export_usd` | Export to USD file |
| `import_usd` | Import USD file |
| `render_image` | Render single frame |

**Addon:** Background thread TCP server polling `bpy.app.timers` on main thread (required for thread safety).

**Shared Volume:** `/workspace/stages` (rw)

### 4. Agent Service (FastAPI + Claude)

**Port:** 8080  
**Runtime:** Python 3.11+, `fastapi`, `anthropic` SDK  
**Tool-use loop:** Multi-turn, max 20 turns per request

**Endpoints:**
- `GET /health` — service status + MCP server URLs
- `GET /tools` — list all available MCP tools
- `POST /chat` — SSE stream (request: `{message, history?}`)
  - Streams: `{type: "text"|"tool_call"|"tool_result"|"done", data: ...}`
- `GET /events` — SSE heartbeat + Isaac Sim events
- `POST /isaac/event` — ingress for Isaac Sim custom events from browser

**MCP Clients:** HTTP clients to USD MCP (8001) and Blender MCP (8002).

**System Prompt:** Explains available tools, shared volume convention (`/workspace/stages/*.usda`), and Isaac Sim event routing.

### 5. Web Frontend (Next.js 15)

**Port:** 3000  
**Framework:** Next.js 15 App Router, React 19, TypeScript, Tailwind v4  
**WebRTC Client:** `@nvidia/omniverse-webrtc-streaming-library` (from NVIDIA edge registry)

**Components:**
- **SimViewer:** Video element + overlay (connection state). Exposes `sendEvent()` ref.
- **ChatPanel:** Input + SSE message stream from agent. POSTs to `/chat`.
- **SceneGraphPanel:** Tree of prims fetched via `GET /api/scene-graph`, auto-refreshes every 5 s.

**Proxy Routes:**
- `POST /api/chat` → `${AGENT_URL}/chat`
- `GET /api/scene-graph` → `${AGENT_URL}/scene-graph`

## Shared Data Flow

1. **USD File on Disk:** `./stages/default.usda` (mounted into Isaac Sim, USD MCP, Blender, Agent)
2. **Agent Chat:** Browser sends message → Agent processes → LLM + tool-use → replies
3. **Stage Editing:** LLM calls USD MCP tools → stage saved → browser polls scene graph
4. **Isaac Sim Commands:** Agent can emit custom events → browser via SSE → Isaac Sim via AppStreamer
5. **Blender Round-Trip:** LLM calls `export_usd()` → file appears in `/stages` → reload in Isaac Sim

## Environment Variables

| Name | Default | Purpose |
|------|---------|---------|
| `ISAAC_SIM_IMAGE` | `nvcr.io/nvidia/isaac-sim:6.0.0-dev2` | NGC image tag |
| `ISAACSIM_HOST` | `127.0.0.1` | Public IP for WebRTC binding |
| `ISAACSIM_SIGNAL_PORT` | `49100` | TCP signaling port |
| `ISAACSIM_STREAM_PORT` | `47998` | UDP media port |
| `NGC_API_KEY` | (required) | NVIDIA NGC authentication |
| `ANTHROPIC_API_KEY` | (required) | Claude API key |
| `OPENAI_API_KEY` | (optional) | OpenAI fallback LLM |
| `USD_MCP_PORT` | `8001` | USD MCP service port |
| `BLENDER_MCP_PORT` | `8002` | Blender MCP service port |
| `AGENT_PORT` | `8080` | Agent service port |
| `WEB_PORT` | `3000` | Web frontend port |
| `DEFAULT_STAGE` | `/workspace/stages/default.usda` | Initial USD stage |

## Known Limitations

- **Isaac Sim:** Linux x86_64 only, requires NVIDIA driver 580.65.06+, GPU with NVENC (RTX 30xx minimum, RTX 4080/16GB officially recommended). A100/H100 not supported (no NVENC).
- **WebRTC:** One concurrent client only (NVIDIA SDK constraint).
- **Blender ↔ Isaac Sim USD:** Collision meshes, materials, and armatures may degrade on round-trip. See `TROUBLESHOOTING.md`.
- **MCP HTTP:** Stateless per request; large stages may be slow (no live caching across requests).

## References

- Isaac Sim documentation: https://docs.isaacsim.omniverse.nvidia.com/latest/
- WebRTC extension: https://docs.omniverse.nvidia.com/extensions/latest/ext_livestream/webrtc.html
- OpenUSD: https://openusd.org/
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Blender 4.2 LTS: https://www.blender.org/download/lts/4-2/
