"""Test fixtures for character storage tests.

NOTE: Database credentials are NOT set here. All tests must be run via:
    python3 gaia_launcher.py test test/storage/

The gaia_launcher handles decrypting secrets and setting DATABASE_URL.
"""

import uuid
import pytest
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import text
from sqlalchemy.orm import Session

from db.src.connection import db_manager
from gaia.models.character.character_profile import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.character_info import CharacterInfo
from gaia.models.character.npc_profile import NpcProfile as NpcProfileDataclass
from gaia.models.character.enums import (
    CharacterType,
    CharacterStatus,
    CharacterRole,
    CharacterCapability,
    VoiceArchetype,
)
from gaia.models.character_db import CharacterProfile
from gaia.models.character_instance_db import CharacterCampaignInstance
from gaia.models.npc_profile_db import NpcProfile
from gaia.models.character_user_db import CharacterUser


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a database session for tests."""
    with db_manager.get_sync_session() as session:
        yield session


@pytest.fixture
def test_user_id() -> str:
    """Generate a test user ID."""
    return f"test_user_{uuid.uuid4().hex[:8]}"


@pytest.fixture
def test_user_email(test_user_id: str) -> str:
    """Generate a test user email."""
    return f"{test_user_id}@test.example.com"


@pytest.fixture
def test_campaign_id(db_session: Session) -> Generator[uuid.UUID, None, None]:
    """Create a test campaign and return its ID.

    Creates a campaign in the database for FK references,
    then cleans it up after the test.
    """
    campaign_id = uuid.uuid4()
    external_id = f"test_campaign_{campaign_id.hex[:8]}"

    # Insert a test campaign - columns match actual schema
    db_session.execute(
        text("""
            INSERT INTO game.campaigns (campaign_id, external_campaign_id, environment, name, owner_id, is_active)
            VALUES (:campaign_id, :external_campaign_id, :environment, :name, :owner_id, :is_active)
        """),
        {
            "campaign_id": campaign_id,
            "external_campaign_id": external_id,
            "environment": "test",
            "name": f"Test Campaign {campaign_id.hex[:8]}",
            "owner_id": "test_dm",
            "is_active": True,
        }
    )
    db_session.commit()

    yield campaign_id

    # Cleanup: delete campaign and any related records
    db_session.execute(
        text("DELETE FROM game.campaigns WHERE campaign_id = :campaign_id"),
        {"campaign_id": campaign_id}
    )
    db_session.commit()


@pytest.fixture
def sample_profile_dataclass() -> CharacterProfileDataclass:
    """Create a sample CharacterProfile dataclass."""
    return CharacterProfileDataclass(
        character_id=f"test_char_{uuid.uuid4().hex[:8]}",
        name="Aragorn Elessar",
        character_type=CharacterType.PLAYER,
        race="Human",
        character_class="Ranger",
        base_level=10,
        voice_id="voice_abc123",
        voice_settings={"stability": 0.5, "similarity_boost": 0.75},
        voice_archetype=VoiceArchetype.HERO,
        portrait_url="https://example.com/aragorn.png",
        portrait_path="/portraits/aragorn.png",
        portrait_prompt="A rugged ranger with a stern expression",
        additional_images=["image1.png", "image2.png"],
        gender="Male",
        age_category="Adult",
        build="Athletic",
        height_description="tall",
        facial_expression="Determined",
        facial_features="Strong jaw, grey eyes",
        attire="Weathered traveling clothes with a hooded cloak",
        primary_weapon="Longsword",
        distinguishing_feature="The Ring of Barahir on his finger",
        background_setting="Ancient ruins",
        pose="Standing vigilant",
        backstory="Heir of Isildur, raised by elves",
        description="A ranger from the North",
        appearance="Tall, dark-haired man with grey eyes",
        visual_description="Rugged ranger with weathered features",
        first_created=datetime.now(timezone.utc),
        total_interactions=42,
    )


@pytest.fixture
def sample_character_info() -> CharacterInfo:
    """Create a sample CharacterInfo dataclass."""
    return CharacterInfo(
        character_id=f"test_char_{uuid.uuid4().hex[:8]}",
        name="Gandalf the Grey",
        character_class="Wizard",
        level=20,
        race="Istari",
        alignment="good",
        hit_points_current=75,
        hit_points_max=100,
        armor_class=15,
        status=CharacterStatus.HEALTHY,
        status_effects=[],
        inventory={},
        abilities={},
        backstory="One of the five Istari sent to Middle-earth",
        personality_traits=["wise", "mysterious"],
        bonds=["The Free Peoples of Middle-earth"],
        flaws=["Cannot resist a good fireworks display"],
        dialog_history=[],
        quests=["quest_ring_bearer"],
        location="Moria",
        character_type="npc",
        character_role=CharacterRole.NPC_SUPPORT,
        capabilities=CharacterCapability.COMBAT | CharacterCapability.NARRATIVE,
        description="A wandering wizard",
        appearance="An old man in grey robes",
        visual_description="Elderly wizard with long grey beard",
        voice_id="voice_gandalf",
        voice_settings={"stability": 0.7},
        first_appearance=datetime.now(timezone.utc),
        last_interaction=datetime.now(timezone.utc),
        interaction_count=100,
        strength=10,
        dexterity=14,
        constitution=16,
        intelligence=20,
        wisdom=20,
        charisma=18,
        initiative_modifier=2,
        hostile=False,
        portrait_url="https://example.com/gandalf.png",
        gender="Male",
        age_category="Elderly",
        build="Slender",
    )


@pytest.fixture
def sample_npc_dataclass() -> NpcProfileDataclass:
    """Create a sample NpcProfile dataclass."""
    return NpcProfileDataclass(
        npc_id=f"npc_{uuid.uuid4().hex[:8]}",
        display_name="Friendly Shopkeeper",
        role=CharacterRole.NPC_SUPPORT,
        description="Runs the local general store",
        tags=["shopkeeper", "friendly", "helpful"],
        relationships={"player": "neutral"},
        notes=["Knows about the hidden passage"],
        capabilities=CharacterCapability.NARRATIVE | CharacterCapability.INVENTORY,
        has_full_sheet=False,
    )


@pytest.fixture
def created_profile(
    db_session: Session,
    sample_profile_dataclass: CharacterProfileDataclass,
    test_user_id: str,
    test_user_email: str,
) -> Generator[CharacterProfile, None, None]:
    """Create a profile in the database and return it."""
    db_profile = CharacterProfile.from_dataclass(
        sample_profile_dataclass,
        created_by_user_id=test_user_id,
        created_by_email=test_user_email,
    )
    db_session.add(db_profile)
    db_session.commit()
    db_session.refresh(db_profile)

    yield db_profile

    # Cleanup
    db_session.delete(db_profile)
    db_session.commit()


@pytest.fixture
def created_instance(
    db_session: Session,
    created_profile: CharacterProfile,
    test_campaign_id: uuid.UUID,
    sample_character_info: CharacterInfo,
) -> Generator[CharacterCampaignInstance, None, None]:
    """Create a campaign instance in the database and return it."""
    db_instance = CharacterCampaignInstance.from_character_info(
        sample_character_info,
        character_id=created_profile.character_id,
        campaign_id=test_campaign_id,
    )
    db_session.add(db_instance)
    db_session.commit()
    db_session.refresh(db_instance)

    yield db_instance

    # Cleanup handled by cascade delete from profile
