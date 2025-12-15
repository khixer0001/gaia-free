"""Schema for character update request."""

from typing import Optional, List

from pydantic import BaseModel


class CharacterUpdateRequest(BaseModel):
    """Request model for updating character profile fields."""

    # Core identity
    name: Optional[str] = None
    race: Optional[str] = None
    character_class: Optional[str] = None
    base_level: Optional[int] = None
    character_type: Optional[str] = None

    # Voice
    voice_id: Optional[str] = None
    voice_archetype: Optional[str] = None

    # Visual
    portrait_url: Optional[str] = None
    gender: Optional[str] = None
    age_category: Optional[str] = None
    build: Optional[str] = None
    height_description: Optional[str] = None
    facial_expression: Optional[str] = None
    facial_features: Optional[str] = None
    attire: Optional[str] = None
    primary_weapon: Optional[str] = None
    distinguishing_feature: Optional[str] = None
    background_setting: Optional[str] = None
    pose: Optional[str] = None

    # Descriptions
    backstory: Optional[str] = None
    description: Optional[str] = None
    appearance: Optional[str] = None
    visual_description: Optional[str] = None

    # Personality (arrays)
    personality_traits: Optional[List[str]] = None
    bonds: Optional[List[str]] = None
    flaws: Optional[List[str]] = None

    # Ability scores
    strength: Optional[int] = None
    dexterity: Optional[int] = None
    constitution: Optional[int] = None
    intelligence: Optional[int] = None
    wisdom: Optional[int] = None
    charisma: Optional[int] = None


class AddUserAssociationRequest(BaseModel):
    """Request model for adding a user association to a character."""

    user_id: str
    user_email: Optional[str] = None
    role: str = "viewer"  # owner, editor, viewer
