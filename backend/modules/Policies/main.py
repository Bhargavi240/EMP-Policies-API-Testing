"""Router registration for the Policies module."""

from fastapi import APIRouter

from modules.Policies.controllers.create_policy_category_controller import (
    router as create_policy_category_router,
)

router = APIRouter()
router.include_router(create_policy_category_router)
