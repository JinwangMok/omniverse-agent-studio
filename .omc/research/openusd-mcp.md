# OpenUSD + MCP Research: Agentic Isaac Sim Editor
**Date:** 2026-04-17  
**Sources:** pypi.org, openusd.org, github.com/modelcontextprotocol, github.com/daslabhq

---

## 1. OpenUSD Python Install

**Package:** `usd-core` on PyPI  
**Latest version:** 26.3 (released 2026-02-24, aligned with OpenUSD v26.03)  
**Install:** `pip install usd-core`  
**Python:** 3.8–3.13  
**Source:** https://pypi.org/project/usd-core/

**Included modules (via `from pxr import ...`):**
- `Usd`, `UsdGeom`, `UsdShade`, `UsdLux`, `Sdf`, `Gf`, `Tf`, `Vt`, `Kind`, `Pcp`
- Core composition engine, schema libraries, file I/O

**Missing vs full NVIDIA build:**
- No USD Imaging (`UsdImagingGL`, Hydra render delegates)
- No Omniverse-specific extensions (`omni.usd`, LiveSync, Nucleus connector)
- No `usdview` GUI
- No optional plugins (Alembic, OpenVDB) unless built separately

**NVIDIA/Omniverse packages:** Not on PyPI. Use `usd-core` for pure USD logic; use the Isaac Sim Python environment (ships with full USD + Omniverse extensions) for simulation-side operations.

---

## 2. MCP Python SDK

**Repo:** https://github.com/modelcontextprotocol/python-sdk  
**PyPI:** `pip install mcp` (v1.8.0 current as of 2025)  
**Docs:** https://modelcontextprotocol.github.io/python-sdk/

### Tool Registration

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("usd-editor")

@mcp.tool()
def list_prims(stage_path: str) -> list[str]:
    """List all prim paths in a USD stage."""
    from pxr import Usd
    stage = Usd.Stage.Open(stage_path)
    return [str(p.GetPath()) for p in stage.Traverse()]

@mcp.tool()
async def create_xform(stage_path: str, prim_path: str) -> str:
    """Create an Xform prim at the given path."""
    from pxr import Usd, UsdGeom
    stage = Usd.Stage.Open(stage_path)
    UsdGeom.Xform.Define(stage, prim_path)
    stage.GetRootLayer().Save()
    return f"Created Xform at {prim_path}"
```

### Stdio transport (for local Claude Desktop / subprocess)

```python
if __name__ == "__main__":
    mcp.run()  # defaults to stdio
```

### Streamable HTTP (recommended for production / Next.js agent)

```python
# server.py
mcp = FastMCP("usd-editor", stateless_http=True, json_response=True)

if __name__ == "__main__":
    mcp.run(transport="streamable-http")  # default port 8000, path /mcp
```

Next.js agent calls `POST http://localhost:8000/mcp` with JSON-RPC.  
SSE (legacy) is deprecated; use `streamable-http` for new work.

---

## 3. Existing USD MCP Servers

| Name | URL | Tools |
|------|-----|-------|
| **openusd-mcp** (daslabhq) | https://github.com/daslabhq/openusd-mcp | 8 tools (inspect, get_prim, get_materials, get_transforms, list_variants, set_variant, export_mesh, scene_stats) — read-heavy, no write/create |

No public MCP server was found that exposes write operations (create prim, set transform, add reference, apply material). The daslabhq server is a good read reference but you'll need to add write tools.

---

## 4. Core USD Python Operations

### Stage open / create / save

```python
from pxr import Usd, UsdGeom

# Open existing
stage = Usd.Stage.Open("scene.usda")

# Create new (writes file immediately)
stage = Usd.Stage.CreateNew("scene.usda")

# Save in place
stage.GetRootLayer().Save()

# Save As (export)
stage.Export("scene_copy.usda")
```

### Traverse & filter by type

```python
# All prims (depth-first, active+defined only)
for prim in stage.Traverse():
    print(prim.GetPath(), prim.GetTypeName())

# Filter by schema type
xforms = [p for p in stage.Traverse() if UsdGeom.Xform(p)]
meshes  = [p for p in stage.Traverse() if UsdGeom.Mesh(p)]

# Include inactive/abstract prims
for prim in stage.TraverseAll():
    pass
```

### Create / delete a prim

```python
from pxr import Usd, UsdGeom

# Create
xform = UsdGeom.Xform.Define(stage, "/World/Robot")
mesh  = UsdGeom.Mesh.Define(stage, "/World/Robot/Body")

# Delete
stage.RemovePrim("/World/Robot/Body")
```

