"""Tests for addon.py handler logic — bpy mocked via sys.modules patching."""

import json
import queue
import socket
import struct
import sys
import threading
import types
import unittest.mock as mock

import pytest


# ---------------------------------------------------------------------------
# Mock bpy before importing addon
# ---------------------------------------------------------------------------

def _make_bpy_mock():
    bpy = types.ModuleType("bpy")

    # bpy.context
    context = types.SimpleNamespace()
    scene = types.SimpleNamespace()
    scene.name = "MockScene"
    scene.frame_current = 1
    scene.frame_set = mock.MagicMock()
    render = types.SimpleNamespace()
    render.filepath = "/tmp/render.png"
    render.image_settings = types.SimpleNamespace(file_format="PNG")
    scene.render = render
    context.scene = scene
    context.active_object = None
    bpy.context = context

    # bpy.data
    data = types.SimpleNamespace()
    data.objects = {}
    data.materials = {}
    bpy.data = data

    # bpy.ops (namespace of namespaces)
    ops = types.SimpleNamespace()
    mesh = types.SimpleNamespace()
    mesh.primitive_cube_add = mock.MagicMock()
    ops.mesh = mesh
    obj_ns = types.SimpleNamespace()
    obj_ns.camera_add = mock.MagicMock()
    obj_ns.light_add = mock.MagicMock()
    ops.object = obj_ns
    render_ns = types.SimpleNamespace()
    render_ns.render = mock.MagicMock()
    render_ns.opengl = mock.MagicMock()
    ops.render = render_ns
    wm = types.SimpleNamespace()
    wm.usd_export = mock.MagicMock()
    wm.usd_import = mock.MagicMock()
    ops.wm = wm
    bpy.ops = ops

    # bpy.app.timers
    app = types.SimpleNamespace()
    timers = types.SimpleNamespace()
    timers.register = mock.MagicMock()
    timers.unregister = mock.MagicMock()
    timers.is_registered = mock.MagicMock(return_value=True)
    app.timers = timers
    bpy.app = app

    return bpy


@pytest.fixture(autouse=True)
def mock_bpy(monkeypatch):
    bpy_mock = _make_bpy_mock()
    monkeypatch.setitem(sys.modules, "bpy", bpy_mock)
    # Remove cached addon module so each test gets a fresh import
    sys.modules.pop("blender_mcp.addon", None)
    yield bpy_mock
    sys.modules.pop("blender_mcp.addon", None)


# ---------------------------------------------------------------------------
# Helper: import addon after bpy mock is in place
# ---------------------------------------------------------------------------

def get_addon():
    import importlib
    import blender_mcp.addon as addon_mod
    importlib.reload(addon_mod)
    return addon_mod


# ---------------------------------------------------------------------------
# Handler tests
# ---------------------------------------------------------------------------

def test_get_scene_info(mock_bpy):
    mock_bpy.context.scene.objects = [
        types.SimpleNamespace(name="Cube", type="MESH", location=[0, 0, 0])
    ]
    addon = get_addon()
    result = addon._handle_get_scene_info({})
    assert result["name"] == "MockScene"
    assert len(result["objects"]) == 1
    assert result["objects"][0]["name"] == "Cube"


def test_get_object_info_found(mock_bpy):
    obj = types.SimpleNamespace(
        name="Cube", type="MESH",
        location=[1.0, 2.0, 3.0],
        rotation_euler=[0.0, 0.0, 0.0],
        scale=[1.0, 1.0, 1.0],
        data=types.SimpleNamespace(materials=[])
    )

    class FakeObjects(dict):
        def get(self, key, default=None):
            return self[key] if key in self else default

    mock_bpy.data.objects = FakeObjects({"Cube": obj})
    addon = get_addon()
    result = addon._handle_get_object_info({"name": "Cube"})
    assert result["name"] == "Cube"
    assert result["location"] == [1.0, 2.0, 3.0]


