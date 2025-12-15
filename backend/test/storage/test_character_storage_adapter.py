"""Tests for CharacterStorageAdapter hybrid storage layer."""

import os
import uuid
import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

from gaia.mechanics.character.character_storage_adapter import CharacterStorageAdapter
from gaia.models.character.character_profile import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.character_info import CharacterInfo
from gaia.models.character.enums import CharacterType, CharacterStatus


class TestCharacterStorageAdapterFeatureFlag:
    """Tests for feature flag behavior."""

    def test_database_enabled_by_default(self, monkeypatch):
        """Test that database is enabled by default."""
        monkeypatch.delenv("USE_CHARACTER_DATABASE", raising=False)

        adapter = CharacterStorageAdapter()

        assert adapter.use_database is True
        assert adapter.repository is not None
        assert adapter.disk_storage is not None

    def test_database_disabled_when_false(self, monkeypatch):
        """Test that database is disabled when explicitly set to false."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")

        adapter = CharacterStorageAdapter()

        assert adapter.use_database is False
        assert adapter.repository is None

    def test_database_enabled_when_true(self, monkeypatch):
        """Test that database is enabled when set to true."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()

        assert adapter.use_database is True
        assert adapter.repository is not None

    def test_database_enabled_case_insensitive(self, monkeypatch):
        """Test that feature flag is case insensitive."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "TRUE")

        adapter = CharacterStorageAdapter()

        assert adapter.use_database is True


class TestCharacterStorageAdapterDiskOnly:
    """Tests for disk-only mode."""

    def test_save_character_disk_only(self, monkeypatch, test_campaign_storage):
        """Test saving character in disk-only mode."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")

        adapter = CharacterStorageAdapter()
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "Test Character",
            "character_class": "Fighter",
            "level": 5,
            "race": "Human",
            "hit_points_current": 40,
            "hit_points_max": 50,
            "armor_class": 16,
        }

        char_id = adapter.save_character(char_data)

        assert char_id is not None

        # Verify can load back
        loaded = adapter.load_character(char_id)
        assert loaded is not None
        assert loaded["name"] == "Test Character"

    def test_load_character_disk_only(self, monkeypatch, test_campaign_storage):
        """Test loading character in disk-only mode."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")

        adapter = CharacterStorageAdapter()
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "Load Test Character",
            "character_class": "Wizard",
        }

        char_id = adapter.save_character(char_data)
        loaded = adapter.load_character(char_id)

        assert loaded is not None
        assert loaded["name"] == "Load Test Character"
        assert loaded["character_class"] == "Wizard"

    def test_load_nonexistent_character_disk_only(self, monkeypatch, test_campaign_storage):
        """Test loading non-existent character returns None."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")

        adapter = CharacterStorageAdapter()

        loaded = adapter.load_character("nonexistent_character")
        assert loaded is None


