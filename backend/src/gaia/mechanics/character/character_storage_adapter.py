"""Hybrid character storage adapter supporting both disk and database storage.

This adapter provides a unified interface for character storage that can:
1. Use disk-only storage (current default)
2. Use database storage with disk fallback (feature-flagged)

The adapter is controlled by the USE_CHARACTER_DATABASE environment variable.
"""

import logging
import os
import uuid
from pathlib import Path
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
        env_value = os.getenv("USE_CHARACTER_DATABASE", "true")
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
        campaign_uuid: Optional[uuid.UUID] = None,
    ) -> str:
        """Save a character to storage.

        In database mode, saves to both database and disk for redundancy.
        In disk-only mode, saves only to disk.

        Args:
            character_data: Character data dictionary
            character_id: Optional existing character ID
            user_id: Optional user ID who owns this character
            user_email: Optional user email
            campaign_uuid: Optional campaign UUID for creating campaign instance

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
                self._save_to_database(
                    character_data, final_id, user_id, user_email, campaign_uuid
                )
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
        campaign_uuid: Optional[uuid.UUID] = None,
    ) -> Optional[uuid.UUID]:
        """Save character to database.

        Args:
            character_data: Character data dictionary
            character_id: Character identifier
            user_id: Optional user ID
            user_email: Optional user email
            campaign_uuid: Optional campaign UUID for creating campaign instance

        Returns:
            The database UUID of the character profile, or None on failure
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

        profile_uuid: Optional[uuid.UUID] = None

        if existing:
            # Update existing profile
            self.repository.update_profile_sync(existing.character_id, profile)
            profile_uuid = existing.character_id
            logger.debug(f"Updated character {character_id} in database")
        else:
            # Create new profile
            profile_uuid = self.repository.create_profile_sync(profile, user_id, user_email)
            logger.debug(f"Created character {character_id} in database (UUID: {profile_uuid})")

        # Create campaign instance if campaign UUID provided
        if campaign_uuid and profile_uuid:
            self._ensure_campaign_instance(
                character_id=character_id,
                profile_uuid=profile_uuid,
                campaign_uuid=campaign_uuid,
                character_data=character_data,
            )

        # Create NPC profile if this is a hostile/NPC character
        is_hostile = character_data.get("hostile", False)
        is_npc_type = character_data.get("character_type") == "npc"
        if (is_hostile or is_npc_type) and profile_uuid:
            self._ensure_npc_profile(
                character_id=character_id,
                profile_uuid=profile_uuid,
                character_data=character_data,
                user_id=user_id,
                user_email=user_email,
                campaign_uuid=campaign_uuid,
            )

        return profile_uuid

    def _ensure_campaign_instance(
        self,
        character_id: str,
        profile_uuid: uuid.UUID,
        campaign_uuid: uuid.UUID,
        character_data: Dict[str, Any],
    ) -> None:
        """Create CharacterCampaignInstance if not exists.

        Args:
            character_id: External character ID
            profile_uuid: Database UUID of character profile
            campaign_uuid: Database UUID of campaign
            character_data: Character data for instance fields
        """
        from gaia.models.character.character_info import CharacterInfo
        from gaia.models.character.enums import (
            CharacterStatus,
            CharacterRole,
            CharacterCapability,
        )

        # Check if instance already exists
        try:
            existing = self.repository.get_instance_sync(profile_uuid, campaign_uuid)
            if existing:
                logger.debug(
                    f"Campaign instance already exists for character {character_id} "
                    f"in campaign {campaign_uuid}"
                )
                return
        except Exception:
            pass

        # Build CharacterInfo for instance creation
        char_info = CharacterInfo(
            character_id=character_id,
            name=character_data.get("name", "Unknown"),
            character_class=character_data.get("character_class", "adventurer"),
            level=character_data.get("level", 1),
            race=character_data.get("race", "human"),
            hit_points_current=character_data.get("hit_points_current", 10),
            hit_points_max=character_data.get("hit_points_max", 10),
            armor_class=character_data.get("armor_class", 10),
            status=CharacterStatus(character_data.get("status", "healthy")),
            location=character_data.get("location", ""),
            character_type=character_data.get("character_type", "player"),
            character_role=CharacterRole(
                character_data.get("character_role", CharacterRole.PLAYER.value)
            ),
            capabilities=CharacterCapability(
                character_data.get("capabilities", CharacterCapability.COMBAT.value)
            ),
            hostile=character_data.get("hostile", False),
            initiative_modifier=character_data.get("initiative_modifier", 0),
            strength=character_data.get("strength", 10),
            dexterity=character_data.get("dexterity", 10),
            constitution=character_data.get("constitution", 10),
            intelligence=character_data.get("intelligence", 10),
            wisdom=character_data.get("wisdom", 10),
            charisma=character_data.get("charisma", 10),
        )

        try:
            self.repository.create_instance_sync(char_info, profile_uuid, campaign_uuid)
            logger.info(
                f"Created campaign instance for character {character_id} "
                f"in campaign {campaign_uuid}"
            )
        except ValueError as e:
            # Instance already exists (race condition)
            logger.debug(f"Campaign instance creation skipped: {e}")
        except Exception as e:
            logger.warning(
                f"Failed to create campaign instance for {character_id}: {e}"
            )

    def _ensure_npc_profile(
        self,
        character_id: str,
        profile_uuid: uuid.UUID,
        character_data: Dict[str, Any],
        user_id: Optional[str],
        user_email: Optional[str],
        campaign_uuid: Optional[uuid.UUID],
    ) -> None:
        """Create NpcProfile record for hostile/NPC characters.

        Args:
            character_id: External character ID
            profile_uuid: Database UUID of character profile
            character_data: Character data dictionary
            user_id: Optional user ID for ownership
            user_email: Optional user email for ownership
            campaign_uuid: Optional campaign UUID
        """
        from gaia.models.character.enums import CharacterRole, CharacterCapability
        from gaia.models.npc_profile_db import NpcProfile
        from db.src.connection import db_manager
        from sqlalchemy import select

        try:
            db_manager.initialize()
            with db_manager.get_sync_session() as session:
                # Check if NPC profile already exists
                stmt = select(NpcProfile).where(
                    NpcProfile.external_npc_id == character_id
                )
                existing = session.execute(stmt).scalar_one_or_none()

                if existing:
                    # Link to character profile if not already linked
                    if existing.character_profile_id is None:
                        existing.character_profile_id = profile_uuid
                        session.commit()
                        logger.debug(
                            f"Linked existing NPC profile {character_id} to "
                            f"character profile {profile_uuid}"
                        )
                    return

                # Determine role
                role = CharacterRole.NPC_COMBATANT
                if character_data.get("character_role"):
                    try:
                        role = CharacterRole(character_data["character_role"])
                    except (ValueError, KeyError):
                        pass

                # Create new NPC profile
                npc_profile = NpcProfile(
                    external_npc_id=character_id,
                    display_name=character_data.get("name", "Unknown"),
                    role=role.value,
                    description=character_data.get("description", ""),
                    tags=["hostile"] if character_data.get("hostile") else [],
                    capabilities=int(CharacterCapability.COMBAT),
                    has_full_sheet=True,  # We have full character profile
                    character_profile_id=profile_uuid,
                    campaign_id=campaign_uuid,
                    created_by_user_id=user_id or "system",
                    created_by_email=user_email,
                )
                session.add(npc_profile)
                session.commit()
                logger.info(
                    f"Created NPC profile for hostile character {character_id}"
                )
        except Exception as e:
            logger.warning(f"Failed to create NPC profile for {character_id}: {e}")

    def load_character(
        self,
        character_id: str,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        campaign_uuid: Optional[uuid.UUID] = None,
        migrate_to_db: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Load a character from storage.

        In database mode, tries database first, falls back to disk.
        If migrate_to_db is True and a disk record exists without a DB record,
        the character will be eagerly migrated to the database.

        Args:
            character_id: Character identifier
            user_id: Optional user ID for migration ownership
            user_email: Optional user email for migration ownership
            campaign_uuid: Optional campaign UUID for migration campaign instance
            migrate_to_db: Whether to migrate disk-only records to DB (default True)

        Returns:
            Character data dictionary or None if not found
        """
        # Try database first if enabled
        if self.use_database and self.repository:
            try:
                # get_profile_by_external_id_sync returns UUID, need full profile
                profile_uuid = self.repository.get_profile_by_external_id_sync(character_id)
                if profile_uuid:
                    profile = self.repository.get_profile_by_uuid_sync(profile_uuid)
                    if profile:
                        return self._profile_to_dict(profile)
            except Exception as e:
                logger.warning(f"Failed to load character {character_id} from database: {e}")
                # Fall through to disk

        # Load from disk
        disk_data = self.disk_storage.load_character(character_id)

        # Eager migration: if found on disk but not in DB, migrate to DB
        if disk_data and migrate_to_db and self.use_database and self.repository:
            self._migrate_disk_to_database(
                disk_data, character_id, user_id, user_email, campaign_uuid
            )

        return disk_data

    def _migrate_disk_to_database(
        self,
        character_data: Dict[str, Any],
        character_id: str,
        user_id: Optional[str],
        user_email: Optional[str],
        campaign_uuid: Optional[uuid.UUID],
    ) -> None:
        """Migrate a disk-only character to the database.

        This is called during load when a character exists on disk but not in DB.
        Creates a new DB profile and optionally a campaign instance.

        Args:
            character_data: Character data from disk
            character_id: Character identifier
            user_id: Optional user ID for ownership
            user_email: Optional user email for ownership
            campaign_uuid: Optional campaign UUID for campaign instance
        """
        try:
            profile_uuid = self._save_to_database(
                character_data, character_id, user_id, user_email, campaign_uuid
            )
            if profile_uuid:
                logger.info(
                    f"Migrated legacy character {character_id} to database "
                    f"(UUID: {profile_uuid})"
                )
        except Exception as e:
            logger.warning(f"Failed to migrate character {character_id} to database: {e}")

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

    def load_campaign_characters(
        self,
        campaign_id: str,
        campaign_path: Optional[Path] = None,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        campaign_uuid: Optional[uuid.UUID] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Load all characters for a campaign.

        When database mode is enabled, this will eagerly migrate any disk-only
        characters to the database for backward compatibility with legacy campaigns.

        Args:
            campaign_id: Campaign identifier
            campaign_path: Optional path to campaign character directory
            user_id: Optional user ID for migration ownership
            user_email: Optional user email for migration ownership
            campaign_uuid: Optional campaign UUID for migration campaign instances

        Returns:
            Dictionary of character_id -> character_data
        """
        # Load from disk storage
        characters = self.disk_storage.load_campaign_characters(campaign_id, campaign_path)

        # Eagerly migrate disk characters to DB if database mode is enabled
        if characters and self.use_database and self.repository:
            for char_id, char_data in characters.items():
                try:
                    # Check if already in DB
                    existing = self.repository.get_profile_by_external_id_sync(char_id)
                    if not existing:
                        # Migrate to DB
                        self._migrate_disk_to_database(
                            char_data, char_id, user_id, user_email, campaign_uuid
                        )
                except Exception as e:
                    logger.warning(
                        f"Failed to check/migrate character {char_id} during "
                        f"campaign load: {e}"
                    )

        return characters

    def persist_campaign_characters(
        self,
        campaign_id: str,
        characters: Dict[str, Any],
        campaign_path: Optional[Path] = None,
    ) -> list:
        """Persist all characters for a campaign.

        Args:
            campaign_id: Campaign identifier
            characters: Dictionary of character_id -> character_data
            campaign_path: Optional path to campaign character directory

        Returns:
            List of character IDs that were persisted
        """
        # Delegate to disk storage for now
        # TODO: Add database persistence when needed
        return self.disk_storage.persist_campaign_characters(
            campaign_id, characters, campaign_path
        )

    def load_pregenerated_characters(self) -> list:
        """Load pre-generated character templates.

        Returns:
            List of pre-generated character data
        """
        return self.disk_storage.load_pregenerated_characters()

    def load_pregenerated_campaigns(self) -> list:
        """Load pre-generated campaign templates.

        Returns:
            List of pre-generated campaign data
        """
        return self.disk_storage.load_pregenerated_campaigns()
