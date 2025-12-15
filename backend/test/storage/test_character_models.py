"""Tests for character ORM model conversions."""

import uuid
import pytest
from datetime import datetime, timezone

from gaia.models.character.character_profile import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.character_info import CharacterInfo
from gaia.models.character.enums import (
    CharacterType,
    CharacterStatus,
    CharacterRole,
    CharacterCapability,
    VoiceArchetype,
)
from gaia.models.character_db import CharacterProfile
from gaia.models.character_instance_db import CharacterCampaignInstance


class TestCharacterProfileModelConversion:
    """Tests for CharacterProfile ORM <-> dataclass conversions."""

    def test_from_dataclass_creates_orm_model(
        self, sample_profile_dataclass: CharacterProfileDataclass
    ):
        """Verify CharacterProfile.from_dataclass creates correct ORM model."""
        db_profile = CharacterProfile.from_dataclass(
            sample_profile_dataclass,
            created_by_user_id="user_123",
            created_by_email="user@example.com",
        )

        assert db_profile.external_character_id == sample_profile_dataclass.character_id
        assert db_profile.name == sample_profile_dataclass.name
        assert db_profile.race == sample_profile_dataclass.race
        assert db_profile.character_class == sample_profile_dataclass.character_class
        assert db_profile.base_level == sample_profile_dataclass.base_level
        assert db_profile.character_type == sample_profile_dataclass.character_type.value
        assert db_profile.voice_id == sample_profile_dataclass.voice_id
        assert db_profile.voice_settings == sample_profile_dataclass.voice_settings
        assert db_profile.voice_archetype == sample_profile_dataclass.voice_archetype.value
        assert db_profile.portrait_url == sample_profile_dataclass.portrait_url
        assert db_profile.portrait_path == sample_profile_dataclass.portrait_path
        assert db_profile.gender == sample_profile_dataclass.gender
        assert db_profile.backstory == sample_profile_dataclass.backstory
        assert db_profile.created_by_user_id == "user_123"
        assert db_profile.created_by_email == "user@example.com"

    def test_from_dataclass_without_user(
        self, sample_profile_dataclass: CharacterProfileDataclass
    ):
        """Verify system characters can be created without user."""
        db_profile = CharacterProfile.from_dataclass(
            sample_profile_dataclass,
            created_by_user_id=None,
            created_by_email=None,
        )

        assert db_profile.created_by_user_id is None
        assert db_profile.created_by_email is None

    def test_to_dataclass_converts_back(
        self, sample_profile_dataclass: CharacterProfileDataclass
    ):
        """Verify round-trip conversion preserves data."""
        db_profile = CharacterProfile.from_dataclass(
            sample_profile_dataclass,
            created_by_user_id="user_123",
            created_by_email="user@example.com",
        )

        restored = db_profile.to_dataclass()

        assert restored.character_id == sample_profile_dataclass.character_id
        assert restored.name == sample_profile_dataclass.name
        assert restored.race == sample_profile_dataclass.race
        assert restored.character_class == sample_profile_dataclass.character_class
        assert restored.base_level == sample_profile_dataclass.base_level
        assert restored.character_type == sample_profile_dataclass.character_type
        assert restored.voice_id == sample_profile_dataclass.voice_id
        assert restored.voice_settings == sample_profile_dataclass.voice_settings
        assert restored.voice_archetype == sample_profile_dataclass.voice_archetype
        assert restored.portrait_url == sample_profile_dataclass.portrait_url
        assert restored.gender == sample_profile_dataclass.gender
        assert restored.backstory == sample_profile_dataclass.backstory

    def test_character_type_enum_conversion(self):
        """Verify CharacterType enum converts correctly."""
        for char_type in CharacterType:
            profile = CharacterProfileDataclass(
                character_id=f"char_{char_type.value}",
                name=f"Test {char_type.value}",
                character_type=char_type,
            )
            db_profile = CharacterProfile.from_dataclass(profile)
            assert db_profile.character_type == char_type.value

            restored = db_profile.to_dataclass()
            assert restored.character_type == char_type

    def test_voice_archetype_enum_conversion(self):
        """Verify VoiceArchetype enum converts correctly."""
        for archetype in VoiceArchetype:
            profile = CharacterProfileDataclass(
                character_id=f"char_{archetype.value}",
                name=f"Test {archetype.value}",
                voice_archetype=archetype,
            )
            db_profile = CharacterProfile.from_dataclass(profile)
            assert db_profile.voice_archetype == archetype.value

            restored = db_profile.to_dataclass()
            assert restored.voice_archetype == archetype

    def test_voice_archetype_none_conversion(self):
        """Verify None VoiceArchetype converts correctly."""
        profile = CharacterProfileDataclass(
            character_id="char_no_voice",
            name="Test No Voice",
            voice_archetype=None,
        )
        db_profile = CharacterProfile.from_dataclass(profile)
        assert db_profile.voice_archetype is None

        restored = db_profile.to_dataclass()
        assert restored.voice_archetype is None

    def test_jsonb_arrays_conversion(self):
        """Verify JSONB array fields convert correctly."""
        profile = CharacterProfileDataclass(
            character_id="char_traits",
            name="Test Traits",
        )
        db_profile = CharacterProfile.from_dataclass(profile)
        db_profile.personality_traits = ["brave", "loyal", "stubborn"]
        db_profile.bonds = ["Protect the innocent"]
        db_profile.flaws = ["Too trusting"]

        assert db_profile.personality_traits == ["brave", "loyal", "stubborn"]
        assert db_profile.bonds == ["Protect the innocent"]
        assert db_profile.flaws == ["Too trusting"]

    def test_jsonb_voice_settings_conversion(self):
        """Verify JSONB voice_settings converts correctly."""
        settings = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.3}
        profile = CharacterProfileDataclass(
            character_id="char_voice",
            name="Test Voice",
            voice_settings=settings,
        )
        db_profile = CharacterProfile.from_dataclass(profile)
        assert db_profile.voice_settings == settings

        restored = db_profile.to_dataclass()
        assert restored.voice_settings == settings

    def test_soft_delete(self):
        """Verify soft delete sets is_deleted and deleted_at."""
        profile = CharacterProfileDataclass(
            character_id="char_delete",
            name="To Be Deleted",
        )
        db_profile = CharacterProfile.from_dataclass(profile)

        # Default values are applied by the ORM after persistence
        # For unpersisted models, we check the default behavior of soft_delete
        db_profile.is_deleted = False
        db_profile.deleted_at = None

        db_profile.soft_delete()

        assert db_profile.is_deleted is True
        assert db_profile.deleted_at is not None

    def test_restore_after_soft_delete(self):
        """Verify restore clears soft delete flags."""
        profile = CharacterProfileDataclass(
            character_id="char_restore",
            name="To Be Restored",
        )
        db_profile = CharacterProfile.from_dataclass(profile)
        db_profile.is_deleted = False  # Initialize for unpersisted model
        db_profile.deleted_at = None
        db_profile.soft_delete()
        db_profile.restore()

        assert db_profile.is_deleted is False
        assert db_profile.deleted_at is None


