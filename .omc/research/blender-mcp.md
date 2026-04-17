# Blender MCP & CLI Research
**Date**: 2026-04-17  
**Target**: Blender 4.2 LTS+, Linux + Windows, agentic AI control via MCP and CLI

---

## 1. Existing Blender MCP Servers

### ahujasid/blender-mcp (dominant, most-starred)
- **Repo**: https://github.com/ahujasid/blender-mcp
- **PyPI**: `uvx blender-mcp` (installable via uv)
- **License**: No explicit license declared (third-party, not made by Blender Foundation)
- **Stars**: Most-starred Blender MCP as of 2025-2026

**Install**:
1. Download `addon.py` from repo → Blender > Edit > Preferences > Add-ons > Install
2. Enable addon, click "Connect to Claude" in Blender sidebar
3. Configure MCP client (Claude Desktop / Cursor / VS Code):
```json
{
  "mcpServers": {
    "blender": { "command": "uvx", "args": ["blender-mcp"] }
  }
}
```

**MCP Tools exposed**:
| Tool | Description |
|------|-------------|
| `get_scene_info` | List objects, materials, cameras, lights |
| `get_object_info` | Details on a specific object |
| `execute_blender_code` | Run arbitrary Python via `bpy` (powerful but dangerous) |
| `get_viewport_screenshot` | Capture viewport as base64 image |
| `search_polyhaven_assets` | Search PolyHaven |
| `download_polyhaven_asset` | Download model/HDRI from PolyHaven |
| `get_polyhaven_status` | PolyHaven integration status |
| `search_sketchfab_models` | Search Sketchfab |
| `download_sketchfab_model` | Download Sketchfab model |
| `generate_hyper3d_model` | AI 3D model generation |
| `check_hyper3d_status` | Check Hyper3D job status |
| `generate_hunyuan3d_model` | Hunyuan3D model generation |
| `check_hunyuan3d_status` | Check Hunyuan3D job status |

**Note**: No native USD export tool. Use `execute_blender_code` to call `bpy.ops.wm.usd_export()` directly.

---

### poly-mcp/Blender-MCP-Server (51 tools, REST-based)
- **Repo**: https://github.com/poly-mcp/Blender-MCP-Server
- **License**: MIT
- **Port**: 8000 (REST API at `/mcp/list_tools`, `/mcp/invoke/{tool_name}`, `/docs`)
- **Architecture**: FastAPI/Uvicorn inside Blender, thread-safe queue
- **Categories**: Object ops, transforms, materials, modeling, animation, camera/lighting, rendering, physics, geometry nodes, file ops, scene mgmt, batch ops
- **Install**: Install `blender_mcp.py` as addon → N-panel > MCP Server tab > Start Server

---

### djeada/blender-mcp-server (22 tools, 6 namespaces)
- **Repo**: https://github.com/djeada/blender-mcp-server
- **License**: check repo
- **Namespaces**: create objects, assign materials, render images, export scenes, and more

---

### Official Blender Foundation MCP (documentation-focused)
- **URL**: https://www.blender.org/lab/mcp-server/
- **Purpose**: Natural language interface to Blender Python API *documentation* — not a scene control server. Different use case.

---

## 2. Architecture Pattern

### Dominant pattern: Blender Addon TCP Socket Bridge

```
AI Agent (Claude/LLM)
    ↕ MCP stdio/JSON-RPC
MCP Server Process (uvx blender-mcp)
    ↕ TCP socket localhost:9876, JSON messages
Blender Addon (addon.py running inside Blender)
    ↕ bpy API
Blender Main Thread
```

**How the addon works**:
- Addon starts a TCP server on a **background thread** (default `localhost:9876`)
- Incoming JSON commands are queued
- `bpy.app.timers.register()` polls the queue on Blender's **main thread** (required — bpy is not thread-safe)
- Commands execute via `bpy`, results returned as JSON

**Protocol**: Length-prefixed JSON over TCP (`SO_KEEPALIVE` for stale detection). Each message: 4-byte big-endian length header + UTF-8 JSON payload.

**Why not `blender --background`?**  
The socket-bridge approach keeps Blender's full state in memory across multiple commands. The `--background` approach is stateless per invocation: each call spins up a new Blender process, loads the file, runs the script, exits. This is:
- **Slower** (3-10s startup per command)
- **Stateless** (no live viewport, no incremental scene building)
- **Simpler** for one-shot tasks (batch export, render, file conversion)

**Recommendation**: Use socket bridge (ahujasid pattern) for interactive agent control. Use `--background --python` for batch jobs (USD export runs, renders).

---

## 3. Blender USD Export

### Operator Signature (Blender 4.0+)
USD export became stable in Blender 2.82 (2020) but substantially improved in 3.x-4.x. Blender 4.2 LTS has production-quality USD IO.

```python
import bpy

# Blender 4.0+ (no context_override needed — use temp_override for modal ops)
bpy.ops.wm.usd_export(
    filepath='/path/to/output.usda',          # str, required
    export_animation=False,                    # bool
    selected_objects_only=False,               # bool
    export_curves=False,                       # bool
    root_prim_path='/asset',                   # str, root USD prim
    export_materials=True,                     # bool
    generate_preview_surface=True,             # bool (USD Preview Surface)
    export_textures=True,                      # bool
    overwrite_textures=False,                  # bool
    relative_paths=True,                       # bool
    export_hair=False,                         # bool
    export_lights=True,                        # bool
    export_cameras=True,                       # bool
    export_meshes=True,                        # bool
    export_normals=True,                       # bool
    export_uvmaps=True,                        # bool
    export_vertex_colors=True,                 # bool
    export_armatures=True,                     # bool
    only_deform_bones=False,                   # bool
    export_shapekeys=True,                     # bool
    use_instancing=False,                      # bool
)
```

