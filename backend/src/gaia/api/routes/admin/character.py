"""
Admin endpoints for managing character profiles.

Provides CRUD operations for global CharacterProfile records in the database.
These endpoints manage character identity across all campaigns, separate from
campaign-specific character state (CharacterCampaignInstance).
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func, desc, asc, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.src import get_async_db
from gaia.models.character_db import CharacterProfile
from gaia.models.character_instance_db import CharacterCampaignInstance
from gaia.models.character_user_db import CharacterUser
from gaia.models.campaign_db import Campaign
from gaia.api.schemas.admin import (
    CharacterAdminResponse,
    CharacterDetailResponse,
    CharacterStatsResponse,
    CharacterUpdateRequest,
    AddUserAssociationRequest,
)


router = APIRouter(prefix="/characters", tags=["admin-characters"])


@router.get("/stats", response_model=CharacterStatsResponse)
async def get_character_stats(db: AsyncSession = Depends(get_async_db)) -> CharacterStatsResponse:
    """Get aggregate statistics about character profiles."""
    # Total characters (excluding deleted)
    total_result = await db.execute(
        select(func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
    )
    total_characters = total_result.scalar() or 0

    # Deleted characters
    deleted_result = await db.execute(
        select(func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == True)
    )
    deleted_characters = deleted_result.scalar() or 0

    # Characters by type
    type_result = await db.execute(
        select(CharacterProfile.character_type, func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
        .group_by(CharacterProfile.character_type)
    )
    characters_by_type = {row[0]: row[1] for row in type_result.fetchall()}

    # Characters by class
    class_result = await db.execute(
        select(CharacterProfile.character_class, func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
        .group_by(CharacterProfile.character_class)
    )
    characters_by_class = {row[0]: row[1] for row in class_result.fetchall()}

    # Characters by race
    race_result = await db.execute(
        select(CharacterProfile.race, func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
        .group_by(CharacterProfile.race)
    )
    characters_by_race = {row[0]: row[1] for row in race_result.fetchall()}

    # Characters with portraits
    portrait_result = await db.execute(
        select(func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
        .where(CharacterProfile.portrait_url.isnot(None))
    )
    characters_with_portraits = portrait_result.scalar() or 0

    # Characters with campaign associations
    campaign_subquery = (
        select(CharacterCampaignInstance.character_id)
        .where(CharacterCampaignInstance.is_deleted == False)
        .distinct()
    )
    campaign_count_result = await db.execute(
        select(func.count(CharacterProfile.character_id))
        .where(CharacterProfile.is_deleted == False)
        .where(CharacterProfile.character_id.in_(campaign_subquery))
    )
    characters_with_campaigns = campaign_count_result.scalar() or 0

    # Get unique campaign names
    campaign_names_result = await db.execute(
        select(Campaign.name, Campaign.external_campaign_id)
        .distinct()
        .where(Campaign.is_active == True)
        .order_by(Campaign.name)
    )
    available_campaigns = [
        row[0] or row[1] for row in campaign_names_result.fetchall()
    ]

    return CharacterStatsResponse(
        total_characters=total_characters,
        characters_by_type=characters_by_type,
        characters_by_class=characters_by_class,
        characters_by_race=characters_by_race,
        deleted_characters=deleted_characters,
        characters_with_portraits=characters_with_portraits,
        characters_with_campaigns=characters_with_campaigns,
        available_campaigns=available_campaigns,
    )


@router.get("", response_model=List[CharacterAdminResponse])
async def list_characters(
    db: AsyncSession = Depends(get_async_db),
    character_type: Optional[str] = Query(None, description="Filter by type (player/npc/creature)"),
    search: Optional[str] = Query(None, description="Search by name, race, or class"),
    include_deleted: bool = Query(False, description="Include soft-deleted characters"),
    has_campaigns: Optional[bool] = Query(None, description="Filter by campaign association (true/false)"),
    has_portrait: Optional[bool] = Query(None, description="Filter by portrait presence"),
    campaign_name: Optional[str] = Query(None, description="Filter by campaign name"),
    race: Optional[str] = Query(None, description="Filter by race"),
    character_class: Optional[str] = Query(None, description="Filter by class"),
    sort_by: str = Query("created_at", description="Sort field (name, created_at, base_level, campaign_count)"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    limit: int = Query(100, ge=1, le=500, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
) -> List[CharacterAdminResponse]:
    """List all character profiles with optional filtering."""
    query = select(CharacterProfile).options(
        selectinload(CharacterProfile.campaign_instances).selectinload(CharacterCampaignInstance.campaign),
        selectinload(CharacterProfile.user_associations),
    )

    # Filter by deleted status
    if not include_deleted:
        query = query.where(CharacterProfile.is_deleted == False)

    # Filter by type
    if character_type:
        query = query.where(CharacterProfile.character_type == character_type)

    # Filter by race
    if race:
        query = query.where(CharacterProfile.race == race)

    # Filter by class
    if character_class:
        query = query.where(CharacterProfile.character_class == character_class)

    # Filter by portrait presence
    if has_portrait is True:
        query = query.where(CharacterProfile.portrait_url.isnot(None))
    elif has_portrait is False:
        query = query.where(CharacterProfile.portrait_url.is_(None))

    # Search
    if search:
        search_pattern = f"%{search}%"
        query = query.where(
            or_(
                CharacterProfile.name.ilike(search_pattern),
                CharacterProfile.race.ilike(search_pattern),
                CharacterProfile.character_class.ilike(search_pattern),
                CharacterProfile.external_character_id.ilike(search_pattern),
            )
        )

    # Sorting
    sort_column = getattr(CharacterProfile, sort_by, CharacterProfile.created_at)
    if sort_order.lower() == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))

    query = query.limit(limit).offset(offset)

    result = await db.execute(query)
    profiles = result.scalars().all()

    # Build response with campaign filtering applied in memory
    responses = []
    for p in profiles:
        active_instances = [i for i in p.campaign_instances if not i.is_deleted]
        campaign_count = len(active_instances)

        # Get campaign names from instances
        campaign_names = []
        for inst in active_instances:
            if inst.campaign:
                campaign_names.append(inst.campaign.name or inst.campaign.external_campaign_id)

        # Filter by has_campaigns
        if has_campaigns is True and campaign_count == 0:
            continue
        if has_campaigns is False and campaign_count > 0:
            continue

        # Filter by campaign_name
        if campaign_name:
            if not any(campaign_name.lower() in cn.lower() for cn in campaign_names):
                continue

        responses.append(
            CharacterAdminResponse.from_model(
                p,
                campaign_count=campaign_count,
                user_count=len(p.user_associations),
                campaign_names=campaign_names,
            )
        )

    return responses


@router.get("/{character_id}", response_model=CharacterDetailResponse)
async def get_character(
    character_id: str,
    db: AsyncSession = Depends(get_async_db),
) -> CharacterDetailResponse:
    """Get detailed information about a specific character profile."""
    # Try to find by UUID first, then by external_character_id
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    # Get campaign names for instances
    campaign_ids = [i.campaign_id for i in profile.campaign_instances if not i.is_deleted]
    campaign_names = {}
    if campaign_ids:
        campaigns_result = await db.execute(
            select(Campaign.campaign_id, Campaign.name, Campaign.external_campaign_id)
            .where(Campaign.campaign_id.in_(campaign_ids))
        )
        for row in campaigns_result.fetchall():
            campaign_names[str(row[0])] = row[1] or row[2]

    return CharacterDetailResponse.from_model(
        profile,
        campaign_instances=[i for i in profile.campaign_instances if not i.is_deleted],
        campaign_names=campaign_names,
        user_associations=profile.user_associations,
    )


@router.patch("/{character_id}", response_model=CharacterDetailResponse)
async def update_character(
    character_id: str,
    req: CharacterUpdateRequest,
    db: AsyncSession = Depends(get_async_db),
) -> CharacterDetailResponse:
    """Update character profile fields."""
    # Find the character
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    # Update fields that are provided
    update_data = req.model_dump(exclude_none=True)
    for field, value in update_data.items():
        if hasattr(profile, field):
            setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)

    # Get campaign names for response
    campaign_ids = [i.campaign_id for i in profile.campaign_instances if not i.is_deleted]
    campaign_names = {}
    if campaign_ids:
        campaigns_result = await db.execute(
            select(Campaign.campaign_id, Campaign.name, Campaign.external_campaign_id)
            .where(Campaign.campaign_id.in_(campaign_ids))
        )
        for row in campaigns_result.fetchall():
            campaign_names[str(row[0])] = row[1] or row[2]

    return CharacterDetailResponse.from_model(
        profile,
        campaign_instances=[i for i in profile.campaign_instances if not i.is_deleted],
        campaign_names=campaign_names,
        user_associations=profile.user_associations,
    )


@router.post("/{character_id}/delete", response_model=CharacterDetailResponse)
async def soft_delete_character(
    character_id: str,
    db: AsyncSession = Depends(get_async_db),
) -> CharacterDetailResponse:
    """Soft delete a character profile."""
    # Find the character
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    profile.soft_delete()
    await db.commit()
    await db.refresh(profile)

    return CharacterDetailResponse.from_model(
        profile,
        campaign_instances=[i for i in profile.campaign_instances if not i.is_deleted],
        campaign_names={},
        user_associations=profile.user_associations,
    )


@router.post("/{character_id}/restore", response_model=CharacterDetailResponse)
async def restore_character(
    character_id: str,
    db: AsyncSession = Depends(get_async_db),
) -> CharacterDetailResponse:
    """Restore a soft-deleted character profile."""
    # Find the character (including deleted)
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile)
            .options(
                selectinload(CharacterProfile.campaign_instances),
                selectinload(CharacterProfile.user_associations),
            )
            .where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    if not profile.is_deleted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Character is not deleted")

    profile.restore()
    await db.commit()
    await db.refresh(profile)

    # Get campaign names for response
    campaign_ids = [i.campaign_id for i in profile.campaign_instances if not i.is_deleted]
    campaign_names = {}
    if campaign_ids:
        campaigns_result = await db.execute(
            select(Campaign.campaign_id, Campaign.name, Campaign.external_campaign_id)
            .where(Campaign.campaign_id.in_(campaign_ids))
        )
        for row in campaigns_result.fetchall():
            campaign_names[str(row[0])] = row[1] or row[2]

    return CharacterDetailResponse.from_model(
        profile,
        campaign_instances=[i for i in profile.campaign_instances if not i.is_deleted],
        campaign_names=campaign_names,
        user_associations=profile.user_associations,
    )


@router.post("/{character_id}/users")
async def add_user_association(
    character_id: str,
    req: AddUserAssociationRequest,
    db: AsyncSession = Depends(get_async_db),
):
    """Add a user association to a character."""
    # Find the character
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile).where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile).where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    # Check if association already exists
    existing = await db.execute(
        select(CharacterUser)
        .where(CharacterUser.character_id == profile.character_id)
        .where(CharacterUser.user_id == req.user_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User association already exists"
        )

    # Create association
    association = CharacterUser(
        character_id=profile.character_id,
        user_id=req.user_id,
        user_email=req.user_email,
        role=req.role,
        granted_at=datetime.now(timezone.utc),
    )
    db.add(association)
    await db.commit()

    return {"success": True, "association_id": str(association.association_id)}


@router.delete("/{character_id}/users/{user_id}")
async def remove_user_association(
    character_id: str,
    user_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    """Remove a user association from a character."""
    # Find the character
    profile = None

    try:
        char_uuid = uuid.UUID(character_id)
        result = await db.execute(
            select(CharacterProfile).where(CharacterProfile.character_id == char_uuid)
        )
        profile = result.scalar_one_or_none()
    except ValueError:
        pass

    if not profile:
        result = await db.execute(
            select(CharacterProfile).where(CharacterProfile.external_character_id == character_id)
        )
        profile = result.scalar_one_or_none()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")

    # Find and delete association
    result = await db.execute(
        select(CharacterUser)
        .where(CharacterUser.character_id == profile.character_id)
        .where(CharacterUser.user_id == user_id)
    )
    association = result.scalar_one_or_none()

    if not association:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User association not found")

    await db.delete(association)
    await db.commit()

    return {"success": True}
