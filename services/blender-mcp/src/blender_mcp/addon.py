"""Blender addon: TCP bridge server running inside Blender.

Install this file as a Blender addon. On register(), it starts a TCP server
thread on port 9876 and registers a timer to drain the command queue on the
main thread (bpy is not thread-safe).
"""

bl_info = {
    "name": "Blender MCP Bridge",
    "author": "omniverse-agent-studio",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > MCP",
    "description": "TCP socket bridge for MCP-based AI agent control",
    "category": "Development",
}

import base64
import io
import json
import queue
import socket
import struct
import threading
from typing import Any

import bpy

# ---------------------------------------------------------------------------
# Protocol helpers (must match bridge.py exactly)
# ---------------------------------------------------------------------------

def _send_response(conn: socket.socket, payload: dict[str, Any]) -> None:
    data = json.dumps(payload).encode("utf-8")
    conn.sendall(struct.pack(">I", len(data)) + data)


def _recv_message(conn: socket.socket) -> dict[str, Any]:
    raw_len = _recvn(conn, 4)
    (length,) = struct.unpack(">I", raw_len)
    data = _recvn(conn, length)
    return json.loads(data.decode("utf-8"))


def _recvn(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Client disconnected")
        buf.extend(chunk)
    return bytes(buf)


# ---------------------------------------------------------------------------
# Command handlers (run on main thread via timer)
# ---------------------------------------------------------------------------

def _handle_get_scene_info(_payload: dict) -> Any:
    scene = bpy.context.scene
    return {
        "name": scene.name,
        "frame_current": scene.frame_current,
        "objects": [
            {"name": o.name, "type": o.type, "location": list(o.location)}
            for o in scene.objects
        ],
    }


def _handle_get_object_info(payload: dict) -> Any:
    name = payload["name"]
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"Object '{name}' not found")
    return {
        "name": obj.name,
        "type": obj.type,
        "location": list(obj.location),
        "rotation_euler": list(obj.rotation_euler),
        "scale": list(obj.scale),
        "materials": [m.name for m in obj.data.materials] if hasattr(obj.data, "materials") else [],
    }


def _handle_execute_blender_code(payload: dict) -> Any:
    code = payload["code"]
    local_ns: dict = {}
    exec(compile(code, "<mcp>", "exec"), {"bpy": bpy}, local_ns)  # noqa: S102
    return local_ns.get("result", "ok")


def _handle_get_viewport_screenshot(_payload: dict) -> Any:
    render = bpy.context.scene.render
    old_path = render.filepath
    old_format = render.image_settings.file_format
    render.image_settings.file_format = "PNG"
    render.filepath = "/tmp/_blender_mcp_screenshot.png"
    bpy.ops.render.opengl(write_still=True)
    render.filepath = old_path
    render.image_settings.file_format = old_format
    with open("/tmp/_blender_mcp_screenshot.png", "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def _handle_create_object(payload: dict) -> Any:
    obj_type = payload.get("type", "MESH").upper()
    name = payload.get("name", "Object")
    location = payload.get("location", [0.0, 0.0, 0.0])
    if obj_type == "MESH":
        bpy.ops.mesh.primitive_cube_add(location=location)
    elif obj_type == "CAMERA":
        bpy.ops.object.camera_add(location=location)
    elif obj_type in ("LIGHT", "POINT"):
        bpy.ops.object.light_add(type="POINT", location=location)
    elif obj_type == "SUN":
        bpy.ops.object.light_add(type="SUN", location=location)
    else:
        bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.active_object
    obj.name = name
    return {"name": obj.name, "type": obj.type}


def _handle_delete_object(payload: dict) -> Any:
    name = payload["name"]
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"Object '{name}' not found")
    bpy.data.objects.remove(obj, do_unlink=True)
    return f"Deleted '{name}'"


def _handle_set_object_transform(payload: dict) -> Any:
    name = payload["name"]
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"Object '{name}' not found")
    if payload.get("location") is not None:
        obj.location = payload["location"]
    if payload.get("rotation_euler") is not None:
        obj.rotation_euler = payload["rotation_euler"]
    if payload.get("scale") is not None:
        obj.scale = payload["scale"]
    return {
        "name": obj.name,
        "location": list(obj.location),
        "rotation_euler": list(obj.rotation_euler),
        "scale": list(obj.scale),
    }


