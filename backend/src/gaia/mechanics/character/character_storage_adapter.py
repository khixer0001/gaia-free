"""Hybrid character storage adapter supporting both disk and database storage.

This adapter provides a unified interface for character storage that can:
1. Use disk-only storage (current default)
2. Use database storage with disk fallback (feature-flagged)

The adapter is controlled by the USE_CHARACTER_DATABASE environment variable.
"""

import logging
import os
import uuid
from typing import Any, Dict, Optional

from gaia.mechanics.character.character_storage import CharacterStorage
from gaia.models.character.character_profile import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.enums import CharacterType

logger = logging.getLogger(__name__)


class CharacterStorageAdapter:
    """Hybrid storage adapter for character data.

    Provides a unified interface that can use either:
    - Disk-only storage (CharacterStorage)
    - Database storage (CharacterRepository) with disk fallback

    Controlled by USE_CHARACTER_DATABASE environment variable.
    """

    def __init__(self):
        """Initialize the storage adapter based on feature flag."""
        self.use_database = self._check_database_enabled()
        self.disk_storage = CharacterStorage()
        self.repository = None

        if self.use_database:
            try:
                from gaia.infra.storage.character_repository import CharacterRepository
                self.repository = CharacterRepository()
                logger.info("CharacterStorageAdapter initialized with database support")
            except Exception as e:
                logger.warning(f"Failed to initialize database repository, falling back to disk: {e}")
                self.use_database = False
                self.repository = None
        else:
            logger.debug("CharacterStorageAdapter initialized in disk-only mode")

    def _check_database_enabled(self) -> bool:
        """Check if database storage is enabled via environment variable."""
        env_value = os.getenv("USE_CHARACTER_DATABASE", "false")
        return env_value.lower() == "true"

    def _parse_uuid(self, value: Optional[str]) -> Optional[uuid.UUID]:
        """Parse a string to UUID, returning None if invalid.

        Args:
            value: String to parse as UUID

        Returns:
            UUID object or None if parsing fails
        """
        if value is None:
            return None
        try:
            return uuid.UUID(value)
        except (ValueError, TypeError):
            return None

    def save_character(
        self,
        character_data: Dict[str, Any],
        character_id: Optional[str] = None,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
    ) -> str:
        """Save a character to storage.

        In database mode, saves to both database and disk for redundancy.
        In disk-only mode, saves only to disk.

        Args:
            character_data: Character data dictionary
            character_id: Optional existing character ID
            user_id: Optional user ID who owns this character
            user_email: Optional user email

        Returns:
            The character ID used for storage
        """
        # Get or generate character ID
        final_id = character_id or character_data.get("character_id")
        if not final_id:
            from gaia.mechanics.character.character_info_generator import CharacterInfoGenerator
            generator = CharacterInfoGenerator()
            final_id = generator.generate_character_id(character_data)

        # Always save to disk for redundancy
        disk_id = self.disk_storage.save_character(character_data, character_id=final_id)

        # If database is enabled, also save to database
        if self.use_database and self.repository:
            try:
                self._save_to_database(character_data, final_id, user_id, user_email)
            except Exception as e:
                logger.warning(f"Failed to save character {final_id} to database: {e}")
                # Continue - disk save succeeded

        return disk_id

    def _save_to_database(
        self,
        character_data: Dict[str, Any],
        character_id: str,
        user_id: Optional[str],
        user_email: Optional[str],
    ) -> None:
        """Save character to database.

        Args:
            character_data: Character data dictionary
            character_id: Character identifier
            user_id: Optional user ID
            user_email: Optional user email
        """
        # Check if profile already exists
        existing = None
        try:
            existing = self.repository.get_profile_by_external_id_sync(character_id)
        except Exception:
            pass

        # Create dataclass from dict
        profile = CharacterProfileDataclass(
            character_id=character_id,
            name=character_data.get("name", "Unknown"),
            character_type=CharacterType(character_data.get("character_type", "npc")),
            race=character_data.get("race", "human"),
            character_class=character_data.get("character_class", "adventurer"),
            base_level=character_data.get("level", 1),
            voice_id=character_data.get("voice_id"),
            voice_settings=character_data.get("voice_settings"),
            portrait_url=character_data.get("portrait_url"),
            portrait_path=character_data.get("portrait_path"),
            gender=character_data.get("gender"),
            backstory=character_data.get("backstory", ""),
            description=character_data.get("description", ""),
            appearance=character_data.get("appearance", ""),
        )

        if existing:
            # Update existing profile
            self.repository.update_profile_sync(existing.character_id, profile)
            logger.debug(f"Updated character {character_id} in database")
        else:
            # Create new profile
            self.repository.create_profile_sync(profile, user_id, user_email)
            logger.debug(f"Created character {character_id} in database")

    def load_character(self, character_id: str) -> Optional[Dict[str, Any]]:
        """Load a character from storage.

        In database mode, tries database first, falls back to disk.
        In disk-only mode, loads from disk.

        Args:
            character_id: Character identifier

        Returns:
            Character data dictionary or None if not found
        """
        # Try database first if enabled
        if self.use_database and self.repository:
            try:
                profile = self.repository.get_profile_by_external_id_sync(character_id)
                if profile:
                    return self._profile_to_dict(profile)
            except Exception as e:
                logger.warning(f"Failed to load character {character_id} from database: {e}")
                # Fall through to disk

        # Load from disk
        return self.disk_storage.load_character(character_id)

    def _profile_to_dict(self, profile) -> Dict[str, Any]:
        """Convert a database profile to dictionary format.

        Args:
            profile: CharacterProfile ORM model

        Returns:
            Character data dictionary
        """
        dataclass = profile.to_dataclass()
        return {
            "character_id": dataclass.character_id,
            "name": dataclass.name,
            "character_type": dataclass.character_type.value,
            "race": dataclass.race,
            "character_class": dataclass.character_class,
            "level": dataclass.base_level,
            "voice_id": dataclass.voice_id,
            "voice_settings": dataclass.voice_settings,
            "portrait_url": dataclass.portrait_url,
            "portrait_path": dataclass.portrait_path,
            "gender": dataclass.gender,
            "backstory": dataclass.backstory,
            "description": dataclass.description,
            "appearance": dataclass.appearance,
        }

    def list_characters(self) -> list:
        """List all available characters.

        Returns:
            List of character summaries
        """
        # For now, delegate to disk storage
        # TODO: Add database listing when needed
        return self.disk_storage.list_characters()

    def link_character_to_campaign(self, character_id: str, campaign_id: str) -> bool:
        """Link a character to a campaign.

        Args:
            character_id: Character identifier
            campaign_id: Campaign identifier

        Returns:
            True if successful
        """
        # Delegate to disk storage
        return self.disk_storage.link_character_to_campaign(character_id, campaign_id)

    def get_campaign_characters(self, campaign_id: str) -> list:
        """Get all character IDs associated with a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            List of character IDs
        """
        # Delegate to disk storage
        return self.disk_storage.get_campaign_characters(campaign_id)