def test_get_object_info_not_found(mock_bpy):
    class FakeObjects(dict):
        def get(self, key, default=None):
            return None

    mock_bpy.data.objects = FakeObjects()
    addon = get_addon()
    with pytest.raises(ValueError, match="not found"):
        addon._handle_get_object_info({"name": "Missing"})


def test_execute_blender_code(mock_bpy):
    addon = get_addon()
    result = addon._handle_execute_blender_code({"code": "result = 42"})
    assert result == 42


def test_execute_blender_code_default_ok(mock_bpy):
    addon = get_addon()
    result = addon._handle_execute_blender_code({"code": "x = 1"})
    assert result == "ok"


def test_create_object_mesh(mock_bpy):
    created = types.SimpleNamespace(name="MyBox", type="MESH")
    mock_bpy.context.active_object = created
    addon = get_addon()
    result = addon._handle_create_object({"type": "MESH", "name": "MyBox", "location": [0, 0, 0]})
    assert result["name"] == "MyBox"
    mock_bpy.ops.mesh.primitive_cube_add.assert_called_once()


def test_delete_object(mock_bpy):
    obj = types.SimpleNamespace(name="ToDelete", type="MESH")

    class FakeObjects(dict):
        def get(self, key, default=None):
            return self[key] if key in self else default
        def remove(self, o, do_unlink=False):
            pass

    fake = FakeObjects({"ToDelete": obj})
    mock_bpy.data.objects = fake
    addon = get_addon()
    result = addon._handle_delete_object({"name": "ToDelete"})
    assert "ToDelete" in result


def test_export_usd(mock_bpy):
    addon = get_addon()
    result = addon._handle_export_usd({
        "filepath": "/tmp/test.usda",
        "selected_objects_only": False,
        "export_animation": False,
        "export_materials": True,
    })
    assert "/tmp/test.usda" in result
    mock_bpy.ops.wm.usd_export.assert_called_once_with(
        filepath="/tmp/test.usda",
        selected_objects_only=False,
        export_animation=False,
        export_materials=True,
    )


def test_import_usd(mock_bpy):
    addon = get_addon()
    result = addon._handle_import_usd({"filepath": "/tmp/scene.usda"})
    assert "/tmp/scene.usda" in result
    mock_bpy.ops.wm.usd_import.assert_called_once_with(filepath="/tmp/scene.usda")


# ---------------------------------------------------------------------------
# End-to-end protocol test: mock TCP server + SocketClient
# ---------------------------------------------------------------------------

def test_protocol_end_to_end(mock_bpy):
    """Full round-trip: SocketClient → mock TCP server (addon protocol) → response parsed."""
    import importlib
    addon = get_addon()

    # Wire up a real object for scene info
    mock_bpy.context.scene.objects = [
        types.SimpleNamespace(name="Sphere", type="MESH", location=[0.0, 0.0, 1.0])
    ]

    # Start a real TCP server using addon's protocol
    srv_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_sock.bind(("127.0.0.1", 0))
    srv_sock.listen(1)
    port = srv_sock.getsockname()[1]

    def serve_one():
        conn, _ = srv_sock.accept()
        try:
            msg = addon._recv_message(conn)
            cmd_type = msg["type"]
            payload = msg.get("payload", {})
            handler = addon._HANDLERS.get(cmd_type)
            if handler:
                result = handler(payload)
                addon._send_response(conn, {"status": "ok", "result": result})
            else:
                addon._send_response(conn, {"status": "error", "message": "unknown"})
        finally:
            conn.close()
            srv_sock.close()

    t = threading.Thread(target=serve_one, daemon=True)
    t.start()

    from blender_mcp.bridge import SocketClient
    client = SocketClient(host="127.0.0.1", port=port)
    result = client.send_command("get_scene_info")
    client.close()
    t.join(timeout=3)

    assert result["name"] == "MockScene"
    assert result["objects"][0]["name"] == "Sphere"