Full param list via Blender Python console: `help(bpy.ops.wm.usd_export)`

### Isaac Sim Round-Trip Gotchas

1. **Collision meshes do not transfer**: Physics Rigid Body → Collision shape set in Blender does NOT write `UsdPhysics.CollisionAPI` to USD. Must add colliders in Isaac Sim/Lab after import, then bake back.
2. **Scale drift**: Re-exporting from Isaac Sim after adding a collider can produce ~350x scale error. Always verify `metersPerUnit` metadata.
3. **Armature/joints broken**: Blender skeleton joints do not map to UsdSkel joints correctly for Isaac Sim's articulation system. Use URDF as intermediate for articulated robots.
4. **Materials degrade**: USD Preview Surface materials lose PBR fidelity in Isaac Sim's Omniverse renderer. Re-assign OmniPBR materials inside Isaac Sim.
5. **Animation export**: Animation keyframes export correctly but may not play in Isaac Sim without manual time-sample mapping.
6. **Workflow**: Blender → export `.usda` → import into Isaac Sim → add physics/collision in Isaac Sim → export back as `.usd` → use in Isaac Lab via `UsdAssetConverter`.

**Source**: NVIDIA Isaac Lab docs + NVIDIA Developer Forum threads (2024-2025)

---

## 4. Blender CLI (Headless)

### Basic Pattern
```bash
blender --background --python /path/to/script.py -- arg1 arg2
```
Or for one-liners (short scripts):
```bash
blender --background --python-expr "import bpy; bpy.ops.wm.usd_export(filepath='/tmp/out.usda')"
```

### Argparse After `--`
```python
import sys, argparse

# Everything after '--' is user args; everything before is Blender's
argv = sys.argv
if '--' in argv:
    argv = argv[argv.index('--') + 1:]
else:
    argv = []

parser = argparse.ArgumentParser()
parser.add_argument('--output', required=True)
args = parser.parse_args(argv)
```

### Common Pitfalls

| Pitfall | Fix |
|---------|-----|
| Addons not loading in `--background` | Pass `--addons addon_name` flag OR set `BLENDER_USER_SCRIPTS` env var to scripts dir |
| `bpy.context` is restricted in background | Use `bpy.context.temp_override()` for operators that need context |
| Display server required for some ops | Set `DISPLAY=:0` (Xvfb) or use `--background` which skips display init |
| GPU not detected in Docker | Nvidia driver must be mounted; dummy display plug for DRM |
| `sys.argv` includes Blender's own args | Always slice at `--` boundary as shown above |
| Script exits before ops complete | Blender exits when script returns; ensure all ops are synchronous |

### Headless Server Recommendation
```bash
# No display needed for --background mode
blender --background scene.blend --python export.py -- --output /out/scene.usda
```
For rendering (Cycles), add `--render-anim` or call `bpy.ops.render.render()` in script.

---

## 5. Installation (Docker / Ubuntu 22.04)

### Official Download URLs (Blender 4.2 LTS)
- **LTS page**: https://www.blender.org/download/lts/4-2/
- **Direct index**: https://download.blender.org/release/Blender4.2/
- **Latest patch** (as of May 2025): `4.2.10`

```
Linux x64 tarball:
https://download.blender.org/release/Blender4.2/blender-4.2.10-linux-x64.tar.xz

Windows x64 MSI:
https://download.blender.org/release/Blender4.2/blender-4.2.10-windows-x64.msi

Windows x64 ZIP (portable, no install):
https://download.blender.org/release/Blender4.2/blender-4.2.10-windows-x64.zip
```

Note: Check https://download.blender.org/release/Blender4.2/ for the actual latest patch (4.2 LTS is supported until July 2026).

### Dockerfile Snippet (Ubuntu 22.04, headless)
```dockerfile
FROM ubuntu:22.04

RUN apt-get update && apt-get install -y \
    wget xz-utils libxi6 libxxf86vm1 libxfixes3 libxrender1 \
    libgl1-mesa-glx libglu1-mesa libsm6 libxext6 \
    && rm -rf /var/lib/apt/lists/*

ENV BLENDER_VERSION=4.2.10
RUN wget -q https://download.blender.org/release/Blender4.2/blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && tar -xf blender-${BLENDER_VERSION}-linux-x64.tar.xz -C /opt/ \
    && rm blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && ln -s /opt/blender-${BLENDER_VERSION}-linux-x64/blender /usr/local/bin/blender

# Verify headless works
RUN blender --background --python-expr "import bpy; print('Blender OK')"
```

### Key Notes
- `--background` does NOT require a display server (X11/Wayland) — this is the preferred headless mode
- The tarball is self-contained; no system-level install needed
- GPU rendering (Cycles CUDA/OptiX) requires NVIDIA drivers mounted into container
- Blender 4.5 LTS is also available (newer LTS) at https://www.blender.org/download/lts/4-5/

---

## Sources
- https://github.com/ahujasid/blender-mcp
- https://github.com/poly-mcp/Blender-MCP-Server
- https://github.com/djeada/blender-mcp-server
- https://deepwiki.com/ahujasid/blender-mcp
- https://www.blender.org/download/lts/4-2/
- https://download.blender.org/release/Blender4.2/
- https://prism-pipeline.com/docs/latest/development/examplePlugins/BlenderUsdExporter/
- https://docs.blender.org/api/current/bpy.ops.wm.html
- https://forums.developer.nvidia.com/t/issues-with-usd-export-from-blender-to-isaac-sim/303343
- https://github.com/isaac-sim/IsaacLab/discussions/5114
- https://renderday.com/blog/mastering-the-blender-cli
- https://b3d.interplanety.org/en/how-to-pass-command-line-arguments-to-a-blender-python-script-or-add-on/
