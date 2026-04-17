# Usage Guide — Omniverse Agent Studio

## Quick Start

```bash
cd omniverse-agent-studio
docker compose up
```

Then open http://localhost:3000 in your browser.

## Web Interface

### 3-Column Layout

**Left:** Scene Graph Panel
- Tree view of USD prims in the current stage
- Auto-refreshes every 5 seconds
- Click a prim to highlight it in the Isaac Sim viewer

**Center:** Isaac Sim SimViewer
- Live H.264 video stream from Isaac Sim
- Overlays connection state (connecting / connected / disconnected)
- Responds to camera focus commands from the agent

**Right:** Chat Panel
- Text input box for messages
- Streaming responses from the Claude agent
- Displays tool calls and tool results in real-time
- Sends USD/Blender commands via MCP

## Chat Commands (Natural Language)

The agent understands requests like:

```
"Create a cube named Robot at position (0, 1, 0)"
→ Calls: create_mesh(shape='cube'), set_transform(...)

"List all objects in the scene"
→ Calls: list_prims()

"Export the current scene to Blender USD"
→ Calls: export_usd(filepath)

"Render the viewport and show me a screenshot"
→ Calls: get_viewport_screenshot()

"Add a variant set called 'materials' with options wood and plastic to /World/Robot"
→ Calls: add_variant_set()

"Focus the camera on /World/Ground"
→ Emits Isaac Sim custom event via Agent → Browser → SimViewer
```

No special syntax needed—just ask in natural language.

## Common Workflows

### Workflow 1: Create a Simple Scene in Isaac Sim

1. **Chat:** "Create a ground plane and a cube on top of it"
   - Agent calls `create_mesh(shape='plane')` → `/World/Ground`
   - Agent calls `create_mesh(shape='cube')` → `/World/Cube`
   - Agent calls `set_transform(...)`
   - Stage saved; Scene Graph refreshes

2. **Observe:** Scene Graph shows `/World/Ground` and `/World/Cube`
3. **Isaac Sim Viewer:** Shows the new objects live

### Workflow 2: Round-Trip Blender Editing

1. **Chat:** "Export the current stage to /workspace/stages/scene_v2.usda for Blender"
   - Agent calls `export_usd(filepath='/workspace/stages/scene_v2.usda')`

2. **External:** In Blender, open `scene_v2.usda`, add materials, armatures, etc.

3. **Chat:** "Import the latest Blender version from /workspace/stages/scene_v2.usda"
   - Agent calls `import_usd(filepath='/workspace/stages/scene_v2.usda')`
   - Isaac Sim viewer updates

### Workflow 3: Material Variants

1. **Chat:** "Add a material variant set to /World/Robot with options 'metal' and 'plastic'"
   - Agent calls `add_variant_set(variant_set_name='material', variants=['metal','plastic'])`

2. **Chat:** "Switch /World/Robot to the metal variant"
   - Agent calls `set_variant_selection(variant_set_name='material', variant='metal')`

3. **Isaac Sim Viewer:** Live material update

### Workflow 4: Programmatic Scene Building

1. **Chat:** "Build a 3x3 grid of spheres spaced 2 units apart at Y=0"
   - Agent loops: `create_mesh(shape='sphere')` + `set_transform(translate=[x,y,z])`
   - Saves after each prim
   - Scene Graph shows all 9 spheres

## MCP Server Tools

### USD MCP (Port 8001)

All tools operate on a `stage_path` (absolute path to .usda/.usdc file).

| Tool | Example |
|------|---------|
| `create_stage(stage_path)` | `create_stage('/workspace/stages/new_scene.usda')` |
| `open_stage(stage_path)` | `open_stage('/workspace/stages/default.usda')` |
| `save_stage(stage_path)` | `save_stage('/workspace/stages/default.usda')` |
| `list_prims(stage_path)` | `list_prims('/workspace/stages/default.usda')` |
| `get_prim_info(stage_path, prim_path)` | `get_prim_info('...', '/World/Robot')` |
| `create_xform(stage_path, prim_path)` | `create_xform('...', '/World/Robot')` |
| `create_mesh(stage_path, prim_path, shape, size)` | `create_mesh('...', '/World/Cube', 'cube', 1.0)` |
| `set_transform(stage_path, prim_path, translate, rotate, scale)` | `set_transform('...', '/World/Robot', [1,2,3], [0,0,45], [1,1,1])` |
| `get_transform(stage_path, prim_path)` | `get_transform('...', '/World/Robot')` |
| `add_variant_set(stage_path, prim_path, variant_set_name, variants)` | `add_variant_set('...', '/World/Robot', 'material', ['metal','plastic'])` |
| `set_variant_selection(stage_path, prim_path, variant_set_name, variant)` | `set_variant_selection('...', '/World/Robot', 'material', 'metal')` |
| `list_variants(stage_path, prim_path)` | `list_variants('...', '/World/Robot')` |
| `add_reference(stage_path, prim_path, reference_path)` | `add_reference('...', '/World/RobotAsset', './robot.usda')` |

