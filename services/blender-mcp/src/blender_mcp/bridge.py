"""TCP socket client that speaks 4-byte big-endian length-prefixed JSON."""

import json
import socket
import struct
import time
from typing import Any


class SocketClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9876) -> None:
        self.host = host
        self.port = port
        self._sock: socket.socket | None = None

    def _connect(self) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        s.settimeout(10.0)
        s.connect((self.host, self.port))
        self._sock = s

    def _ensure_connected(self, retries: int = 5, delay: float = 0.5) -> None:
        if self._sock is not None:
            return
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                self._connect()
                return
            except OSError as exc:
                last_exc = exc
                time.sleep(delay * (2**attempt))
        raise ConnectionError(
            f"Cannot connect to Blender addon at {self.host}:{self.port} "
            f"after {retries} attempts"
        ) from last_exc

    def _send(self, data: bytes) -> None:
        assert self._sock is not None
        header = struct.pack(">I", len(data))
        self._sock.sendall(header + data)

    def _recv(self) -> bytes:
        assert self._sock is not None
        raw_len = self._recvn(4)
        (length,) = struct.unpack(">I", raw_len)
        return self._recvn(length)

    def _recvn(self, n: int) -> bytes:
        assert self._sock is not None
        buf = bytearray()
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Connection closed by Blender addon")
            buf.extend(chunk)
        return bytes(buf)

    def send_command(self, command_type: str, payload: dict[str, Any] | None = None) -> Any:
        self._ensure_connected()
        msg = json.dumps({"type": command_type, "payload": payload or {}}).encode("utf-8")
        try:
            self._send(msg)
            response_bytes = self._recv()
        except OSError:
            self._sock = None
            raise
        response = json.loads(response_bytes.decode("utf-8"))
        if response.get("status") == "error":
            raise RuntimeError(response.get("message", "Unknown error from Blender addon"))
        return response.get("result")

    def close(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
