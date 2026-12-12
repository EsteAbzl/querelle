from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


# user_id et author_id viennent du JWT : pas de clé étrangère vers auth_db (ADR-0007).


class Server(Base):
    __tablename__ = "servers"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.uuidv7())
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'user')", name="memberships_role_check"),
        # Un seul admin par serveur : celui qui l'a créé.
        Index(
            "one_admin_per_server",
            "server_id",
            unique=True,
            postgresql_where=text("role = 'admin'"),
        ),
    )

    server_id: Mapped[UUID] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    # index : pour lister les serveurs d'un utilisateur.
    user_id: Mapped[UUID] = mapped_column(primary_key=True, index=True)
    # Copie du pseudo du JWT, pour afficher les membres sans appeler auth.
    username: Mapped[str]
    role: Mapped[str]
    joined_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Invite(Base):
    __tablename__ = "invites"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.uuidv7())
    server_id: Mapped[UUID] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(unique=True)
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class Channel(Base):
    __tablename__ = "channels"
    __table_args__ = (
        UniqueConstraint("server_id", "name"),
        # Cible de la clé étrangère des messages : (channel, serveur du channel).
        UniqueConstraint("id", "server_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.uuidv7())
    server_id: Mapped[UUID] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        # Un message est forcément dans un channel de son serveur (ADR-0007).
        ForeignKeyConstraint(
            ["channel_id", "server_id"],
            ["channels.id", "channels.server_id"],
            ondelete="CASCADE",
        ),
        # Historique d'un channel, du plus récent au plus ancien (UUIDv7 = ordre d'écriture).
        Index("ix_messages_channel_id_id", "channel_id", text("id DESC")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.uuidv7())
    server_id: Mapped[UUID]
    channel_id: Mapped[UUID]
    author_id: Mapped[UUID]
    # Pseudo au moment de l'écriture : un changement de pseudo ne le modifie pas.
    author_username: Mapped[str]
    content: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Suppression logique : le message reste, marqué supprimé.
    deleted_at: Mapped[datetime | None]
