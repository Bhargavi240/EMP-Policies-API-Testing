"""Data model for Policy Category records."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID


class PolicyCategoryStatus(str, Enum):
    """Allowed lifecycle statuses for a policy category."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


@dataclass
class PolicyCategoryModel:
    """In-memory representation of a policy_categories record."""

    policy_category_id: UUID
    organization_id: UUID
    category_name: str
    status: PolicyCategoryStatus
    created_at: datetime
    updated_at: datetime
