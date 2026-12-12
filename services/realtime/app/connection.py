"""Une connexion WebSocket d'un client, de l'ouverture à la fermeture."""

import asyncio
import json
import logging
import time
import uuid
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from querelle_common.auth import InvalidToken, KeysUnavailable
from querelle_common.logs import request_id_var

from app.hub import Hub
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

# Messages en attente d'envoi au-delà desquels le client est jugé trop lent.
OUTBOX_SIZE = 256


class ClientConnection:
    def __init__(
        self,
        websocket: WebSocket,
        checker: TokenChecker,
        hub: Hub,
        *,
        auth_timeout: float,
    ) -> None:
        self.websocket = websocket
        self.user: AuthenticatedUser | None = None
        self._checker = checker
        self._hub = hub
        self._auth_timeout = auth_timeout
        # Tout ce qu'on envoie passe par cette file, vidée par une seule tâche :
        # l'ordre est garanti et un client lent ne bloque pas les autres.
        self._outbox: asyncio.Queue[str] = asyncio.Queue(maxsize=OUTBOX_SIZE)
        self._stop_code: CloseCode | None = None  # fermeture demandée par stop()
        self._serving: asyncio.Task | None = None  # tâche qui dialogue avec le client

    def send_json(self, message: dict[str, Any]) -> None:
        self.send_text(json.dumps(message))

    def send_text(self, raw: str) -> None:
        """Dépose un message à envoyer, sans attendre."""
        if self._stop_code is not None:
            return
        try:
            self._outbox.put_nowait(raw)
        except asyncio.QueueFull:
            logger.warning("ws_slow_client", extra={"fields": self._user_field()})
            self.stop(CloseCode.TRY_AGAIN_LATER)

    def stop(self, code: CloseCode) -> None:
        """Demande la fermeture de la connexion avec ce code, sans attendre.

        Interrompt le dialogue (attente d'un message, abonnement en cours...)
        en annulant sa tâche ; run() reconnaît cette annulation et ferme.
        """
        if self._stop_code is not None:
            return
        self._stop_code = code
        if self._serving is not None:
            self._serving.cancel()

    async def run(self) -> None:
        # Un identifiant par connexion : tous ses logs portent le même request_id.
        request_id_var.set(str(uuid.uuid4()))
        await self.websocket.accept()
        writer = asyncio.create_task(self._write())
        try:
            code = await self._serve_until_stopped()
        except WebSocketDisconnect as disconnect:
            self._log_closed(disconnect.code, by="client")
            return
        finally:
            await self._hub.leave(self)
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)
        await self._close(code)

    async def _write(self) -> None:
        while True:
            raw = await self._outbox.get()
            try:
                await self.websocket.send_text(raw)
            except (RuntimeError, WebSocketDisconnect, OSError):
                return  # client parti : la lecture s'en apercevra

    async def _serve_until_stopped(self) -> CloseCode:
        task = asyncio.current_task()
        assert task is not None
        self._serving = task
        try:
            code = await self._serve()
            # stop() appelé par cette tâche même, juste avant de finir :
            # l'annulation n'a pas encore eu lieu, on la retire.
            if self._stop_code is not None and task.cancelling():
                task.uncancel()
                return self._stop_code
            return code
        except asyncio.CancelledError:
            # Annulation venue de stop() : on ferme avec son code. Toute autre
            # annulation (arrêt du service) continue son chemin.
            if self._stop_code is None or task.uncancel() > 0:
                raise
            return self._stop_code
        finally:
            self._serving = None  # le nettoyage qui suit ne doit plus être annulé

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
        self._hub.connect(self)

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
            self.send_json(error("bad_request"))
            return None
        match message:
            case Auth(token=token):
                return await self._authenticate(token)
            case Subscribe(server_id=server_id):
                await self._hub.subscribe(self, server_id)
            case Unsubscribe(server_id=server_id):
                await self._hub.unsubscribe(self, server_id)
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
        renewal = self.user is not None
        self.user = user
        event = "ws_reauthenticated" if renewal else "ws_authenticated"
        logger.info(event, extra={"fields": {"user_id": str(user.user_id)}})
        if renewal:
            # Filet de sécurité si un member.removed a été perdu (ADR-0010).
            await self._hub.recheck(self)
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
        logger.info(
            "ws_closed",
            extra={"fields": {"code": int(code), "by": by, **self._user_field()}},
        )

    def _user_field(self) -> dict[str, str | None]:
        return {"user_id": str(self.user.user_id) if self.user else None}
