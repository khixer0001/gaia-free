"""Schema for character statistics response."""

from typing import Dict, List

from pydantic import BaseModel


class CharacterStatsResponse(BaseModel):
    """Response model for character statistics in admin panel."""

    total_characters: int
    characters_by_type: Dict[str, int]  # player/npc/creature counts
    characters_by_class: Dict[str, int]
    characters_by_race: Dict[str, int]
    deleted_characters: int
    characters_with_portraits: int
    characters_with_campaigns: int
    available_campaigns: List[str]  # Unique campaign names for filter dropdown
