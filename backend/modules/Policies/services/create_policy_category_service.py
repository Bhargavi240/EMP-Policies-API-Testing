"""Business logic service for POL-API-014 (Create Policy Category)."""

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Protocol
from uuid import UUID

from modules.Policies.exceptions import (
    ForbiddenAccessException,
    PolicyCategoryConflictException,
    RequestValidationException,
)
from modules.Policies.models.policy_category_model import (
    PolicyCategoryModel,
    PolicyCategoryStatus,
)
from modules.Policies.repositories.create_policy_category_repository import (
    PolicyCategoryRepositoryProtocol,
    normalize_category_name,
)
from modules.Policies.schemas.create_policy_category_schema import PolicyCategoryData

logger = logging.getLogger(__name__)

POLICY_CATEGORY_CREATE_PERMISSION = "policies:category:create"
POL_API_014_ACTION = "POL-API-014:create_policy_category"
IDEMPOTENCY_TTL = timedelta(hours=24)


@dataclass(frozen=True)
class AuthenticatedCaller:
    """Server-verified caller identity context."""

    user_id: UUID
    organization_id: UUID | None
    role: str
    permissions: frozenset[str]
    is_active: bool = True


class TransactionManagerProtocol(Protocol):
    """Mockable transaction boundary interface (deferred until shared/database)."""

    def begin(self) -> None:
        """Start a unit of work."""

    def commit(self) -> None:
        """Commit the unit of work."""

    def rollback(self) -> None:
        """Roll back the unit of work."""


class MockTransactionManager:
    """In-memory no-op transaction coordinator placeholder."""

    def begin(self) -> None:
        logger.debug("MockTransactionManager.begin() called (in-memory no-op)")

    def commit(self) -> None:
        logger.debug("MockTransactionManager.commit() called (in-memory no-op)")

    def rollback(self) -> None:
        logger.debug("MockTransactionManager.rollback() called (in-memory no-op)")


class AuditLoggerProtocol(Protocol):
    """Mockable audit interface (deferred until shared audit service is built)."""

    def record_policy_category_created(
        self, *, caller: AuthenticatedCaller, category: PolicyCategoryModel
    ) -> None:
        """Record creation of a policy category."""


class MockAuditLogger:
    """Logs audit events locally instead of persisting to a shared audit store."""

    def record_policy_category_created(
        self, *, caller: AuthenticatedCaller, category: PolicyCategoryModel
    ) -> None:
        logger.info(
            "MOCK_AUDIT policy_category_created org_id=%s actor_id=%s category_id=%s",
            category.organization_id,
            caller.user_id,
            category.policy_category_id,
        )


@dataclass(frozen=True)
class IdempotencyEntry:
    """Cached idempotent response scoped to org, caller, action, and key."""

    payload_fingerprint: str
    result: PolicyCategoryData
    expires_at: datetime


class InMemoryIdempotencyStore:
    """Isolated in-memory idempotency store with 24-hour expiry."""

    def __init__(self, ttl: timedelta = IDEMPOTENCY_TTL) -> None:
        self._ttl = ttl
        self._lock = Lock()
        self._entries: dict[tuple[UUID, UUID, str, str], IdempotencyEntry] = {}

    def _purge_expired(self, now: datetime) -> None:
        expired_keys = [
            key for key, entry in self._entries.items() if entry.expires_at <= now
        ]
        for key in expired_keys:
            del self._entries[key]

    def get(
        self, scope_key: tuple[UUID, UUID, str, str], now: datetime
    ) -> IdempotencyEntry | None:
        """Return a non-expired idempotency entry if present."""
        with self._lock:
            self._purge_expired(now)
            return self._entries.get(scope_key)

    def save(
        self,
        scope_key: tuple[UUID, UUID, str, str],
        payload_fingerprint: str,
        result: PolicyCategoryData,
        now: datetime,
    ) -> None:
        """Store an idempotent result with a 24-hour TTL."""
        with self._lock:
            self._purge_expired(now)
            self._entries[scope_key] = IdempotencyEntry(
                payload_fingerprint=payload_fingerprint,
                result=result,
                expires_at=now + self._ttl,
            )


