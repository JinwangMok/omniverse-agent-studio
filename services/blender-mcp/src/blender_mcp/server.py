"""FastMCP streamable-http server exposing 11 Blender tools."""

import os

from mcp.server.fastmcp import FastMCP

from .bridge import SocketClient

_host = os.environ.get("BLENDER_BRIDGE_HOST", "127.0.0.1")
_port = int(os.environ.get("BLENDER_BRIDGE_PORT", "9876"))

mcp = FastMCP("blender-mcp", stateless_http=True)
_bridge = SocketClient(host=_host, port=_port)


@mcp.tool()
def get_scene_info() -> dict:
    """Return a summary of the current Blender scene: objects, cameras, lights."""
    return _bridge.send_command("get_scene_info")


@mcp.tool()
def get_object_info(name: str) -> dict:
    """Return detailed info for a named Blender object."""
    return _bridge.send_command("get_object_info", {"name": name})


@mcp.tool()
def execute_blender_code(code: str) -> str:
    """Execute arbitrary Python code inside Blender via bpy. Returns stdout/result."""
    return _bridge.send_command("execute_blender_code", {"code": code})


@mcp.tool()
def get_viewport_screenshot() -> str:
    """Capture the Blender viewport and return it as a base64-encoded PNG string."""
    return _bridge.send_command("get_viewport_screenshot")


@mcp.tool()
def create_object(type: str, name: str, location: list[float] | None = None) -> dict:
    """Create a new mesh/light/camera object of the given type at an optional location."""
    return _bridge.send_command(
        "create_object",
        {"type": type, "name": name, "location": location or [0.0, 0.0, 0.0]},
    )


@mcp.tool()
def delete_object(name: str) -> str:
    """Delete the named object from the scene."""
    return _bridge.send_command("delete_object", {"name": name})


@mcp.tool()
def set_object_transform(
    name: str,
    location: list[float] | None = None,
    rotation_euler: list[float] | None = None,
    scale: list[float] | None = None,
) -> dict:
    """Set location, rotation (XYZ euler radians), and/or scale of an object."""
    return _bridge.send_command(
        "set_object_transform",
        {
            "name": name,
            "location": location,
            "rotation_euler": rotation_euler,
            "scale": scale,
        },
    )


@mcp.tool()
def assign_material(object_name: str, material_name: str) -> str:
    """Assign or create a material with the given name on the named object."""
    return _bridge.send_command(
        "assign_material",
        {"object_name": object_name, "material_name": material_name},
    )


@mcp.tool()
def export_usd(
    filepath: str,
    selected_objects_only: bool = False,
    export_animation: bool = False,
    export_materials: bool = True,
) -> str:
    """Export the Blender scene (or selection) to a USD file."""
    return _bridge.send_command(
        "export_usd",
        {
            "filepath": filepath,
            "selected_objects_only": selected_objects_only,
            "export_animation": export_animation,
            "export_materials": export_materials,
        },
    )


@mcp.tool()
def import_usd(filepath: str) -> str:
    """Import a USD file into the current Blender scene."""
    return _bridge.send_command("import_usd", {"filepath": filepath})


@mcp.tool()
def render_image(filepath: str, frame: int = 1) -> str:
    """Render a single frame to the given filepath and return the output path."""
    return _bridge.send_command("render_image", {"filepath": filepath, "frame": frame})


def main() -> None:
    import uvicorn

    from .launcher import maybe_autostart_blender

    maybe_autostart_blender()
    app = mcp.streamable_http_app()
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("BLENDER_MCP_PORT", "8002")))


if __name__ == "__main__":
    main()
