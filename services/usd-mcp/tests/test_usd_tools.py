"""Integration tests that exercise usd-core: create → modify → save → reopen → verify."""

import tempfile
import os
import pytest


@pytest.fixture()
def stage_file(tmp_path):
    return str(tmp_path / "test_stage.usda")


def test_create_stage(stage_file):
    from usd_mcp.server import create_stage
    result = create_stage(stage_file, up_axis="Y")
    assert "Created stage" in result
    assert os.path.exists(stage_file)


def test_open_stage(stage_file):
    from usd_mcp.server import create_stage, open_stage
    create_stage(stage_file)
    info = open_stage(stage_file)
    assert info["prim_count"] == 0
    assert info["up_axis"].upper() == "Y"


def test_create_xform(stage_file):
    from usd_mcp.server import create_stage, create_xform, list_prims
    create_stage(stage_file)
    result = create_xform(stage_file, "/World")
    assert "Xform" in result

    # Reopen and verify
    prims = list_prims(stage_file)
    assert "/World" in prims


def test_create_mesh_cube(stage_file):
    from usd_mcp.server import create_stage, create_xform, create_mesh, list_prims
    create_stage(stage_file)
    create_xform(stage_file, "/World")
    result = create_mesh(stage_file, "/World/Cube", shape="cube", size=1.0)
    assert "cube" in result.lower()

    prims = list_prims(stage_file)
    assert "/World/Cube" in prims


def test_create_mesh_sphere(stage_file):
    from usd_mcp.server import create_stage, create_mesh
    create_stage(stage_file)
    result = create_mesh(stage_file, "/Sphere", shape="sphere", size=0.5)
    assert "sphere" in result.lower()
    assert "verts=" in result


def test_create_mesh_plane(stage_file):
    from usd_mcp.server import create_stage, create_mesh
    create_stage(stage_file)
    result = create_mesh(stage_file, "/Plane", shape="plane", size=2.0)
    assert "plane" in result.lower()


def test_create_mesh_cylinder(stage_file):
    from usd_mcp.server import create_stage, create_mesh
    create_stage(stage_file)
    result = create_mesh(stage_file, "/Cylinder", shape="cylinder", size=1.0)
    assert "cylinder" in result.lower()


def test_set_and_get_transform(stage_file):
    from usd_mcp.server import create_stage, create_xform, set_transform, get_transform
    create_stage(stage_file)
    create_xform(stage_file, "/Robot")
    set_transform(stage_file, "/Robot", translate=[1.0, 2.0, 3.0], scale=[2.0, 2.0, 2.0])

    info = get_transform(stage_file, "/Robot")
    assert abs(info["translate"][0] - 1.0) < 1e-4
    assert abs(info["translate"][1] - 2.0) < 1e-4
    assert abs(info["translate"][2] - 3.0) < 1e-4
    assert abs(info["scale"][0] - 2.0) < 1e-4


def test_variant_set_workflow(stage_file):
    from usd_mcp.server import create_stage, create_xform, add_variant_set, list_variants, set_variant_selection
    create_stage(stage_file)
    create_xform(stage_file, "/Asset")
    result = add_variant_set(stage_file, "/Asset", "material", ["metal", "plastic", "wood"])
    assert "material" in result

    variants = list_variants(stage_file, "/Asset")
    assert "material" in variants
    assert "metal" in variants["material"]["variants"]
    assert variants["material"]["selection"] == "metal"

    set_variant_selection(stage_file, "/Asset", "material", "plastic")
    variants2 = list_variants(stage_file, "/Asset")
    assert variants2["material"]["selection"] == "plastic"


def test_save_and_reopen(stage_file):
    """Full pipeline: create → populate → save → reopen → verify structure."""
    from usd_mcp.server import (
        create_stage, create_xform, create_mesh,
        set_transform, add_variant_set, save_stage, list_prims, get_prim_info
    )
    create_stage(stage_file)
    create_xform(stage_file, "/World")
    create_mesh(stage_file, "/World/Ground", shape="plane", size=5.0)
    create_mesh(stage_file, "/World/Box", shape="cube", size=0.5)
    set_transform(stage_file, "/World/Box", translate=[0.0, 0.5, 0.0])
    add_variant_set(stage_file, "/World/Box", "lod", ["high", "low"])
    save_stage(stage_file)

    # Reopen (new Open call = fresh stage session)
    prims = list_prims(stage_file)
    assert "/World" in prims
    assert "/World/Ground" in prims
    assert "/World/Box" in prims

    info = get_prim_info(stage_file, "/World/Box")
    assert info["type"] == "Mesh"


def test_get_prim_info(stage_file):
    from usd_mcp.server import create_stage, create_xform, create_mesh, get_prim_info
    create_stage(stage_file)
    create_xform(stage_file, "/World")
    create_mesh(stage_file, "/World/Mesh", shape="cube")
    info = get_prim_info(stage_file, "/World/Mesh")
    assert info["type"] == "Mesh"
    assert info["active"] is True
    assert "/World" in info["path"] or info["path"] == "/World/Mesh"


def test_list_prims_after_full_build(stage_file):
    """Comprehensive structure check."""
    from usd_mcp.server import (
        create_stage, create_xform, create_mesh, set_transform,
        add_variant_set, list_prims
    )
    create_stage(stage_file)
    create_xform(stage_file, "/Scene")
    create_xform(stage_file, "/Scene/Props")
    create_mesh(stage_file, "/Scene/Props/Table", shape="cube", size=1.0)
    create_mesh(stage_file, "/Scene/Props/Ball", shape="sphere", size=0.3)
    set_transform(stage_file, "/Scene/Props/Table", translate=[0, 1, 0], rotate=[0, 45, 0])
    add_variant_set(stage_file, "/Scene/Props/Table", "color", ["red", "blue"])

    prims = list_prims(stage_file)
    assert "/Scene" in prims
    assert "/Scene/Props" in prims
    assert "/Scene/Props/Table" in prims
    assert "/Scene/Props/Ball" in prims
