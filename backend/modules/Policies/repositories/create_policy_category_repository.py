"""In-memory repository for Policy Category persistence (POL-API-014)."""

from dataclasses import replace
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
from uuid import UUID

from modules.Policies.exceptions import PolicyCategoryConflictException
from modules.Policies.models.policy_category_model import (
    PolicyCategoryModel,
    PolicyCategoryStatus,
)

MOCK_ORG_A_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1")
MOCK_ORG_B_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2")


def normalize_category_name(name: str) -> str:
    """Normalize a category name for case-insensitive uniqueness within an org."""
    return name.strip().casefold()


class PolicyCategoryRepositoryProtocol(Protocol):
    """Repository interface replaceable with a PostgreSQL implementation later."""

    def find_by_normalized_name(
        self, organization_id: UUID, normalized_name: str
    ) -> PolicyCategoryModel | None:
        """Find an existing policy category in the given organization."""

    def create_category(self, category: PolicyCategoryModel) -> PolicyCategoryModel:
        """Persist a new policy category record atomically."""


class InMemoryPolicyCategoryRepository:
    """Thread-safe in-memory repository storing policy categories per process."""

    def __init__(self, *, seed_sample_data: bool = True) -> None:
        self._lock = Lock()
        self._records: dict[UUID, PolicyCategoryModel] = {}
        self._org_name_index: dict[tuple[UUID, str], UUID] = {}
        if seed_sample_data:
            self._seed_samples()

    def _seed_samples(self) -> None:
        """Populate sample records across two organizations for local verification."""
        seeded_at = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        samples = [
            PolicyCategoryModel(
                policy_category_id=UUID("cccccccc-cccc-4ccc-8ccc-ccccccccccc1"),
                organization_id=MOCK_ORG_A_ID,
                category_name="Code of Conduct",
                status=PolicyCategoryStatus.ACTIVE,
                created_at=seeded_at,
                updated_at=seeded_at,
            ),
            PolicyCategoryModel(
                policy_category_id=UUID("dddddddd-dddd-4ddd-8ddd-ddddddddddd2"),
                organization_id=MOCK_ORG_B_ID,
                category_name="Leave",
                status=PolicyCategoryStatus.ACTIVE,
                created_at=seeded_at,
                updated_at=seeded_at,
            ),
        ]
        for sample in samples:
            self._records[sample.policy_category_id] = sample
            self._org_name_index[
                (sample.organization_id, normalize_category_name(sample.category_name))
            ] = sample.policy_category_id

    def find_by_normalized_name(
        self, organization_id: UUID, normalized_name: str
    ) -> PolicyCategoryModel | None:
        """Return a copy of the matching category within the organization, if any."""
        with self._lock:
            category_id = self._org_name_index.get((organization_id, normalized_name))
            if category_id is None:
                return None
            return replace(self._records[category_id])

    def create_category(self, category: PolicyCategoryModel) -> PolicyCategoryModel:
        """Atomically verify organization uniqueness and insert the category."""
        normalized_name = normalize_category_name(category.category_name)
        key = (category.organization_id, normalized_name)
        with self._lock:
            if key in self._org_name_index:
                raise PolicyCategoryConflictException("Category already exists")
            stored = replace(category)
            self._records[stored.policy_category_id] = stored
            self._org_name_index[key] = stored.policy_category_id
            return replace(stored)
