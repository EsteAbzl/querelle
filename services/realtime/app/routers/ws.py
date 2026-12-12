from fastapi import APIRouter, WebSocket

from app.config import settings
from app.connection import ClientConnection

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    connection = ClientConnection(
        websocket,
        websocket.app.state.token_checker,
        websocket.app.state.hub,
        auth_timeout=settings.auth_timeout,
    )
    await connection.run()