### Set transform (translate / rotate / scale)

```python
from pxr import UsdGeom, Gf

xform_prim = stage.GetPrimAtPath("/World/Robot")
api = UsdGeom.XformCommonAPI(xform_prim)

api.SetTranslate(Gf.Vec3d(1.0, 0.0, 0.5))
api.SetRotate(Gf.Vec3f(0, 45, 0))   # degrees, default XYZ order
api.SetScale(Gf.Vec3f(1, 1, 1))
```

Reference: https://openusd.org/dev/api/class_usd_geom_xform_common_a_p_i.html

### Add a reference or payload

```python
# Reference (always loaded)
prim = stage.OverridePrim("/World/RefMesh")
prim.GetReferences().AddReference("./asset.usda")   # uses defaultPrim

# Payload (deferred load)
prim.GetPayloads().AddPayload("./heavy_asset.usda")

# Load/unload payloads
stage.LoadAndUnload(
    Usd.StageLoadRules.AllPayloads,  # loadSet
    []                                # unloadSet
)
```

Reference: https://openusd.org/release/tut_referencing_layers.html

### List and modify variants

```python
# Author variant set
root = stage.GetPrimAtPath("/World/Robot")
vset = root.GetVariantSets().AddVariantSet("material")
vset.AddVariant("metal")
vset.AddVariant("plastic")

# Author opinions inside a variant
vset.SetVariantSelection("metal")
with vset.GetVariantEditContext():
    # any attribute sets here go inside the "metal" variant
    root.GetAttribute("someAttr").Set(1.0)

# Switch variant at runtime
vset.SetVariantSelection("plastic")

# List all variants
for name, vset in root.GetVariantSets().GetAllVariantSets().items():
    print(name, vset.GetVariantNames(), vset.GetVariantSelection())
```

Reference: https://openusd.org/release/tut_authoring_variants.html

---

## 5. File Watching / Change Notifications

### USD Notice API (in-process)

For in-process change tracking (e.g., inside Isaac Sim or a long-running server):

```python
from pxr import Usd, Tf

class StageWatcher:
    def __init__(self, stage):
        self._key = Usd.Notice.ObjectsChanged.Register(
            self, self._on_change, stage  # sender=stage scopes to one stage
        )

    def _on_change(self, notice, stage):
        resync = notice.GetResyncedPaths()    # structural changes (add/remove)
        changed = notice.GetChangedInfoOnlyPaths()  # attribute value changes
        print("Resynced:", list(resync))
        print("Changed:", list(changed))

    def stop(self):
        self._key.Revoke()

watcher = StageWatcher(stage)
```

Reference: https://openusd.org/release/api/class_tf_notice.html

### Streaming changes to Next.js (practical pattern)

For a web-based editor where the USD file is on disk and shared with Isaac Sim:

1. **MCP tool writes the stage, then emits an SSE event** via a shared event queue.
2. Next.js maintains a `GET /events` SSE connection; the MCP server (or a sidecar) pushes a `stage_changed` event with the modified prim paths after each save.
3. Alternatively, use **file watching** (`watchdog` library on Python side) to detect `.usda`/`.usdc` saves and push diffs.

```python
# Lightweight diff on save (no USD Notice needed cross-process)
import hashlib, pathlib

def file_hash(path): 
    return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest()

# Before save: old_hash = file_hash(stage_path)
# After save: new_hash = file_hash(stage_path)
# if old_hash != new_hash: push SSE event to clients
```

For full real-time sync across Isaac Sim + Blender, use **NVIDIA Omniverse LiveSync** (requires Omniverse Nucleus) or the **USD LiveEdit** layer — these are not available in `usd-core` and require the Omniverse stack.

---

## Key URLs

- OpenUSD repo: https://github.com/PixarAnimationStudios/OpenUSD
- OpenUSD tutorials: https://openusd.org/release/tut_usd_tutorials.html
- XformCommonAPI ref: https://openusd.org/dev/api/class_usd_geom_xform_common_a_p_i.html
- usd-core PyPI: https://pypi.org/project/usd-core/
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- MCP PyPI: https://pypi.org/project/mcp/
- openusd-mcp (daslabhq): https://github.com/daslabhq/openusd-mcp
- Alliance for OpenUSD: https://aousd.org/blog/announcing-openusd-v25-02-key-features-and-improvements/
