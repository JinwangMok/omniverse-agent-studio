"""Tests for bridge.py SocketClient protocol (no Blender required)."""

import json
import socket
import struct
import threading

import pytest

from blender_mcp.bridge import SocketClient


def _make_server(response: dict):
    """Create a mock TCP server that reads one length-prefixed JSON message and responds."""
    received = []

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind(("127.0.0.1", 0))
    server_sock.listen(1)
    port = server_sock.getsockname()[1]

    def serve():
        conn, _ = server_sock.accept()
        try:
            # Read length header
            raw_len = b""
            while len(raw_len) < 4:
                raw_len += conn.recv(4 - len(raw_len))
            (length,) = struct.unpack(">I", raw_len)

            # Read body
            buf = b""
            while len(buf) < length:
                buf += conn.recv(length - len(buf))
            received.append(json.loads(buf.decode("utf-8")))

            # Send response
            resp = json.dumps(response).encode("utf-8")
            conn.sendall(struct.pack(">I", len(resp)) + resp)
        finally:
            conn.close()
            server_sock.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    return port, received, t


def test_send_command_ok():
    response = {"status": "ok", "result": {"name": "Scene", "objects": []}}
    port, received, _ = _make_server(response)

    client = SocketClient(host="127.0.0.1", port=port)
    result = client.send_command("get_scene_info")
    client.close()

    assert received[0]["type"] == "get_scene_info"
    assert received[0]["payload"] == {}
    assert result == {"name": "Scene", "objects": []}


def test_send_command_with_payload():
    response = {"status": "ok", "result": {"name": "Cube", "type": "MESH"}}
    port, received, _ = _make_server(response)

    client = SocketClient(host="127.0.0.1", port=port)
    result = client.send_command("get_object_info", {"name": "Cube"})
    client.close()

    assert received[0]["type"] == "get_object_info"
    assert received[0]["payload"] == {"name": "Cube"}
    assert result["name"] == "Cube"


def test_send_command_error_raises():
    response = {"status": "error", "message": "Object 'Foo' not found"}
    port, _, _ = _make_server(response)

    client = SocketClient(host="127.0.0.1", port=port)
    with pytest.raises(RuntimeError, match="Object 'Foo' not found"):
        client.send_command("get_object_info", {"name": "Foo"})
    client.close()


def test_length_prefix_protocol():
    """Verify the 4-byte big-endian length header is correct on both sides."""
    response = {"status": "ok", "result": "pong"}
    port, received, _ = _make_server(response)

    client = SocketClient(host="127.0.0.1", port=port)
    client.send_command("ping", {"msg": "hello"})
    client.close()

    msg = received[0]
    raw = json.dumps({"type": "ping", "payload": {"msg": "hello"}}).encode("utf-8")
    assert len(raw) > 0
    # The server successfully parsed it (if received is non-empty, protocol matched)
    assert msg["type"] == "ping"
    assert msg["payload"]["msg"] == "hello"


def test_connect_failure_raises():
    client = SocketClient(host="127.0.0.1", port=19999)
    with pytest.raises(ConnectionError):
        client.send_command("get_scene_info")
