"""WebSocket /ws/live - the frontend's single subscription for live updates:
new risk events as they're published, plus periodic heartbeats so the
dashboard can show "connected/live" even before any real event arrives.
"""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.auth import get_user_for_ws_token
from app.core.db import session_scope
from app.core.event_bus import event_bus

router = APIRouter(tags=["ws"])


@router.websocket("/ws/live")
async def ws_live(websocket: WebSocket, token: str | None = None) -> None:
    async with session_scope() as session:
        user = await get_user_for_ws_token(session, token)
    if user is None:
        await websocket.close(code=4401)
        return

    await event_bus.register_ws(websocket)
    try:
        while True:
            # We don't expect client->server messages, but must keep reading
            # to detect disconnects promptly.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        event_bus.unregister_ws(websocket)
