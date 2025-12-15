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

    def test_database_disabled_by_default(self, monkeypatch):
        """Test that database is disabled by default."""
        monkeypatch.delenv("USE_CHARACTER_DATABASE", raising=False)

        adapter = CharacterStorageAdapter()

        assert adapter.use_database is False
        assert adapter.repository is None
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

    @pytest.mark.skip(reason="Storage adapter uses methods not yet implemented in repository")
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

        # Verify in database
        profile = adapter.repository.get_profile_sync(char_id)
        assert profile is not None
        assert profile.name == "DB Test Character"

    @pytest.mark.skip(reason="Storage adapter uses methods not yet implemented in repository")
    def test_load_character_database_first(self, monkeypatch, test_campaign_storage, db_session):
        """Test that database is tried first when loading."""
        monkeypatch.setenv("USE_CHARACTER_DATABASE", "true")

        adapter = CharacterStorageAdapter()

        # Save to both disk and database
        char_data = {
            "character_id": f"test_char_{uuid.uuid4().hex[:8]}",
            "name": "DB First Test",
            "character_class": "Rogue",
        }

        char_id = adapter.save_character(char_data, user_id="test_user")

        # Load should come from database
        loaded = adapter.load_character(char_id)
        assert loaded is not None
        assert loaded["name"] == "DB First Test"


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