class TestCharacterCampaignInstanceModelConversion:
    """Tests for CharacterCampaignInstance ORM <-> dataclass conversions."""

    def test_from_character_info_creates_instance(
        self, sample_character_info: CharacterInfo
    ):
        """Verify from_character_info creates correct instance."""
        character_id = uuid.uuid4()
        campaign_id = uuid.uuid4()

        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=character_id,
            campaign_id=campaign_id,
        )

        assert instance.character_id == character_id
        assert instance.campaign_id == campaign_id
        assert instance.current_level == sample_character_info.level
        assert instance.hit_points_current == sample_character_info.hit_points_current
        assert instance.hit_points_max == sample_character_info.hit_points_max
        assert instance.armor_class == sample_character_info.armor_class
        assert instance.status == sample_character_info.status.value
        assert instance.location == sample_character_info.location
        assert instance.character_role == sample_character_info.character_role.value
        assert instance.capabilities == int(sample_character_info.capabilities)
        assert instance.initiative_modifier == sample_character_info.initiative_modifier
        assert instance.hostile == sample_character_info.hostile

    def test_status_enum_conversion(self, sample_character_info: CharacterInfo):
        """Verify CharacterStatus enum converts correctly."""
        for status in CharacterStatus:
            sample_character_info.status = status
            instance = CharacterCampaignInstance.from_character_info(
                sample_character_info,
                character_id=uuid.uuid4(),
                campaign_id=uuid.uuid4(),
            )
            assert instance.status == status.value

    def test_role_enum_conversion(self, sample_character_info: CharacterInfo):
        """Verify CharacterRole enum converts correctly."""
        for role in CharacterRole:
            sample_character_info.character_role = role
            instance = CharacterCampaignInstance.from_character_info(
                sample_character_info,
                character_id=uuid.uuid4(),
                campaign_id=uuid.uuid4(),
            )
            assert instance.character_role == role.value

    def test_capabilities_flag_conversion(self, sample_character_info: CharacterInfo):
        """Verify CharacterCapability IntFlag converts correctly."""
        caps = CharacterCapability.COMBAT | CharacterCapability.NARRATIVE | CharacterCapability.INVENTORY
        sample_character_info.capabilities = caps

        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )

        assert instance.capabilities == int(caps)

    def test_jsonb_inventory_empty(self, sample_character_info: CharacterInfo):
        """Verify empty inventory converts to empty dict."""
        sample_character_info.inventory = {}
        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )
        assert instance.inventory == {}

    def test_jsonb_abilities_empty(self, sample_character_info: CharacterInfo):
        """Verify empty abilities converts to empty dict."""
        sample_character_info.abilities = {}
        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )
        assert instance.abilities == {}

    def test_jsonb_quests_list(self, sample_character_info: CharacterInfo):
        """Verify quests list converts correctly."""
        sample_character_info.quests = ["quest_1", "quest_2", "quest_3"]
        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )
        assert instance.quests == ["quest_1", "quest_2", "quest_3"]

    def test_soft_delete(self, sample_character_info: CharacterInfo):
        """Verify soft delete sets is_deleted and deleted_at."""
        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )

        # Initialize defaults for unpersisted model
        instance.is_deleted = False
        instance.deleted_at = None

        instance.soft_delete()

        assert instance.is_deleted is True
        assert instance.deleted_at is not None

    def test_restore_after_soft_delete(self, sample_character_info: CharacterInfo):
        """Verify restore clears soft delete flags."""
        instance = CharacterCampaignInstance.from_character_info(
            sample_character_info,
            character_id=uuid.uuid4(),
            campaign_id=uuid.uuid4(),
        )
        instance.is_deleted = False  # Initialize for unpersisted model
        instance.deleted_at = None
        instance.soft_delete()
        instance.restore()

        assert instance.is_deleted is False
        assert instance.deleted_at is None
