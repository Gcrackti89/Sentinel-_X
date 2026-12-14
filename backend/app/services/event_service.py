import asyncio
import time
from collections import deque

from backend.app.schemas.events import Event


class EventService:
    def __init__(
        self, history_limit: int = 200, subscriber_queue_size: int = 32
    ) -> None:
        self._events: deque[Event] = deque(maxlen=history_limit)
        self._subscribers: set[asyncio.Queue[Event | None]] = set()
        self._subscriber_queue_size = subscriber_queue_size
        self._next_id = 1

    def publish(
        self, category: str, message: str, details: dict[str, object] | None = None
    ) -> Event:
        event = Event(
            event_id=self._next_id,
            timestamp_ms=int(time.time() * 1000),
            category=category,
            message=message,
            details=details or {},
        )
        self._next_id += 1
        self._events.append(event)
        for queue in tuple(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                self._subscribers.discard(queue)
                queue.get_nowait()
                queue.put_nowait(None)
        return event

    def recent(self, limit: int = 50) -> list[Event]:
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        return list(self._events)[-limit:]

    def subscribe(self) -> asyncio.Queue[Event | None]:
        queue: asyncio.Queue[Event | None] = asyncio.Queue(
            self._subscriber_queue_size
        )
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event | None]) -> None:
        self._subscribers.discard(queue)
