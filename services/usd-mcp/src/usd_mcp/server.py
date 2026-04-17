"""OpenUSD MCP server — 13 tools for creating and editing USD stages."""

from __future__ import annotations

import math
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("usd-editor", stateless_http=True, json_response=True)


# ---------------------------------------------------------------------------
# Stage-level tools
# ---------------------------------------------------------------------------


@mcp.tool()
def create_stage(stage_path: str, up_axis: str = "Y") -> str:
    """Create a new USD stage on disk. up_axis: 'Y' or 'Z'."""
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.CreateNew(stage_path)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y if up_axis.upper() == "Y" else UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.GetRootLayer().Save()
    return f"Created stage: {stage_path}"


@mcp.tool()
def open_stage(stage_path: str) -> dict[str, Any]:
    """Open a USD stage and return basic metadata."""
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(stage_path)
    up = UsdGeom.GetStageUpAxis(stage)
    mpu = UsdGeom.GetStageMetersPerUnit(stage)
    prims = [str(p.GetPath()) for p in stage.Traverse()]
    return {"stage_path": stage_path, "up_axis": str(up), "meters_per_unit": mpu, "prim_count": len(prims)}


@mcp.tool()
def save_stage(stage_path: str) -> str:
    """Save an open USD stage."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    stage.GetRootLayer().Save()
    return f"Saved: {stage_path}"


@mcp.tool()
def list_prims(stage_path: str) -> list[str]:
    """List all prim paths in a USD stage."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    return [str(p.GetPath()) for p in stage.Traverse()]


