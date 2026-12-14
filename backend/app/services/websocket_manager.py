"""Lightweight WebSocket connection manager for real-time Luna chat sessions."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, Set

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[session_id].add(websocket)

    def disconnect(self, session_id: str, websocket: WebSocket) -> None:
        if session_id in self._connections:
            self._connections[session_id].discard(websocket)
            if not self._connections[session_id]:
                del self._connections[session_id]

    async def send_json(self, session_id: str, payload: Dict[str, Any]) -> None:
        dead = []
        for ws in list(self._connections.get(session_id, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_id, ws)


ws_manager = WebSocketManager()
