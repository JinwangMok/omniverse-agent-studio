"""Async event bus used by SSE /events and Isaac Sim ingress.

A single in-process bus with fan-out to N subscribers. Each subscriber
gets its own asyncio.Queue so slow consumers can't block the publisher
(overflow is dropped with a counter).
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

MAX_QUEUE = 256


@dataclass
class EventBus:
    _subs: list[asyncio.Queue[str]] = field(default_factory=list)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    dropped: int = 0

    async def publish(self, event: dict[str, Any]) -> None:
        payload = json.dumps({"ts": time.time(), **event})
        async with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                self.dropped += 1

    async def subscribe(self) -> AsyncIterator[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=MAX_QUEUE)
        async with self._lock:
            self._subs.append(q)
        try:
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield json.dumps({"type": "heartbeat", "ts": time.time()})
        finally:
            async with self._lock:
                if q in self._subs:
                    self._subs.remove(q)
