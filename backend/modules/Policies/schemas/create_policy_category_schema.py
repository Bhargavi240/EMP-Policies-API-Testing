"""Pydantic request, response, and error schemas for POL-API-014."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from modules.Policies.models.policy_category_model import PolicyCategoryStatus


class CreatePolicyCategoryRequest(BaseModel):
    """Request payload for creating a policy category."""

    model_config = ConfigDict(extra="forbid")

    categoryName: StrictStr = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Policy category name (1-200 characters, non-whitespace).",
    )

    @field_validator("categoryName")
    @classmethod
    def reject_blank_category_name(cls, value: str) -> str:
        """Reject empty or whitespace-only category names."""
        if not value.strip():
            raise ValueError("categoryName must not be empty or whitespace-only.")
        return value


class PolicyCategoryData(BaseModel):
    """Serialized policy category payload returned inside data."""

    categoryId: UUID
    categoryName: str
    status: PolicyCategoryStatus
    categoryETag: str


class CreatePolicyCategoryResponse(BaseModel):
    """Success envelope for POL-API-014."""

    data: PolicyCategoryData
    requestId: str


class ErrorBody(BaseModel):
    """Safe error details payload."""

    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class ErrorResponseEnvelope(BaseModel):
    """Standard error envelope returned on failure responses."""

    error: ErrorBody
    requestId: str
