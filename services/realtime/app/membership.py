import asyncio
import logging
from enum import Enum
from uuid import UUID

import httpx2
from querelle_common.logs import REQUEST_ID_HEADER, request_id_var

logger = logging.getLogger(__name__)


class Membership(Enum):
    """Réponse de chat à « cet utilisateur est-il membre de ce serveur ? »."""

    MEMBER = "member"
    NOT_MEMBER = "not_member"  # -> error "forbidden" au client
    UNAVAILABLE = "unavailable"  # chat injoignable -> error "unavailable"


class MembershipClient:
    """Appelle la route interne de chat (ADR-0010). Pas de cache : chat décide."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float,
        transport: httpx2.AsyncBaseTransport | None = None,
    ):
        self._timeout = timeout
        # Un seul client pour tout le service : les connexions à chat sont réutilisées.
        self._client = httpx2.AsyncClient(
            base_url=base_url, timeout=timeout, transport=transport
        )

    async def check(self, server_id: UUID, user_id: UUID) -> Membership:
        path = f"/internal/servers/{server_id}/members/{user_id}"
        request_id = request_id_var.get()
        headers = {REQUEST_ID_HEADER: request_id} if request_id else None
        try:
            # Délai total de la requête, pas seulement de chaque étape.
            async with asyncio.timeout(self._timeout):
                response = await self._client.get(path, headers=headers)
        except (httpx2.HTTPError, TimeoutError) as error:
            return self._unavailable(server_id, user_id, repr(error))
        if response.status_code == 200:
            return Membership.MEMBER
        # 403 : pas membre ; 404 : serveur inconnu (supprimé entre-temps, par exemple).
        if response.status_code in (403, 404):
            return Membership.NOT_MEMBER
        return self._unavailable(server_id, user_id, f"status {response.status_code}")

    def _unavailable(self, server_id: UUID, user_id: UUID, error: str) -> Membership:
        logger.warning(
            "membership_check_failed",
            extra={
                "fields": {
                    "server_id": str(server_id),
                    "user_id": str(user_id),
                    "error": error,
                }
            },
        )
        return Membership.UNAVAILABLE

    async def aclose(self) -> None:
        await self._client.aclose()
