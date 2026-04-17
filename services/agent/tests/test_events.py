"""EventBus fan-out + heartbeat behaviour."""

from __future__ import annotations

import asyncio
import json

import pytest

from agent.events import EventBus


@pytest.mark.asyncio
async def test_publish_fanout_to_multiple_subscribers():
    bus = EventBus()

    async def collect(n: int) -> list[dict]:
        out: list[dict] = []
        async for raw in bus.subscribe():
            msg = json.loads(raw)
            if msg.get("type") == "heartbeat":
                continue
            out.append(msg)
            if len(out) >= n:
                break
        return out

    t1 = asyncio.create_task(collect(2))
    t2 = asyncio.create_task(collect(2))
    await asyncio.sleep(0.05)

    await bus.publish({"type": "a", "v": 1})
    await bus.publish({"type": "b", "v": 2})

    r1, r2 = await asyncio.gather(
        asyncio.wait_for(t1, timeout=2.0),
        asyncio.wait_for(t2, timeout=2.0),
    )
    assert [m["type"] for m in r1] == ["a", "b"]
    assert [m["type"] for m in r2] == ["a", "b"]


@pytest.mark.asyncio
async def test_subscriber_unregisters_on_exit():
    bus = EventBus()

    gen = bus.subscribe()
    # Kick the generator once so it registers the queue.
    await bus.publish({"type": "ping"})
    await gen.__anext__()
    await gen.aclose()
    assert bus._subs == []
