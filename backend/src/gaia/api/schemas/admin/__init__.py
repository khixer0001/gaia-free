"""Admin schema exports."""

from gaia.api.schemas.admin.register_user_request import RegisterUserRequest
from gaia.api.schemas.admin.update_user_request import UpdateUserRequest
from gaia.api.schemas.admin.user_response import UserResponse
from gaia.api.schemas.admin.onboard_user_request import OnboardUserRequest
from gaia.api.schemas.admin.test_email_request import TestEmailRequest
from gaia.api.schemas.admin.campaign_state_response import CampaignStateResponse
from gaia.api.schemas.admin.campaign_admin_response import CampaignAdminResponse
from gaia.api.schemas.admin.campaign_detail_response import CampaignDetailResponse
from gaia.api.schemas.admin.turn_event_response import TurnEventResponse
from gaia.api.schemas.admin.campaign_stats_response import CampaignStatsResponse
from gaia.api.schemas.admin.character_admin_response import CharacterAdminResponse
from gaia.api.schemas.admin.character_detail_response import (
    CharacterDetailResponse,
    CampaignInstanceSummary,
    UserAssociationSummary,
)
from gaia.api.schemas.admin.character_stats_response import CharacterStatsResponse
from gaia.api.schemas.admin.character_update_request import (
    CharacterUpdateRequest,
    AddUserAssociationRequest,
)

__all__ = [
    "RegisterUserRequest",
    "UpdateUserRequest",
    "UserResponse",
    "OnboardUserRequest",
    "TestEmailRequest",
    "CampaignStateResponse",
    "CampaignAdminResponse",
    "CampaignDetailResponse",
    "TurnEventResponse",
    "CampaignStatsResponse",
    "CharacterAdminResponse",
    "CharacterDetailResponse",
    "CampaignInstanceSummary",
    "UserAssociationSummary",
    "CharacterStatsResponse",
    "CharacterUpdateRequest",
    "AddUserAssociationRequest",
]