def compute_category_etag(record: PolicyCategoryModel) -> str:
    """Compute SHA-256 validator over the canonical policy category tuple."""
    updated_at_utc = record.updated_at.astimezone(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )
    canonical_array = [
        str(record.organization_id),
        str(record.policy_category_id),
        record.category_name,
        record.status.value,
        updated_at_utc,
    ]
    canonical_bytes = json.dumps(
        canonical_array,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical_bytes).hexdigest().lower()


def _fingerprint_payload(trimmed_category_name: str) -> str:
    """Compute canonical SHA-256 fingerprint for idempotency payload matching."""
    canonical = json.dumps(
        {"categoryName": trimmed_category_name},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class CreatePolicyCategoryService:
    """Service implementing POL-API-014 business rules."""

    def __init__(
        self,
        *,
        repository: PolicyCategoryRepositoryProtocol,
        idempotency_store: InMemoryIdempotencyStore,
        transaction_manager: TransactionManagerProtocol,
        audit_logger: AuditLoggerProtocol,
    ) -> None:
        self._repository = repository
        self._idempotency_store = idempotency_store
        self._transaction_manager = transaction_manager
        self._audit_logger = audit_logger

    def create_policy_category(
        self,
        *,
        caller: AuthenticatedCaller,
        category_name: str,
        idempotency_key: str | None = None,
    ) -> PolicyCategoryData:
        """Authorize caller, enforce business rules, and create a policy category."""
        self._authorize_caller(caller)
        assert caller.organization_id is not None

        trimmed_name = category_name.strip()
        if not trimmed_name or len(trimmed_name) > 200:
            raise RequestValidationException(
                "Validation error",
                details=[
                    {
                        "field": "body.categoryName",
                        "message": "categoryName must be 1 to 200 non-whitespace characters",
                    }
                ],
            )

        now = datetime.now(timezone.utc)
        scope_key: tuple[UUID, UUID, str, str] | None = None
        payload_fingerprint = _fingerprint_payload(trimmed_name)

        if idempotency_key is not None:
            normalized_key = idempotency_key.strip()
            if not normalized_key or len(normalized_key) > 255:
                raise RequestValidationException(
                    "Validation error",
                    details=[
                        {
                            "field": "header.Idempotency-Key",
                            "message": "Idempotency-Key must be 1 to 255 non-whitespace characters",
                        }
                    ],
                )
            scope_key = (
                caller.organization_id,
                caller.user_id,
                POL_API_014_ACTION,
                normalized_key,
            )
            existing_entry = self._idempotency_store.get(scope_key, now)
            if existing_entry is not None:
                if existing_entry.payload_fingerprint != payload_fingerprint:
                    raise PolicyCategoryConflictException(
                        "Idempotency-Key conflict with a different request payload"
                    )
                return existing_entry.result

        self._transaction_manager.begin()
        try:
            existing = self._repository.find_by_normalized_name(
                caller.organization_id,
                normalize_category_name(trimmed_name),
            )
            if existing is not None:
                raise PolicyCategoryConflictException("Category already exists")

            new_record = PolicyCategoryModel(
                policy_category_id=uuid.uuid4(),
                organization_id=caller.organization_id,
                category_name=trimmed_name,
                status=PolicyCategoryStatus.ACTIVE,
                created_at=now,
                updated_at=now,
            )
            created_record = self._repository.create_category(new_record)
            self._transaction_manager.commit()
        except Exception:
            self._transaction_manager.rollback()
            raise

        self._audit_logger.record_policy_category_created(
            caller=caller,
            category=created_record,
        )

        result = PolicyCategoryData(
            categoryId=created_record.policy_category_id,
            categoryName=created_record.category_name,
            status=created_record.status,
            categoryETag=compute_category_etag(created_record),
        )

        if scope_key is not None:
            self._idempotency_store.save(
                scope_key=scope_key,
                payload_fingerprint=payload_fingerprint,
                result=result,
                now=now,
            )

        return result

    @staticmethod
    def _authorize_caller(caller: AuthenticatedCaller) -> None:
        """Allow only active HR callers with explicit category creation permission."""
        if (
            not caller.is_active
            or caller.organization_id is None
            or caller.role != "HR"
            or POLICY_CATEGORY_CREATE_PERMISSION not in caller.permissions
        ):
            raise ForbiddenAccessException("Access denied")
