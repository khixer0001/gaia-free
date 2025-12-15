"""Schema for character detail response."""

from typing import Optional, List, TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from gaia.models.character_db import CharacterProfile
    from gaia.models.character_instance_db import CharacterCampaignInstance
    from gaia.models.character_user_db import CharacterUser


class CampaignInstanceSummary(BaseModel):
    """Summary of a character's instance in a campaign."""

    instance_id: str
    campaign_id: str
    campaign_name: Optional[str]
    current_level: int
    hit_points_current: int
    hit_points_max: int
    status: str
    first_appearance: Optional[str]
    last_interaction: Optional[str]
    interaction_count: int

    @staticmethod
    def from_model(
        instance: "CharacterCampaignInstance",
        campaign_name: Optional[str] = None,
    ) -> "CampaignInstanceSummary":
        return CampaignInstanceSummary(
            instance_id=str(instance.instance_id),
            campaign_id=str(instance.campaign_id),
            campaign_name=campaign_name,
            current_level=instance.current_level,
            hit_points_current=instance.hit_points_current,
            hit_points_max=instance.hit_points_max,
            status=instance.status,
            first_appearance=instance.first_appearance.isoformat() if instance.first_appearance else None,
            last_interaction=instance.last_interaction.isoformat() if instance.last_interaction else None,
            interaction_count=instance.interaction_count,
        )


class UserAssociationSummary(BaseModel):
    """Summary of a user's association with a character."""

    association_id: str
    user_id: str
    user_email: Optional[str]
    role: str
    granted_at: Optional[str]
    granted_by_user_id: Optional[str]

    @staticmethod
    def from_model(user_assoc: "CharacterUser") -> "UserAssociationSummary":
        return UserAssociationSummary(
            association_id=str(user_assoc.association_id),
            user_id=user_assoc.user_id,
            user_email=user_assoc.user_email,
            role=user_assoc.role,
            granted_at=user_assoc.granted_at.isoformat() if user_assoc.granted_at else None,
            granted_by_user_id=user_assoc.granted_by_user_id,
        )


class CharacterDetailResponse(BaseModel):
    """Response model for detailed character information."""

    # Core identity
    character_id: str
    external_character_id: str
    name: str
    character_type: str
    race: str
    character_class: str
    base_level: int

    # Voice
    voice_id: Optional[str]
    voice_archetype: Optional[str]
    voice_settings: Optional[dict]

    # Visual
    portrait_url: Optional[str]
    portrait_path: Optional[str]
    portrait_prompt: Optional[str]
    gender: Optional[str]
    age_category: Optional[str]
    build: Optional[str]
    height_description: Optional[str]
    facial_expression: Optional[str]
    facial_features: Optional[str]
    attire: Optional[str]
    primary_weapon: Optional[str]
    distinguishing_feature: Optional[str]
    background_setting: Optional[str]
    pose: Optional[str]

    # Descriptions
    backstory: Optional[str]
    description: Optional[str]
    appearance: Optional[str]
    visual_description: Optional[str]

    # Personality
    personality_traits: List[str]
    bonds: List[str]
    flaws: List[str]

    # Ability scores
    strength: int
    dexterity: int
    constitution: int
    intelligence: int
    wisdom: int
    charisma: int

    # Metadata
    total_interactions: int
    created_by_user_id: Optional[str]
    created_by_email: Optional[str]
    is_deleted: bool
    deleted_at: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]

    # Relationships
    campaign_instances: List[CampaignInstanceSummary]
    user_associations: List[UserAssociationSummary]

    @staticmethod
    def from_model(
        profile: "CharacterProfile",
        campaign_instances: Optional[List["CharacterCampaignInstance"]] = None,
        campaign_names: Optional[dict] = None,
        user_associations: Optional[List["CharacterUser"]] = None,
    ) -> "CharacterDetailResponse":
        campaign_names = campaign_names or {}
        instance_summaries = []
        if campaign_instances:
            for inst in campaign_instances:
                campaign_name = campaign_names.get(str(inst.campaign_id))
                instance_summaries.append(
                    CampaignInstanceSummary.from_model(inst, campaign_name)
                )

        user_summaries = []
        if user_associations:
            for assoc in user_associations:
                user_summaries.append(UserAssociationSummary.from_model(assoc))

        return CharacterDetailResponse(
            character_id=str(profile.character_id),
            external_character_id=profile.external_character_id,
            name=profile.name,
            character_type=profile.character_type,
            race=profile.race,
            character_class=profile.character_class,
            base_level=profile.base_level,
            voice_id=profile.voice_id,
            voice_archetype=profile.voice_archetype,
            voice_settings=dict(profile.voice_settings) if profile.voice_settings else None,
            portrait_url=profile.portrait_url,
            portrait_path=profile.portrait_path,
            portrait_prompt=profile.portrait_prompt,
            gender=profile.gender,
            age_category=profile.age_category,
            build=profile.build,
            height_description=profile.height_description,
            facial_expression=profile.facial_expression,
            facial_features=profile.facial_features,
            attire=profile.attire,
            primary_weapon=profile.primary_weapon,
            distinguishing_feature=profile.distinguishing_feature,
            background_setting=profile.background_setting,
            pose=profile.pose,
            backstory=profile.backstory,
            description=profile.description,
            appearance=profile.appearance,
            visual_description=profile.visual_description,
            personality_traits=list(profile.personality_traits or []),
            bonds=list(profile.bonds or []),
            flaws=list(profile.flaws or []),
            strength=profile.strength,
            dexterity=profile.dexterity,
            constitution=profile.constitution,
            intelligence=profile.intelligence,
            wisdom=profile.wisdom,
            charisma=profile.charisma,
            total_interactions=profile.total_interactions,
            created_by_user_id=profile.created_by_user_id,
            created_by_email=profile.created_by_email,
            is_deleted=profile.is_deleted,
            deleted_at=profile.deleted_at.isoformat() if profile.deleted_at else None,
            created_at=profile.created_at.isoformat() if profile.created_at else None,
            updated_at=profile.updated_at.isoformat() if profile.updated_at else None,
            campaign_instances=instance_summaries,
            user_associations=user_summaries,
        )
