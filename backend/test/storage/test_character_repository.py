"""Tests for CharacterRepository CRUD operations."""

import uuid
import pytest
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from gaia.infra.storage.character_repository import CharacterRepository
from gaia.models.character.character_profile import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.character_info import CharacterInfo
from gaia.models.character.npc_profile import NpcProfile as NpcProfileDataclass
from gaia.models.character.enums import (
    CharacterType,
    CharacterStatus,
    CharacterRole,
    CharacterCapability,
)
from gaia.models.character_db import CharacterProfile


class TestCharacterRepositoryProfileSync:
    """Tests for synchronous character profile operations."""

    def test_create_profile_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
        test_user_email: str,
    ):
        """Test creating a character profile synchronously."""
        repo = CharacterRepository()

        profile_uuid = repo.create_profile_sync(
            sample_profile_dataclass,
            user_id=test_user_id,
            user_email=test_user_email,
        )

        assert profile_uuid is not None
        assert isinstance(profile_uuid, uuid.UUID)

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_create_profile_sync_system_character(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
    ):
        """Test creating a system character without user."""
        repo = CharacterRepository()

        profile_uuid = repo.create_profile_sync(
            sample_profile_dataclass,
            user_id=None,
            user_email=None,
        )

        assert profile_uuid is not None

        # Verify profile is system-created
        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)
        assert profile is not None

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_create_profile_sync_duplicate_fails(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test that duplicate external_character_id raises ValueError."""
        repo = CharacterRepository()

        # Create first profile
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        # Try to create duplicate
        with pytest.raises(ValueError) as exc_info:
            repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        assert "already exists" in str(exc_info.value)

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_get_profile_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test getting a character profile."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)

        assert profile is not None
        assert profile.character_id == sample_profile_dataclass.character_id
        assert profile.name == sample_profile_dataclass.name
        assert profile.race == sample_profile_dataclass.race
        assert profile.character_class == sample_profile_dataclass.character_class

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_get_profile_sync_not_found(self):
        """Test getting non-existent profile returns None."""
        repo = CharacterRepository()

        profile = repo.get_profile_sync("nonexistent_character")
        assert profile is None

    def test_get_profile_sync_soft_deleted(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test that soft-deleted profiles are not returned."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)
        assert profile is None

    def test_update_profile_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test updating mutable profile fields."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        updates = {
            "portrait_url": "https://new-url.com/portrait.png",
            "backstory": "Updated backstory",
            "total_interactions": 100,
        }

        result = repo.update_profile_sync(sample_profile_dataclass.character_id, updates)
        assert result is True

        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)
        assert profile.portrait_url == "https://new-url.com/portrait.png"
        assert profile.backstory == "Updated backstory"
        assert profile.total_interactions == 100

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_update_profile_sync_immutable_field_fails(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test that updating immutable fields raises ValueError."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        updates = {
            "name": "New Name",  # Immutable field
        }

        with pytest.raises(ValueError) as exc_info:
            repo.update_profile_sync(sample_profile_dataclass.character_id, updates)

        assert "Cannot update immutable fields" in str(exc_info.value)

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_soft_delete_profile_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test soft deleting a profile."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        result = repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)
        assert result is True

        # Profile should not be returned
        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)
        assert profile is None

    def test_soft_delete_profile_sync_not_found(self):
        """Test soft deleting non-existent profile returns False."""
        repo = CharacterRepository()

        result = repo.soft_delete_profile_sync("nonexistent_character")
        assert result is False

    def test_restore_profile_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test restoring a soft-deleted profile."""
        repo = CharacterRepository()
        repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

        result = repo.restore_profile_sync(sample_profile_dataclass.character_id)
        assert result is True

        # Profile should now be accessible
        profile = repo.get_profile_sync(sample_profile_dataclass.character_id)
        assert profile is not None

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)


