# Available Agent Tools — Omniverse Agent Studio

The agent has access to 24 MCP tools across two servers: USD MCP (13 tools) and Blender MCP (11 tools).

## USD MCP Server (Port 8001)

**Service:** `usd-mcp` container  
**Transport:** MCP streamable-http  
**Python Package:** `usd-core==26.3`  
**Import:** `from pxr import Usd, UsdGeom, ...`

All tools take a `stage_path` parameter (absolute path to the USD file).

### Stage Management

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `create_stage` | `stage_path: str`, `up_axis: str='Y'` | `str` | Create new USD stage file. `up_axis` is 'Y' or 'Z'. |
| `open_stage` | `stage_path: str` | `dict` | Open stage, return metadata: `stage_path`, `up_axis`, `meters_per_unit`, `prim_count`. |
| `save_stage` | `stage_path: str` | `str` | Save stage to disk (persists all changes). |

### Prim Inspection

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `list_prims` | `stage_path: str` | `list[str]` | List all prim paths (depth-first traversal). |
| `get_prim_info` | `stage_path: str`, `prim_path: str` | `dict` | Get prim type, attributes, active status, children. |

### Prim Creation

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `create_xform` | `stage_path: str`, `prim_path: str` | `str` | Create Xform (transform node) prim at path. |
| `create_mesh` | `stage_path: str`, `prim_path: str`, `shape: str='cube'`, `size: float=1.0` | `str` | Create mesh: `'cube'` \| `'sphere'` \| `'plane'` \| `'cylinder'`. `size` is half-extent for cube/sphere, radius for cylinder. |

### Transform

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `set_transform` | `stage_path: str`, `prim_path: str`, `translate: list[float]?`, `rotate: list[float]?`, `scale: list[float]?` | `str` | Set translate [x,y,z], rotate [x,y,z] in degrees, scale [sx,sy,sz]. Uses XformCommonAPI. |
| `get_transform` | `stage_path: str`, `prim_path: str` | `dict` | Get current transform: translate, rotate, scale, pivot. |

### Variants

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `add_variant_set` | `stage_path: str`, `prim_path: str`, `variant_set_name: str`, `variants: list[str]` | `str` | Add variant set with named options. First variant is selected by default. |
| `set_variant_selection` | `stage_path: str`, `prim_path: str`, `variant_set_name: str`, `variant: str` | `str` | Switch active variant in a variant set. |
| `list_variants` | `stage_path: str`, `prim_path: str` | `dict` | List all variant sets on prim, variant options, and current selection. |

### References

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `add_reference` | `stage_path: str`, `prim_path: str`, `reference_path: str` | `str` | Add USD file reference to prim (creates prim if absent). Uses relative paths. |

---

## Blender MCP Server (Port 8002)

**Service:** `blender-mcp` container  
**Transport:** MCP streamable-http  
**Runtime:** Blender 4.2.10 LTS (headless) + Python 3.11  
**Bridge:** TCP socket on 9876 to Blender addon (internal only)  
**Python API:** `bpy` (Blender Python module)

No `stage_path` needed—tools operate on the live scene in memory.

### Scene Inspection

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `get_scene_info` | (none) | `dict` | Scene summary: object names, cameras, lights. |
| `get_object_info` | `name: str` | `dict` | Details on named object: type, location, rotation, scale, materials. |
| `get_viewport_screenshot` | (none) | `str` | Capture viewport as base64-encoded PNG. |

### Object Manipulation

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `create_object` | `type: str`, `name: str`, `location: list[float]?` | `dict` | Create mesh/light/camera object. `type` examples: `'MESH'`, `'LIGHT'`, `'CAMERA'`. Location is [x,y,z]. |
| `delete_object` | `name: str` | `str` | Remove object from scene. |
| `set_object_transform` | `name: str`, `location: list[float]?`, `rotation_euler: list[float]?`, `scale: list[float]?` | `dict` | Set location [x,y,z], rotation [x,y,z] in radians (Euler XYZ), scale [sx,sy,sz]. |

### Materials

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `assign_material` | `object_name: str`, `material_name: str` | `str` | Create or assign material by name. |

### Code Execution

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `execute_blender_code` | `code: str` | `str` | Execute arbitrary Python code in Blender context. Returns stdout/result. **Use with caution.** |

### USD Round-Trip

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `export_usd` | `filepath: str`, `selected_objects_only: bool=False`, `export_animation: bool=False`, `export_materials: bool=True` | `str` | Export scene (or selection) to USD. Filepath is absolute path. |
| `import_usd` | `filepath: str` | `str` | Import USD file into Blender scene. |

### Rendering

| Tool | Input | Output | Purpose |
|------|-------|--------|---------|
| `render_image` | `filepath: str`, `frame: int=1` | `str` | Render single frame using Blender's render engine. Output path returned. |

---

## Agent Tool-Use Loop

The agent (Claude) receives all 24 tools and decides which to call based on user intent.

**Max turns:** 20 (prevents infinite loops)  
**LLM:** Anthropic Claude (model specified in env or defaults to `claude-sonnet-4-6`)  
**Fallback:** OpenAI GPT-4 if Anthropic fails

### Tool-Use Flow

1. User sends message in web chat
2. Agent receives all tool specs (names, descriptions, input schemas)
3. LLM processes message + tools → decides which tool(s) to call
4. Agent executes tool(s) via MCP clients
5. LLM receives tool result → decides next action (more tools or final response)
6. Browser receives SSE stream: `tool_call` → `tool_result` → `text` → `done`

### System Prompt (Agent Context)

The agent is instructed to:
- Use USD MCP for stage creation, prim manipulation, USD-specific operations
- Use Blender MCP for scene building, rendering, USD export/import
- Save stages after modifications
- Refresh the scene graph in the browser after changes
- Handle errors gracefully and suggest alternatives

---

## Tool Access Patterns

### From Web Chat (Browser)

User types natural language → Claude agent → MCP tools → live updates on screen

```
User: "Create a red cube at (1, 2, 3)"
↓
Agent calls:
  1. create_mesh(stage_path, '/World/RedCube', 'cube', 1.0)
  2. set_transform(stage_path, '/World/RedCube', [1,2,3])
  3. assign_material (Blender) OR create material in USD
↓
Browser scene graph updates, Isaac Sim viewer shows cube
```

### From Agent API (curl)

```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Create a sphere at the origin"}'
```

### Direct MCP Calls (Advanced)

```bash
# USD MCP direct call
curl -X POST http://localhost:8001/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"create_mesh","params":{"stage_path":"/workspace/stages/default.usda","prim_path":"/World/Sphere","shape":"sphere"}}'

# Blender MCP direct call
curl -X POST http://localhost:8002/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"get_scene_info","params":{}}'
```

---

## References

- OpenUSD API: https://openusd.org/dev/api/
- Blender Python API: https://docs.blender.org/api/current/
- MCP Protocol: https://github.com/modelcontextprotocol/python-sdk
