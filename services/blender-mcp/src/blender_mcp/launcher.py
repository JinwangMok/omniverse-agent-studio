"""Optional autostart: launch Blender headless with the MCP addon when BLENDER_MCP_AUTOSTART=1."""

import os
import socket
import subprocess
import time
from pathlib import Path


def _wait_for_socket(host: str, port: int, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def maybe_autostart_blender() -> subprocess.Popen | None:
    if os.environ.get("BLENDER_MCP_AUTOSTART", "0") != "1":
        return None

    blender_bin = os.environ.get("BLENDER_BIN", "blender")
    addon_path = Path(__file__).parent / "addon.py"
    host = os.environ.get("BLENDER_BRIDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("BLENDER_BRIDGE_PORT", "9876"))

    proc = subprocess.Popen(
        [blender_bin, "--background", "--python", str(addon_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    if not _wait_for_socket(host, port, timeout=30.0):
        proc.terminate()
        raise RuntimeError(
            f"Blender addon did not open TCP bridge at {host}:{port} within 30s"
        )

    return proc
