import asyncio
import json
from collections import defaultdict
from typing import AsyncGenerator, Dict, List


class NotificationBroadcaster:
    """In-process SSE fan-out hub keyed by (tenant_id, user_id)."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[asyncio.Queue]] = defaultdict(list)

    def _channel_key(self, tenant_id: str, user_id: str) -> str:
        return f"{tenant_id}:{user_id}"

    async def publish(self, tenant_id: str, user_id: str, event_type: str, payload: dict) -> None:
        key = self._channel_key(tenant_id, user_id)
        message = json.dumps({"type": event_type, "data": payload}, default=str)
        for queue in list(self._subscribers.get(key, [])):
            await queue.put(message)

    async def subscribe(self, tenant_id: str, user_id: str) -> AsyncGenerator[str, None]:
        key = self._channel_key(tenant_id, user_id)
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers[key].append(queue)
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected'})}\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield f"event: notification\ndata: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if queue in self._subscribers.get(key, []):
                self._subscribers[key].remove(queue)


broadcaster = NotificationBroadcaster()
