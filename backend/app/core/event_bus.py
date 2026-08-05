"""In-process pub/sub + WebSocket broadcast: the "real-time data infrastructure"
pillar. Every pillar calls `event_bus.publish(...)` with a `RiskEventCreate`;
the bus persists it to the single `risk_events` table and fans it out to every
connected WebSocket client and any in-process subscriber (e.g. the agent's
live retrieval). This is intentionally a plain `asyncio.Queue` + broadcast
list, not Kafka/Redis Streams - see the project scope notes for why.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import WebSocket

from app.core.db import session_scope
from app.core.entity_resolution import resolve_and_annotate
from app.core.event_schema import RiskEvent, RiskEventCreate
from app.models.events import RiskEventORM

logger = logging.getLogger("signalone.event_bus")

Subscriber = Callable[[RiskEvent], Awaitable[None]]


class EventBus:
    """Owns the single asyncio.Queue that all pillars publish into, persists
    each event, and broadcasts it to WebSocket clients + in-process subscribers.
    """

    def __init__(self) -> None:
        self._queue: asyncio.Queue[RiskEventCreate] = asyncio.Queue()
        self._connections: set[WebSocket] = set()
        self._subscribers: list[Subscriber] = []
        self._worker_task: asyncio.Task | None = None
        self.last_heartbeat: float | None = None

    def start(self) -> None:
        if self._worker_task is None:
            self._worker_task = asyncio.create_task(self._consume_forever())
            logger.info("event bus worker started")

    async def stop(self) -> None:
        if self._worker_task is not None:
            self._worker_task.cancel()
            self._worker_task = None

    async def publish(self, event: RiskEventCreate) -> None:
        await self._queue.put(event)

    def subscribe(self, callback: Subscriber) -> None:
        self._subscribers.append(callback)

    async def register_ws(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def unregister_ws(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def _consume_forever(self) -> None:
        while True:
            create_payload = await self._queue.get()
            try:
                event = await self._persist(create_payload)
                await self._broadcast(event)
            except Exception:
                logger.exception("failed to process event from bus")
            finally:
                self._queue.task_done()

    async def _persist(self, payload: RiskEventCreate) -> RiskEvent:
        # Imported lazily to avoid a module-import cycle (case_manager pulls in
        # several `app.models`/`app.core` modules that don't need to know
        # about the bus itself).
        from app.core.case_manager import handle_resolved_event

        event = RiskEvent(**payload.model_dump())
        row = RiskEventORM(
            id=event.id,
            source_pillar=event.source_pillar,
            entity_type=event.entity_type,
            entity_id=event.entity_id,
            entity_name=event.entity_name,
            severity=event.severity,
            title=event.title,
            description=event.description,
            confidence=event.confidence,
            raw_payload=event.raw_payload,
            created_at=event.created_at,
        )
        async with session_scope() as session:
            session.add(row)
            await session.flush()

            match = await resolve_and_annotate(session, row)
            try:
                await handle_resolved_event(session, row, match)
            except Exception:
                logger.exception("case manager failed to process event %s", event.id)

            await session.commit()
        return event

    async def _broadcast(self, event: RiskEvent) -> None:
        payload = {"type": "risk_event", "data": event.model_dump(mode="json")}
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

        for callback in self._subscribers:
            try:
                await callback(event)
            except Exception:
                logger.exception("subscriber callback failed")

    async def broadcast_heartbeat(self) -> None:
        """Lets the frontend show 'connected/live' before any real event exists."""
        import time

        self.last_heartbeat = time.time()
        payload = {"type": "heartbeat", "data": {"ts": self.last_heartbeat}}
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)


event_bus = EventBus()