@mcp.tool()
def get_prim_info(stage_path: str, prim_path: str) -> dict[str, Any]:
    """Get type, attributes, and children of a prim."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return {"error": f"Prim not found: {prim_path}"}
    attrs: dict[str, Any] = {}
    for attr in prim.GetAttributes():
        val = attr.Get()
        attrs[attr.GetName()] = str(val) if val is not None else None
    children = [str(c.GetPath()) for c in prim.GetChildren()]
    return {
        "path": str(prim.GetPath()),
        "type": prim.GetTypeName(),
        "active": prim.IsActive(),
        "attributes": attrs,
        "children": children,
    }


# ---------------------------------------------------------------------------
# Create prim tools
# ---------------------------------------------------------------------------


@mcp.tool()
def create_xform(stage_path: str, prim_path: str) -> str:
    """Create an Xform prim (transform node) at prim_path."""
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(stage_path)
    UsdGeom.Xform.Define(stage, prim_path)
    stage.GetRootLayer().Save()
    return f"Created Xform at {prim_path}"


@mcp.tool()
def create_mesh(stage_path: str, prim_path: str, shape: str = "cube", size: float = 1.0) -> str:
    """Create a mesh prim. shape: 'cube' | 'sphere' | 'plane' | 'cylinder'. size: half-extent for cube/sphere, radius for cylinder."""
    from pxr import Usd, UsdGeom, Vt, Gf

    stage = Usd.Stage.Open(stage_path)
    mesh = UsdGeom.Mesh.Define(stage, prim_path)

    s = size
    shape = shape.lower()

    if shape == "cube":
        # 8 vertices, 6 faces (quads)
        points = [
            Gf.Vec3f(-s, -s, -s), Gf.Vec3f( s, -s, -s),
            Gf.Vec3f( s,  s, -s), Gf.Vec3f(-s,  s, -s),
            Gf.Vec3f(-s, -s,  s), Gf.Vec3f( s, -s,  s),
            Gf.Vec3f( s,  s,  s), Gf.Vec3f(-s,  s,  s),
        ]
        face_counts = [4, 4, 4, 4, 4, 4]
        face_indices = [
            0, 1, 2, 3,  # -Z
            4, 7, 6, 5,  # +Z
            0, 4, 5, 1,  # -Y
            2, 6, 7, 3,  # +Y
            0, 3, 7, 4,  # -X
            1, 5, 6, 2,  # +X
        ]

    elif shape == "sphere":
        # UV sphere: 10 lat × 20 lon stacks
        lat_steps, lon_steps = 10, 20
        points = []
        for i in range(lat_steps + 1):
            phi = math.pi * i / lat_steps  # 0 → pi
            for j in range(lon_steps):
                theta = 2 * math.pi * j / lon_steps
                x = s * math.sin(phi) * math.cos(theta)
                y = s * math.cos(phi)
                z = s * math.sin(phi) * math.sin(theta)
                points.append(Gf.Vec3f(x, y, z))

        face_counts = []
        face_indices = []
        for i in range(lat_steps):
            for j in range(lon_steps):
                nj = (j + 1) % lon_steps
                a = i * lon_steps + j
                b = i * lon_steps + nj
                c = (i + 1) * lon_steps + nj
                d = (i + 1) * lon_steps + j
                face_counts.append(4)
                face_indices.extend([a, b, c, d])

    elif shape == "plane":
        # Flat quad on XZ plane, subdivided 2×2
        h = s
        points = [
            Gf.Vec3f(-h, 0, -h), Gf.Vec3f( h, 0, -h),
            Gf.Vec3f( h, 0,  h), Gf.Vec3f(-h, 0,  h),
        ]
        face_counts = [4]
        face_indices = [0, 1, 2, 3]

    elif shape == "cylinder":
        # Cylinder along Y axis, radius=s, height=2s
        segs = 24
        h = s  # half-height
        points = []
        # bottom cap center, bottom ring, top ring, top cap center
        points.append(Gf.Vec3f(0, -h, 0))
        for j in range(segs):
            theta = 2 * math.pi * j / segs
            points.append(Gf.Vec3f(s * math.cos(theta), -h, s * math.sin(theta)))
        for j in range(segs):
            theta = 2 * math.pi * j / segs
            points.append(Gf.Vec3f(s * math.cos(theta), h, s * math.sin(theta)))
        points.append(Gf.Vec3f(0, h, 0))

        face_counts = []
        face_indices = []

        # Bottom cap (triangles as quads degenerate — use tris collapsed)
        bot_center = 0
        top_center = 1 + segs * 2
        for j in range(segs):
            nj = (j + 1) % segs
            # bottom tri (degenerate quad with repeated vertex)
            face_counts.append(3)
            face_indices.extend([bot_center, 1 + nj, 1 + j])
            # top tri
            face_counts.append(3)
            face_indices.extend([top_center, 1 + segs + j, 1 + segs + nj])
            # side quad
            face_counts.append(4)
            face_indices.extend([1 + j, 1 + nj, 1 + segs + nj, 1 + segs + j])
    else:
        return f"Unknown shape '{shape}'. Use cube, sphere, plane, or cylinder."

    mesh.GetPointsAttr().Set(Vt.Vec3fArray(points))
    mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray(face_counts))
    mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray(face_indices))
    mesh.GetSubdivisionSchemeAttr().Set("none")
    stage.GetRootLayer().Save()
    return f"Created {shape} mesh at {prim_path} (verts={len(points)}, faces={len(face_counts)})"


# ---------------------------------------------------------------------------
# Transform tools
# ---------------------------------------------------------------------------


@mcp.tool()
def set_transform(
    stage_path: str,
    prim_path: str,
    translate: list[float] | None = None,
    rotate: list[float] | None = None,
    scale: list[float] | None = None,
) -> str:
    """Set translate/rotate/scale on a prim. translate and rotate are [x,y,z]. scale is [sx,sy,sz]."""
    from pxr import Usd, UsdGeom, Gf

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return f"Prim not found: {prim_path}"

    api = UsdGeom.XformCommonAPI(prim)
    if translate is not None:
        api.SetTranslate(Gf.Vec3d(*translate))
    if rotate is not None:
        api.SetRotate(Gf.Vec3f(*rotate))
    if scale is not None:
        api.SetScale(Gf.Vec3f(*scale))
    stage.GetRootLayer().Save()
    return f"Set transform on {prim_path}: translate={translate}, rotate={rotate}, scale={scale}"


@mcp.tool()
def get_transform(stage_path: str, prim_path: str) -> dict[str, Any]:
    """Get the local XformCommonAPI transform values of a prim."""
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return {"error": f"Prim not found: {prim_path}"}

    api = UsdGeom.XformCommonAPI(prim)
    translation, rotation, scale, pivot, rot_order = api.GetXformVectors(0.0)
    return {
        "translate": list(translation),
        "rotate": list(rotation),
        "scale": list(scale),
        "pivot": list(pivot),
    }


# ---------------------------------------------------------------------------
# Variant tools
# ---------------------------------------------------------------------------


@mcp.tool()
def add_variant_set(stage_path: str, prim_path: str, variant_set_name: str, variants: list[str]) -> str:
    """Add a variant set with named variants to a prim."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return f"Prim not found: {prim_path}"

    vset = prim.GetVariantSets().AddVariantSet(variant_set_name)
    for v in variants:
        vset.AddVariant(v)
    if variants:
        vset.SetVariantSelection(variants[0])
    stage.GetRootLayer().Save()
    return f"Added variant set '{variant_set_name}' with variants {variants} to {prim_path}"


@mcp.tool()
def set_variant_selection(stage_path: str, prim_path: str, variant_set_name: str, variant: str) -> str:
    """Switch the active variant selection on a variant set."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return f"Prim not found: {prim_path}"

    vset = prim.GetVariantSets().GetVariantSet(variant_set_name)
    vset.SetVariantSelection(variant)
    stage.GetRootLayer().Save()
    return f"Set {variant_set_name}={variant} on {prim_path}"


@mcp.tool()
def list_variants(stage_path: str, prim_path: str) -> dict[str, Any]:
    """List all variant sets and their variants/selections on a prim."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return {"error": f"Prim not found: {prim_path}"}

    result: dict[str, Any] = {}
    vsets = prim.GetVariantSets()
    for name in vsets.GetNames():
        vset = vsets.GetVariantSet(name)
        result[name] = {
            "variants": vset.GetVariantNames(),
            "selection": vset.GetVariantSelection(),
        }
    return result


# ---------------------------------------------------------------------------
# Reference tool
# ---------------------------------------------------------------------------


@mcp.tool()
def add_reference(stage_path: str, prim_path: str, reference_path: str) -> str:
    """Add a USD file reference to a prim (creates prim if absent)."""
    from pxr import Usd

    stage = Usd.Stage.Open(stage_path)
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        prim = stage.OverridePrim(prim_path)
    prim.GetReferences().AddReference(reference_path)
    stage.GetRootLayer().Save()
    return f"Added reference '{reference_path}' to {prim_path}"