### Blender MCP (Port 8002)

Operates on the live Blender scene (no file path needed).

| Tool | Example |
|------|---------|
| `get_scene_info()` | Returns objects, lights, cameras in scene |
| `get_object_info(name)` | `get_object_info('Cube')` |
| `execute_blender_code(code)` | `execute_blender_code('import bpy; print(bpy.context.scene.name)')` |
| `get_viewport_screenshot()` | Returns PNG as base64 |
| `create_object(type, name, location)` | `create_object('MESH', 'Cube.001', [1,2,3])` |
| `delete_object(name)` | `delete_object('Cube')` |
| `set_object_transform(name, location, rotation_euler, scale)` | `set_object_transform('Cube', [1,2,3], [0,0,0.785], [1,1,1])` |
| `assign_material(object_name, material_name)` | `assign_material('Cube', 'Gold')` |
| `export_usd(filepath, selected_objects_only, export_animation, export_materials)` | `export_usd('/workspace/stages/export.usda', False, False, True)` |
| `import_usd(filepath)` | `import_usd('/workspace/stages/scene.usda')` |
| `render_image(filepath, frame)` | `render_image('/tmp/render.png', 1)` |

## Agent REST API

### POST /chat

Request:
```json
{
  "message": "Create a sphere",
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

Response (SSE stream):
```
event: tool_call
data: {"tool": "create_mesh", "args": {"shape": "sphere"}}

event: tool_result
data: {"result": "Created sphere mesh..."}

event: text
data: {"text": "I've created a sphere in the scene."}

event: done
data: {}
```

### GET /health

```json
{
  "status": "ok",
  "service": "agent",
  "usd_mcp": "http://usd-mcp:8001/mcp",
  "blender_mcp": "http://blender-mcp:8002/mcp"
}
```

### GET /tools

Lists all available MCP tools (merged from USD + Blender MCPs).

### GET /events

SSE stream of Isaac Sim events and server-pushed commands.

### POST /isaac/event

Ingress for Isaac Sim custom events from the browser (AppStreamer.sendMessage).

## Keyboard Shortcuts

None defined by default. The chat interface uses standard browser text input.

## Performance Tips

- **Large stages:** USD stages with thousands of prims load slowly. Keep scenes under 5000 prims for responsive UI.
- **WebRTC bitrate:** Adjust Isaac Sim resolution via `NEXT_PUBLIC_SIGNAL_PORT` query params (e.g., `&resolution=1280x720&fps=30`).
- **Blender rendering:** GPU rendering (Cycles CUDA) requires explicit GPU support in the Blender container. Use CPU rendering for compatibility.
- **Agent tool-use loop:** Max 20 tool turns per request to prevent runaway loops. The agent will summarize complex workflows.

## Debugging

### View logs
```bash
docker compose logs -f agent
docker compose logs -f usd-mcp
docker compose logs -f blender-mcp
docker compose logs -f web
```

### Test individual services
```bash
# USD MCP health check
curl http://localhost:8001/health

# Blender MCP health check
curl http://localhost:8002/health

# Agent health check
curl http://localhost:8080/health

# List USD tools
curl http://localhost:8080/tools | jq '.tools[] | select(.name | startswith("create")) | .name'
```

### Check scene graph directly
```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"List all prims in the current stage"}'
```

## References

- Web interface: http://localhost:3000
- Agent API docs: http://localhost:8080/docs (Swagger UI)
- Isaac Sim documentation: https://docs.isaacsim.omniverse.nvidia.com/latest/
- OpenUSD concepts: https://openusd.org/release/tut_usd_tutorials.html