class TestCharacterStorageAdapterDatabaseMode:
    """Tests for database mode with disk fallback."""

    def test_save_character_database_mode(self, monkeypatch, test_campaign_storage, db_session):
        """Test saving character in database mode."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "DB Test Character",
            "character_class": "Paladin",
            "level": 8,
            "race": "Dwarf",
            "character_type": "player",
            "hit_points_current": 70,
            "hit_points_max": 80,
            "armor_class": 18,
        }

        char_id = adapter.save_character(
            char_data,
            user_id="test_user",
            user_email="test@example.com",
        )

        assert char_id is not None

        # Verify in database via the repository
        # get_profile_by_external_id_sync returns UUID, use get_profile_by_uuid_sync for full model
        profile_uuid = adapter.repository.get_profile_by_external_id_sync(char_id)
        assert profile_uuid is not None
        profile = adapter.repository.get_profile_by_uuid_sync(profile_uuid)
        assert profile is not None
        assert profile.name == "DB Test Character"

    def test_load_character_database_first(self, monkeypatch, test_campaign_storage, db_session):
        """Test that database is tried first when loading."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()

        # Save to both disk and database
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "DB First Test",
            "character_class": "Rogue",
            "character_type": "player",
        }

        char_id = adapter.save_character(char_data, user_id="test_user")

        # Load should come from database
        loaded = adapter.load_character(char_id)
        assert loaded is not None
        assert loaded["name"] == "DB First Test"

    def test_save_hostile_creates_npc_profile(self, monkeypatch, test_campaign_storage, db_session):
        """Test that saving a hostile character creates an NpcProfile record."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()
        char_data = {
            "character_id": f"hostile_{uuid.uuid4().hex[:8]}",
            "name": "Angry Goblin",
            "character_class": "Monster",
            "level": 3,
            "race": "Goblin",
            "character_type": "npc",
            "hostile": True,
            "hit_points_current": 15,
            "hit_points_max": 15,
            "armor_class": 12,
        }

        char_id = adapter.save_character(
            char_data,
            user_id="test_user",
            user_email="test@example.com",
        )

        assert char_id is not None

        # Verify character profile exists
        profile_uuid = adapter.repository.get_profile_by_external_id_sync(char_id)
        assert profile_uuid is not None
        profile = adapter.repository.get_profile_by_uuid_sync(profile_uuid)
        assert profile is not None
        assert profile.name == "Angry Goblin"

        # Verify NPC profile was created (check via db_session)
        from gaia.models.npc_profile_db import NpcProfile
        from sqlalchemy import select

        stmt = select(NpcProfile).where(NpcProfile.external_npc_id == char_id)
        result = db_session.execute(stmt)
        npc_profile = result.scalar_one_or_none()
        assert npc_profile is not None
        assert npc_profile.display_name == "Angry Goblin"
        assert "hostile" in (npc_profile.tags or [])

    def test_campaign_instance_created_with_campaign_uuid(
        self, monkeypatch, test_campaign_storage, db_session
    ):
        """Test that CharacterCampaignInstance is created when campaign_uuid is provided."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        # First create a campaign in the database
        from gaia.infra.storage.campaign_repository import campaign_repository

        db_campaign = campaign_repository.get_or_create_campaign_sync(
            external_campaign_id="test_campaign_instance",
            environment="test",
            name="Test Campaign",
        )
        campaign_uuid = db_campaign.campaign_id

        adapter = CharacterStorageAdapter()
        char_data = {
            "character_id": f"camp_char_{uuid.uuid4().hex[:8]}",
            "name": "Campaign Character",
            "character_class": "Warrior",
            "level": 5,
            "race": "Human",
            "character_type": "player",
            "hit_points_current": 45,
            "hit_points_max": 45,
            "armor_class": 16,
        }

        char_id = adapter.save_character(
            char_data,
            user_id="test_user",
            user_email="test@example.com",
            campaign_uuid=campaign_uuid,
        )

        assert char_id is not None

        # Verify character profile exists
        profile_uuid = adapter.repository.get_profile_by_external_id_sync(char_id)
        assert profile_uuid is not None

        # Verify campaign instance was created (returns CharacterInfo)
        instance = adapter.repository.get_instance_sync(profile_uuid, campaign_uuid)
        assert instance is not None
        assert instance.hit_points_current == 45

    def test_legacy_migration_on_load(self, monkeypatch, test_campaign_storage, db_session):
        """Test that disk-only characters are migrated to DB when loaded."""
        # First, save a character with DB disabled
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")

        adapter_disk = CharacterStorageAdapter()
        char_data = {
            "character_id": f"legacy_char_{uuid.uuid4().hex[:8]}",
            "name": "Legacy Character",
            "character_class": "Bard",
            "level": 4,
            "race": "Elf",
            "character_type": "player",
        }

        char_id = adapter_disk.save_character(char_data)
        assert char_id is not None

        # Verify NOT in database
        assert adapter_disk.repository is None

        # Now enable DB and create a new adapter
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")
        adapter_db = CharacterStorageAdapter()

        # Verify character is not yet in DB
        profile_before = adapter_db.repository.get_profile_by_external_id_sync(char_id)
        assert profile_before is None

        # Load the character - should trigger migration
        loaded = adapter_db.load_character(char_id, user_id="migrator", migrate_to_db=True)
        assert loaded is not None
        assert loaded["name"] == "Legacy Character"

        # Verify character was migrated to DB
        profile_uuid_after = adapter_db.repository.get_profile_by_external_id_sync(char_id)
        assert profile_uuid_after is not None
        profile_after = adapter_db.repository.get_profile_by_uuid_sync(profile_uuid_after)
        assert profile_after is not None
        assert profile_after.name == "Legacy Character"


class TestCharacterStorageAdapterMethods:
    """Tests for specific adapter methods."""

    def test_parse_uuid_valid(self, monkeypatch):
        """Test parsing valid UUID."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")
        adapter = CharacterStorageAdapter()

        test_uuid = uuid.uuid4()
        result = adapter._parse_uuid(str(test_uuid))

        assert result == test_uuid

    def test_parse_uuid_invalid(self, monkeypatch):
        """Test parsing invalid UUID returns None."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")
        adapter = CharacterStorageAdapter()

        result = adapter._parse_uuid("not-a-uuid")

        assert result is None

    def test_parse_uuid_none(self, monkeypatch):
        """Test parsing None returns None."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "false")
        adapter = CharacterStorageAdapter()

        result = adapter._parse_uuid(None)

        assert result is None


class TestCharacterStorageAdapterErrorHandling:
    """Tests for error handling and graceful degradation."""

    def test_database_failure_falls_back_to_disk(self, monkeypatch, test_campaign_storage):
        """Test that database failures fall back to disk gracefully."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()

        # Mock repository to fail
        adapter.repository = Mock()
        adapter.repository.get_profile_by_external_id_sync = Mock(side_effect=Exception("DB Error"))

        # First save to disk directly
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "Fallback Test",
            "character_class": "Monk",
        }

        # Save directly to disk storage
        char_id = adapter.disk_storage.save_character(char_data)

        # Load should fall back to disk when DB fails
        loaded = adapter.load_character(char_id)

        assert loaded is not None
        assert loaded["name"] == "Fallback Test"

    def test_save_continues_when_db_fails(self, monkeypatch, test_campaign_storage):
        """Test that save continues to disk even when DB write fails."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()

        # Mock repository to fail on save
        adapter.repository = Mock()
        adapter.repository.get_profile_by_external_id_sync = Mock(side_effect=Exception("DB Error"))
        adapter.repository.create_profile_sync = Mock(side_effect=Exception("DB Error"))

        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "Error Test Character",
            "character_class": "Barbarian",
        }

        # Should not raise, and should save to disk
        char_id = adapter.save_character(char_data)

        assert char_id is not None

        # Verify saved to disk
        loaded = adapter.disk_storage.load_character(char_id)
        assert loaded is not None
        assert loaded["name"] == "Error Test Character"
