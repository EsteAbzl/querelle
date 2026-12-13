"""Comptes de démo, partagés par les commandes de seed d'auth et de chat.

Développement uniquement. Les id sont fixes : chat les enregistre comme membres,
auth comme comptes ; les deux seeds doivent donc donner les mêmes.
"""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class DemoUser:
    id: UUID
    username: str

    @property
    def google_sub(self) -> str:
        """Identifiant du compte dans auth. Un compte de démo jetable a "demo:<uuid>"."""
        return f"demo:{self.username}"


ALICE = DemoUser(UUID("00000000-0000-7000-8000-00000000a11c"), "alice")
BOB = DemoUser(UUID("00000000-0000-7000-8000-000000000b0b"), "bob")
DEMO_USERS = (ALICE, BOB)
