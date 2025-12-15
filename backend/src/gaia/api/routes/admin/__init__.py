"""
Admin routes package.

Combines all admin sub-routers into a single router with /api/admin prefix.
"""

from fastapi import APIRouter, Depends

from .base import router as base_router, require_super_admin
from .character import router as character_router

# Main admin router with prefix and admin authentication
router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_super_admin)],
)

# Include sub-routers
router.include_router(base_router)
router.include_router(character_router)

__all__ = ["router", "require_super_admin"]
