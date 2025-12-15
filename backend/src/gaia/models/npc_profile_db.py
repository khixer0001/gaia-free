"""SQLAlchemy model for NPC profiles in PostgreSQL."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID

from db.src.base import BaseModel
from gaia.models.character.npc_profile import NpcProfile as NpcProfileDataclass
from gaia.models.character.enums import CharacterRole, CharacterCapability


class NpcProfile(BaseModel):
    """SQLAlchemy model for NPC profiles stored in PostgreSQL.

    Maps to game.npc_profiles table. Lightweight NPC records for tracking
    NPCs that don't need full character sheets.
    """

    __tablename__ = "npc_profiles"
    __table_args__ = {"schema": "game"}

    # Primary key
    npc_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # External identifier
    external_npc_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )

    # Core identity
    display_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="npc_support")
    description: Mapped[Optional[str]] = mapped_column(Text)

    # Classification
    tags: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    relationships: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    notes: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    # Capabilities
    capabilities: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_full_sheet: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Optional link to full character profile
    character_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("game.character_profiles.character_id", ondelete="SET NULL"),
        nullable=True,
    )

    # Campaign association (optional)
    campaign_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("game.campaigns.campaign_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Ownership
    created_by_user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_by_email: Mapped[Optional[str]] = mapped_column(String(255))

    # Soft delete
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    @classmethod
    def from_dataclass(
        cls,
        npc: NpcProfileDataclass,
        user_id: str,
        user_email: Optional[str] = None,
        campaign_uuid: Optional[uuid.UUID] = None,
    ) -> "NpcProfile":
        """Create NpcProfile ORM from NpcProfile dataclass.

        Args:
            npc: NpcProfile dataclass
            user_id: User ID who created this NPC
            user_email: Email of the creating user
            campaign_uuid: Optional campaign UUID

        Returns:
            NpcProfile SQLAlchemy model
        """
        return cls(
            external_npc_id=npc.npc_id,
            display_name=npc.display_name,
            role=npc.role.value if isinstance(npc.role, CharacterRole) else npc.role,
            description=npc.description,
            tags=list(npc.tags or []),
            relationships=dict(npc.relationships or {}),
            notes=list(npc.notes or []),
            capabilities=int(npc.capabilities) if isinstance(npc.capabilities, CharacterCapability) else npc.capabilities,
            has_full_sheet=npc.has_full_sheet,
            campaign_id=campaign_uuid,
            created_by_user_id=user_id,
            created_by_email=user_email,
        )

    def to_dataclass(self) -> NpcProfileDataclass:
        """Convert to NpcProfile dataclass.

        Returns:
            NpcProfile dataclass
        """
        role = CharacterRole(self.role) if self.role else CharacterRole.NPC_SUPPORT
        capabilities = CharacterCapability(self.capabilities)

        return NpcProfileDataclass(
            npc_id=self.external_npc_id,
            display_name=self.display_name,
            role=role,
            description=self.description or "",
            tags=list(self.tags or []),
            relationships=dict(self.relationships or {}),
            notes=list(self.notes or []),
            capabilities=capabilities,
            has_full_sheet=self.has_full_sheet,
        )

    def soft_delete(self) -> None:
        """Mark NPC as deleted (soft delete)."""
        self.is_deleted = True
        self.deleted_at = datetime.now(timezone.utc)

    def restore(self) -> None:
        """Restore a soft-deleted NPC."""
        self.is_deleted = False
        self.deleted_at = None

    def __repr__(self) -> str:
        return (
            f"<NpcProfile(npc_id={self.npc_id}, "
            f"display_name='{self.display_name}', external_id='{self.external_npc_id}')>"
        )