class TestCharacterRepositoryInstanceSync:
    """Tests for synchronous campaign instance operations."""

    def test_create_instance_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test creating a campaign instance."""
        repo = CharacterRepository()
        profile_uuid = repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        instance_uuid = repo.create_instance_sync(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        assert instance_uuid is not None
        assert isinstance(instance_uuid, uuid.UUID)

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_create_instance_sync_duplicate_fails(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test that duplicate character/campaign instance raises ValueError."""
        repo = CharacterRepository()
        profile_uuid = repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        # Create first instance
        repo.create_instance_sync(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        # Try to create duplicate
        with pytest.raises(ValueError) as exc_info:
            repo.create_instance_sync(
                sample_character_info,
                character_uuid=profile_uuid,
                campaign_uuid=test_campaign_id,
            )

        assert "Instance already exists" in str(exc_info.value)

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_get_instance_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test getting a campaign instance."""
        repo = CharacterRepository()
        profile_uuid = repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)
        repo.create_instance_sync(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        character_info = repo.get_instance_sync(profile_uuid, test_campaign_id)

        assert character_info is not None
        assert character_info.level == sample_character_info.level
        assert character_info.hit_points_current == sample_character_info.hit_points_current
        assert character_info.hit_points_max == sample_character_info.hit_points_max
        assert character_info.armor_class == sample_character_info.armor_class

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_get_instance_sync_not_found(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test getting non-existent instance returns None."""
        repo = CharacterRepository()
        profile_uuid = repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)

        character_info = repo.get_instance_sync(profile_uuid, test_campaign_id)
        assert character_info is None

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)

    def test_update_instance_sync(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test updating an instance."""
        repo = CharacterRepository()
        profile_uuid = repo.create_profile_sync(sample_profile_dataclass, user_id=test_user_id)
        instance_uuid = repo.create_instance_sync(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        updates = {
            "hit_points_current": 50,
            "location": "Rivendell",
        }

        result = repo.update_instance_sync(instance_uuid, updates)
        assert result is True

        # Verify updates
        character_info = repo.get_instance_sync(profile_uuid, test_campaign_id)
        assert character_info.hit_points_current == 50
        assert character_info.location == "Rivendell"

        # Cleanup
        repo.soft_delete_profile_sync(sample_profile_dataclass.character_id)


class TestCharacterRepositoryProfileAsync:
    """Tests for asynchronous character profile operations."""

    @pytest.mark.asyncio
    async def test_create_profile_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
        test_user_email: str,
    ):
        """Test creating a character profile asynchronously."""
        repo = CharacterRepository()

        profile_uuid = await repo.create_profile(
            sample_profile_dataclass,
            user_id=test_user_id,
            user_email=test_user_email,
        )

        assert profile_uuid is not None
        assert isinstance(profile_uuid, uuid.UUID)

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_get_profile_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test getting a profile asynchronously."""
        repo = CharacterRepository()
        await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        profile = await repo.get_profile(sample_profile_dataclass.character_id)

        assert profile is not None
        assert profile.character_id == sample_profile_dataclass.character_id
        assert profile.name == sample_profile_dataclass.name

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_update_profile_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test updating a profile asynchronously."""
        repo = CharacterRepository()
        await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        updates = {
            "portrait_url": "https://async-url.com/portrait.png",
            "total_interactions": 200,
        }

        result = await repo.update_profile(sample_profile_dataclass.character_id, updates)
        assert result is True

        profile = await repo.get_profile(sample_profile_dataclass.character_id)
        assert profile.portrait_url == "https://async-url.com/portrait.png"
        assert profile.total_interactions == 200

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_list_profiles_by_user_async(
        self,
        test_user_id: str,
        test_user_email: str,
    ):
        """Test listing profiles by user."""
        repo = CharacterRepository()

        # Create multiple profiles
        char_ids = []
        for i in range(3):
            profile = CharacterProfileDataclass(
                character_id=f"test_list_char_{uuid.uuid4().hex[:8]}",
                name=f"Test Character {i}",
            )
            await repo.create_profile(profile, user_id=test_user_id, user_email=test_user_email)
            char_ids.append(profile.character_id)

        profiles = await repo.list_profiles_by_user(test_user_id)

        assert len(profiles) >= 3

        # Cleanup
        for char_id in char_ids:
            await repo.soft_delete_profile(char_id)

    @pytest.mark.asyncio
    async def test_list_system_profiles_async(self):
        """Test listing system profiles."""
        repo = CharacterRepository()

        # Create a system profile
        profile = CharacterProfileDataclass(
            character_id=f"test_system_char_{uuid.uuid4().hex[:8]}",
            name="System Character",
        )
        await repo.create_profile(profile, user_id=None)

        profiles = await repo.list_system_profiles()

        assert len(profiles) >= 1

        # Cleanup
        await repo.soft_delete_profile(profile.character_id)


class TestCharacterRepositoryInstanceAsync:
    """Tests for asynchronous campaign instance operations."""

    @pytest.mark.asyncio
    async def test_create_instance_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test creating a campaign instance asynchronously."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        instance_uuid = await repo.create_instance(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        assert instance_uuid is not None
        assert isinstance(instance_uuid, uuid.UUID)

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_get_instance_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        sample_character_info: CharacterInfo,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test getting an instance asynchronously."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)
        await repo.create_instance(
            sample_character_info,
            character_uuid=profile_uuid,
            campaign_uuid=test_campaign_id,
        )

        character_info = await repo.get_instance(profile_uuid, test_campaign_id)

        assert character_info is not None
        assert character_info.hit_points_current == sample_character_info.hit_points_current

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_list_instances_for_campaign_async(
        self,
        test_campaign_id: uuid.UUID,
        test_user_id: str,
    ):
        """Test listing instances for a campaign."""
        repo = CharacterRepository()

        # Create multiple characters with instances
        char_ids = []
        for i in range(2):
            profile = CharacterProfileDataclass(
                character_id=f"test_inst_char_{uuid.uuid4().hex[:8]}",
                name=f"Instance Test Char {i}",
            )
            profile_uuid = await repo.create_profile(profile, user_id=test_user_id)
            char_ids.append(profile.character_id)

            char_info = CharacterInfo(
                character_id=profile.character_id,
                name=profile.name,
                character_class="Fighter",
                level=i + 1,
                hit_points_current=10,
                hit_points_max=10,
                armor_class=10,
            )
            await repo.create_instance(char_info, profile_uuid, test_campaign_id)

        instances = await repo.list_instances_for_campaign(test_campaign_id)

        assert len(instances) >= 2

        # Cleanup
        for char_id in char_ids:
            await repo.soft_delete_profile(char_id)


class TestCharacterRepositoryUserAccess:
    """Tests for user access operations."""

    @pytest.mark.asyncio
    async def test_grant_access_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test granting access to a character."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        other_user = f"viewer_{uuid.uuid4().hex[:8]}"
        assoc_uuid = await repo.grant_access(
            character_uuid=profile_uuid,
            user_id=other_user,
            user_email=f"{other_user}@example.com",
            role="viewer",
            granted_by=test_user_id,
        )

        assert assoc_uuid is not None

        # Verify access
        role = await repo.check_user_access(profile_uuid, other_user)
        assert role == "viewer"

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_revoke_access_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test revoking access to a character."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        other_user = f"viewer_{uuid.uuid4().hex[:8]}"
        await repo.grant_access(
            character_uuid=profile_uuid,
            user_id=other_user,
            role="viewer",
        )

        result = await repo.revoke_access(profile_uuid, other_user)
        assert result is True

        # Verify access revoked
        role = await repo.check_user_access(profile_uuid, other_user)
        assert role is None

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_get_character_owners_async(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test getting character owners."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(
            sample_profile_dataclass,
            user_id=test_user_id,
            user_email=f"{test_user_id}@example.com",
        )

        owners = await repo.get_character_owners(profile_uuid)

        assert test_user_id in owners

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)

    @pytest.mark.asyncio
    async def test_check_user_access_no_access(
        self,
        sample_profile_dataclass: CharacterProfileDataclass,
        test_user_id: str,
    ):
        """Test checking access for user without access."""
        repo = CharacterRepository()
        profile_uuid = await repo.create_profile(sample_profile_dataclass, user_id=test_user_id)

        role = await repo.check_user_access(profile_uuid, "unknown_user")
        assert role is None

        # Cleanup
        await repo.soft_delete_profile(sample_profile_dataclass.character_id)
