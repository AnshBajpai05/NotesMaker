"""In-process pub/sub for Server-Sent Events.

Channels: `lecture:<id>`, `user:<id>`, `section:<id>`, `school:<id>`.
Single-process only, which is what the hackathon deploy runs.
"""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

_subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)


def publish(channel: str, event: str, data: Any) -> None:
    payload = {"event": event, "channel": channel, "data": data}
    for q in list(_subscribers.get(channel, ())):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:  # slow consumer: drop
            pass


def publish_many(channels: list[str], event: str, data: Any) -> None:
    for ch in channels:
        publish(ch, event, data)


async def stream(channels: list[str], keepalive_s: float = 15.0) -> AsyncIterator[str]:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    for ch in channels:
        _subscribers[ch].add(q)
    try:
        yield f"event: hello\ndata: {json.dumps({'channels': channels})}\n\n"
        while True:
            try:
                item = await asyncio.wait_for(q.get(), timeout=keepalive_s)
            except TimeoutError:
                yield ": keepalive\n\n"
                continue
            data = json.dumps({"channel": item["channel"], **_as_dict(item["data"])}, ensure_ascii=False)
            yield f"event: {item['event']}\ndata: {data}\n\n"
    finally:
        for ch in channels:
            _subscribers[ch].discard(q)
            if not _subscribers[ch]:
                _subscribers.pop(ch, None)


def _as_dict(data: Any) -> dict:
    return data if isinstance(data, dict) else {"value": data}


def subscriber_count(channel: str) -> int:
    return len(_subscribers.get(channel, ()))
