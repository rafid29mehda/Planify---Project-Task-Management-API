import uuid
import asyncio
import logging
import json
from collections import defaultdict
from typing import Dict, List

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from jose import JWTError

from app.core.security import decode_token, ACCESS_TOKEN_TYPE
from app.db.session import AsyncSessionLocal
from app.repositories.project_repository import ProjectRepository

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger("taskflow.websocket")

PING_INTERVAL = 30  # seconds


class ConnectionManager:
    """Manages WebSocket connections grouped by project room."""

    def __init__(self):
        self._rooms: Dict[str, List[WebSocket]] = defaultdict(list)

    async def connect(self, project_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[project_id].append(websocket)
        logger.info(f"WS connected: project={project_id}, total={len(self._rooms[project_id])}")

    def disconnect(self, project_id: str, websocket: WebSocket) -> None:
        if project_id in self._rooms:
            try:
                self._rooms[project_id].remove(websocket)
            except ValueError:
                pass
            if not self._rooms[project_id]:
                del self._rooms[project_id]
        logger.info(f"WS disconnected: project={project_id}")

    async def broadcast_to_project(self, project_id: str, message: dict) -> None:
        connections = list(self._rooms.get(project_id, []))
        dead_connections = []
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead_connections.append(ws)
        for ws in dead_connections:
            self.disconnect(project_id, ws)

    def get_active_count(self, project_id: str) -> int:
        return len(self._rooms.get(project_id, []))


async def _authenticate_websocket(token: str) -> str | None:
    """Validate JWT token and return user_id, or None if invalid."""
    try:
        payload = decode_token(token)
        if payload.get("type") != ACCESS_TOKEN_TYPE:
            return None
        return payload.get("sub")
    except JWTError:
        return None


async def _verify_project_member(project_id: str, user_id: str) -> bool:
    """Check if user is a member of the project."""
    try:
        async with AsyncSessionLocal() as db:
            repo = ProjectRepository(db)
            member = await repo.get_member(uuid.UUID(project_id), uuid.UUID(user_id))
            return member is not None
    except Exception as exc:
        logger.error(f"Error verifying project membership: {exc}")
        return False


@router.websocket("/ws/projects/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    token: str = Query(..., description="JWT access token"),
):
    """
    Real-time WebSocket endpoint for project board updates.

    Connect with: ws://host/ws/projects/{project_id}?token={access_token}

    Events emitted by server:
    - task.created
    - task.updated
    - task.deleted
    - task.status_changed
    - ping (keepalive every 30s)
    """
    manager: ConnectionManager = websocket.app.state.connection_manager

    # Authenticate
    user_id = await _authenticate_websocket(token)
    if not user_id:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    # Verify project membership
    is_member = await _verify_project_member(project_id, user_id)
    if not is_member:
        await websocket.close(code=4003, reason="Not a member of this project")
        return

    await manager.connect(project_id, websocket)

    try:
        # Start keepalive ping task
        async def send_pings():
            while True:
                await asyncio.sleep(PING_INTERVAL)
                try:
                    await websocket.send_json({"event": "ping"})
                except Exception:
                    break

        ping_task = asyncio.create_task(send_pings())

        try:
            while True:
                # Keep connection alive by waiting for client messages
                # (client doesn't send anything meaningful, just heartbeats)
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            ping_task.cancel()

    finally:
        manager.disconnect(project_id, websocket)
