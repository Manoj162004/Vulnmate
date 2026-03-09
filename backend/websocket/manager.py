"""
WebSocket Connection Manager
Manages active WebSocket connections and broadcasts real-time events:
- Terminal output
- Proxy request/response intercepts
- AI agent status and messages
"""
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger("vulnmate.websocket.manager")

router = APIRouter()


class ConnectionManager:
    """Tracks active WebSocket clients and broadcasts messages."""

    def __init__(self):
        self._connections: Dict[str, WebSocket] = {}  # client_id → socket
        self.main_loop: Optional[Any] = None  # To be set by main.py

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self._connections[client_id] = websocket
        logger.info(f"WS client connected: {client_id} (total={len(self._connections)})")
        await self.send_to(client_id, {
            "type": "connected",
            "client_id": client_id,
            "total_clients": len(self._connections),
        })

    def disconnect(self, client_id: str):
        self._connections.pop(client_id, None)
        logger.info(f"WS client disconnected: {client_id}")

    async def send_to(self, client_id: str, message: Dict[str, Any]):
        ws = self._connections.get(client_id)
        if ws:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(client_id)

    async def broadcast(self, message: Dict[str, Any], exclude: Optional[str] = None):
        """Send message to all connected clients."""
        dead = []
        for cid, ws in list(self._connections.items()):
            if cid == exclude:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(cid)

    def broadcast_threadsafe(self, message: Dict[str, Any]):
        """Schedule a broadcast from a different thread."""
        import asyncio
        if self.main_loop:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), self.main_loop)
        else:
            logger.debug("Cannot broadcast: main_loop not set")

    async def broadcast_terminal(self, session_id: str, line: str):
        await self.broadcast({"type": "terminal_output", "session_id": session_id, "line": line})

    async def broadcast_proxy_request(self, request_data: dict):
        await self.broadcast({"type": "proxy_request", "request": request_data})

    async def broadcast_proxy_response(self, response_data: dict):
        await self.broadcast({"type": "proxy_response", "response": response_data})

    async def broadcast_intercepted(self, request_data: dict):
        await self.broadcast({"type": "intercepted_request", "request": request_data})

    async def broadcast_agent_event(self, agent_name: str, event: str, data: Any):
        await self.broadcast({
            "type": "agent_event",
            "agent": agent_name,
            "event": event,
            "data": data,
        })

    @property
    def client_count(self) -> int:
        return len(self._connections)


# Singleton manager
manager = ConnectionManager()


# ── WebSocket Route ───────────────────────────────────────────────────────────

@router.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await manager.connect(websocket, client_id)
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                await _handle_client_message(client_id, msg)
            except json.JSONDecodeError:
                await manager.send_to(client_id, {"type": "error", "detail": "Invalid JSON"})
    except WebSocketDisconnect:
        manager.disconnect(client_id)


async def _handle_client_message(client_id: str, msg: dict):
    """Route incoming WS messages from the frontend."""
    msg_type = msg.get("type", "")

    if msg_type == "ping":
        await manager.send_to(client_id, {"type": "pong"})

    elif msg_type == "terminal_input":
        # Forward keystrokes to terminal session
        from terminal.session import session_manager
        session = session_manager.get(msg.get("session_id", ""))
        if session:
            session.write_raw(msg.get("data", ""))

    elif msg_type == "subscribe_agent":
        # Client wants to receive updates for a specific agent
        await manager.send_to(client_id, {
            "type": "subscribed",
            "agent": msg.get("agent"),
        })

    else:
        logger.debug(f"Unhandled WS message type: {msg_type}")
