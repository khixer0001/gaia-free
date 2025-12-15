"""Schema for character admin listing response."""

from typing import Optional, List, TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from gaia.models.character_db import CharacterProfile


class CharacterAdminResponse(BaseModel):
    """Response model for character listing in admin panel."""

    character_id: str  # UUID
    external_character_id: str
    name: str
    character_type: str  # player/npc/creature
    race: str
    character_class: str
    base_level: int
    portrait_url: Optional[str]
    created_by_email: Optional[str]
    is_deleted: bool
    created_at: Optional[str]
    campaign_count: int  # Number of campaigns this character appears in
    user_count: int  # Number of users associated
    campaign_names: List[str]  # Names of associated campaigns
    has_portrait: bool  # Whether character has a portrait

    @staticmethod
    def from_model(
        profile: "CharacterProfile",
        campaign_count: int = 0,
        user_count: int = 0,
        campaign_names: Optional[List[str]] = None,
    ) -> "CharacterAdminResponse":
        return CharacterAdminResponse(
            character_id=str(profile.character_id),
            external_character_id=profile.external_character_id,
            name=profile.name,
            character_type=profile.character_type,
            race=profile.race,
            character_class=profile.character_class,
            base_level=profile.base_level,
            portrait_url=profile.portrait_url,
            created_by_email=profile.created_by_email,
            is_deleted=profile.is_deleted,
            created_at=profile.created_at.isoformat() if profile.created_at else None,
            campaign_count=campaign_count,
            user_count=user_count,
            campaign_names=campaign_names or [],
            has_portrait=profile.portrait_url is not None,
        )