def _handle_assign_material(payload: dict) -> Any:
    obj = bpy.data.objects.get(payload["object_name"])
    if obj is None:
        raise ValueError(f"Object '{payload['object_name']}' not found")
    mat = bpy.data.materials.get(payload["material_name"])
    if mat is None:
        mat = bpy.data.materials.new(name=payload["material_name"])
    if not hasattr(obj.data, "materials"):
        raise ValueError(f"Object '{obj.name}' does not support materials")
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return f"Material '{mat.name}' assigned to '{obj.name}'"


def _handle_export_usd(payload: dict) -> Any:
    filepath = payload["filepath"]
    bpy.ops.wm.usd_export(
        filepath=filepath,
        selected_objects_only=payload.get("selected_objects_only", False),
        export_animation=payload.get("export_animation", False),
        export_materials=payload.get("export_materials", True),
    )
    return f"Exported USD to {filepath}"


def _handle_import_usd(payload: dict) -> Any:
    filepath = payload["filepath"]
    bpy.ops.wm.usd_import(filepath=filepath)
    return f"Imported USD from {filepath}"


def _handle_render_image(payload: dict) -> Any:
    filepath = payload["filepath"]
    frame = payload.get("frame", 1)
    bpy.context.scene.frame_set(frame)
    bpy.context.scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    return filepath


_HANDLERS = {
    "get_scene_info": _handle_get_scene_info,
    "get_object_info": _handle_get_object_info,
    "execute_blender_code": _handle_execute_blender_code,
    "get_viewport_screenshot": _handle_get_viewport_screenshot,
    "create_object": _handle_create_object,
    "delete_object": _handle_delete_object,
    "set_object_transform": _handle_set_object_transform,
    "assign_material": _handle_assign_material,
    "export_usd": _handle_export_usd,
    "import_usd": _handle_import_usd,
    "render_image": _handle_render_image,
}

# ---------------------------------------------------------------------------
# Queue + timer (main-thread execution)
# ---------------------------------------------------------------------------

_command_queue: queue.Queue = queue.Queue()
_TIMER_INTERVAL = 0.05  # seconds


def drain_queue() -> float:
    """Called by bpy.app.timers on the main thread. Process one command per tick."""
    try:
        conn, msg = _command_queue.get_nowait()
    except queue.Empty:
        return _TIMER_INTERVAL

    cmd_type = msg.get("type", "")
    payload = msg.get("payload", {})
    handler = _HANDLERS.get(cmd_type)
    try:
        if handler is None:
            raise ValueError(f"Unknown command type: '{cmd_type}'")
        result = handler(payload)
        _send_response(conn, {"status": "ok", "result": result})
    except Exception as exc:  # noqa: BLE001
        try:
            _send_response(conn, {"status": "error", "message": str(exc)})
        except OSError:
            pass
    return _TIMER_INTERVAL


# ---------------------------------------------------------------------------
# TCP server thread
# ---------------------------------------------------------------------------

_server_thread: threading.Thread | None = None
_server_sock: socket.socket | None = None


def _client_handler(conn: socket.socket) -> None:
    try:
        while True:
            try:
                msg = _recv_message(conn)
            except (ConnectionError, OSError):
                break
            _command_queue.put((conn, msg))
    finally:
        try:
            conn.close()
        except OSError:
            pass


def _server_loop(host: str, port: int) -> None:
    global _server_sock
    _server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    _server_sock.bind((host, port))
    _server_sock.listen(5)
    while True:
        try:
            conn, _addr = _server_sock.accept()
        except OSError:
            break
        t = threading.Thread(target=_client_handler, args=(conn,), daemon=True)
        t.start()


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register() -> None:
    import os

    host = os.environ.get("BLENDER_BRIDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("BLENDER_BRIDGE_PORT", "9876"))
    global _server_thread
    _server_thread = threading.Thread(
        target=_server_loop, args=(host, port), daemon=True
    )
    _server_thread.start()
    bpy.app.timers.register(drain_queue, persistent=True)


def unregister() -> None:
    global _server_sock
    if _server_sock:
        try:
            _server_sock.close()
        except OSError:
            pass
        _server_sock = None
    if bpy.app.timers.is_registered(drain_queue):
        bpy.app.timers.unregister(drain_queue)
