"""Une connexion WebSocket d'un client, de l'ouverture à la fermeture."""

import asyncio
import logging
import time
import uuid

from fastapi import WebSocket, WebSocketDisconnect
from querelle_common.auth import InvalidToken, KeysUnavailable
from querelle_common.logs import request_id_var

from app.protocol import (
    Auth,
    BadMessage,
    CloseCode,
    Subscribe,
    Unsubscribe,
    error,
    parse_client_message,
)
from app.tokens import AuthenticatedUser, TokenChecker

logger = logging.getLogger(__name__)


class ClientConnection:
    def __init__(
        self, websocket: WebSocket, checker: TokenChecker, *, auth_timeout: float
    ) -> None:
        self.websocket = websocket
        self.user: AuthenticatedUser | None = None
        self._checker = checker
        self._auth_timeout = auth_timeout

    async def run(self) -> None:
        # Un identifiant par connexion : tous ses logs portent le même request_id.
        request_id_var.set(str(uuid.uuid4()))
        await self.websocket.accept()
        try:
            code = await self._serve()
        except WebSocketDisconnect as disconnect:
            self._log_closed(disconnect.code, by="client")
            return
        await self._close(code)

    async def _serve(self) -> CloseCode:
        """Renvoie le code avec lequel fermer la connexion."""
        try:
            async with asyncio.timeout(self._auth_timeout):
                raw = await self._receive_text()
        except TimeoutError:
            return CloseCode.AUTH_REQUIRED
        # Avant un auth valide, tout autre message ferme la connexion.
        try:
            message = parse_client_message(raw or "")
        except BadMessage:
            return CloseCode.AUTH_REQUIRED
        if not isinstance(message, Auth):
            return CloseCode.AUTH_REQUIRED
        if (code := await self._authenticate(message.token)) is not None:
            return code

        while True:
            try:
                # Le token doit être renouvelé avant son expiration.
                async with asyncio.timeout_at(self._token_deadline()):
                    raw = await self._receive_text()
            except TimeoutError:
                return CloseCode.TOKEN_EXPIRED
            if (code := await self._handle(raw)) is not None:
                return code

    async def _handle(self, raw: str | None) -> CloseCode | None:
        try:
            message = parse_client_message(raw or "")
        except BadMessage:
            await self.websocket.send_json(error("bad_request"))
            return None
        match message:
            case Auth(token=token):
                return await self._authenticate(token)
            case Subscribe(server_id=server_id) | Unsubscribe(server_id=server_id):
                # Branché à l'étape 4 (abonnements aux serveurs).
                await self.websocket.send_json(error("unavailable", server_id))
                return None

    async def _authenticate(self, token: str) -> CloseCode | None:
        try:
            user = await self._checker.check(token)
        except InvalidToken:
            return CloseCode.AUTH_REQUIRED
        except KeysUnavailable:
            return CloseCode.TRY_AGAIN_LATER
        if self.user is not None and user.user_id != self.user.user_id:
            return CloseCode.USER_CHANGED
        event = "ws_authenticated" if self.user is None else "ws_reauthenticated"
        self.user = user
        logger.info(event, extra={"fields": {"user_id": str(user.user_id)}})
        return None

    async def _receive_text(self) -> str | None:
        """Prochain message texte ; None pour un message binaire (illisible)."""
        message = await self.websocket.receive()
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000))
        return message.get("text")

    def _token_deadline(self) -> float:
        # Convertit l'heure d'expiration (horloge murale) en heure de la boucle asyncio.
        assert self.user is not None
        remaining = self.user.expires_at - time.time()
        return asyncio.get_running_loop().time() + remaining

    async def _close(self, code: CloseCode) -> None:
        try:
            await self.websocket.close(code)
        except (RuntimeError, WebSocketDisconnect):
            pass  # le client est déjà parti
        self._log_closed(code, by="server")

    def _log_closed(self, code: int, *, by: str) -> None:
        user_id = str(self.user.user_id) if self.user else None
        logger.info(
            "ws_closed",
            extra={"fields": {"code": int(code), "by": by, "user_id": user_id}},
        )
