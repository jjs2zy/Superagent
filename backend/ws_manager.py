import json
import asyncio
import logging
from datetime import datetime
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)
        logger.info(f"Client connected. Total: {len(self.active_connections)}")

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)
        logger.info(f"Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message_type: str, data):
        msg = json.dumps({
            "type": message_type,
            "data": data,
            "timestamp": datetime.utcnow().isoformat(),
        }, default=str)

        disconnected = []
        async with self._lock:
            for conn in self.active_connections:
                try:
                    await conn.send_text(msg)
                except Exception:
                    disconnected.append(conn)

            for conn in disconnected:
                self.active_connections.remove(conn)


manager = ConnectionManager()
