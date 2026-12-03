"""FastAPI dependencies and isolated local mock authentication for Policies."""

import os
from uuid import UUID

from fastapi import Depends, Header

from modules.Policies.exceptions import (
    DependencyUnavailableException,
    ForbiddenAccessException,
    UnauthenticatedException,
)
from modules.Policies.repositories.create_policy_category_repository import (
    MOCK_ORG_A_ID,
    MOCK_ORG_B_ID,
    InMemoryPolicyCategoryRepository,
)
from modules.Policies.services.create_policy_category_service import (
    POLICY_CATEGORY_CREATE_PERMISSION,
    AuthenticatedCaller,
    CreatePolicyCategoryService,
    InMemoryIdempotencyStore,
    MockAuditLogger,
    MockTransactionManager,
)

# Predefined server-side mock identities for local development only.
# Arbitrary caller-supplied role or organization headers are never trusted.
MOCK_TOKEN_IDENTITIES: dict[str, AuthenticatedCaller] = {
    "mock-hr-authorized-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111101"),
        organization_id=MOCK_ORG_A_ID,
        role="HR",
        permissions=frozenset({POLICY_CATEGORY_CREATE_PERMISSION}),
        is_active=True,
    ),
    "mock-hr-no-permission-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111102"),
        organization_id=MOCK_ORG_A_ID,
        role="HR",
        permissions=frozenset(),
        is_active=True,
    ),
    "mock-employee-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111103"),
        organization_id=MOCK_ORG_A_ID,
        role="EMPLOYEE",
        permissions=frozenset(),
        is_active=True,
    ),
    "mock-admin-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111104"),
        organization_id=MOCK_ORG_A_ID,
        role="ADMIN",
        permissions=frozenset({POLICY_CATEGORY_CREATE_PERMISSION}),
        is_active=True,
    ),
    "mock-super-admin-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111105"),
        organization_id=MOCK_ORG_A_ID,
        role="SUPER_ADMIN",
        permissions=frozenset({POLICY_CATEGORY_CREATE_PERMISSION}),
        is_active=True,
    ),
    "mock-hr-other-org-token": AuthenticatedCaller(
        user_id=UUID("11111111-1111-4111-8111-111111111106"),
        organization_id=MOCK_ORG_B_ID,
        role="HR",
        permissions=frozenset({POLICY_CATEGORY_CREATE_PERMISSION}),
        is_active=True,
    ),
}

_repository_singleton = InMemoryPolicyCategoryRepository()
_idempotency_store_singleton = InMemoryIdempotencyStore()
_transaction_manager_singleton = MockTransactionManager()
_audit_logger_singleton = MockAuditLogger()


def is_mock_auth_enabled() -> bool:
    """Allow mock authentication only when explicitly enabled in local development."""
    app_env = os.getenv("APP_ENV", "local").strip().lower()
    explicit_flag = os.getenv("EMP_ENABLE_MOCK_AUTH", "false").strip().lower()
    return app_env == "local" and explicit_flag == "true"


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> AuthenticatedCaller:
    """Authenticate caller using isolated local mock bearer tokens."""
    if not is_mock_auth_enabled():
        raise DependencyUnavailableException(
            "Authentication dependency unavailable; mock authentication is disabled"
        )

    if not authorization:
        raise UnauthenticatedException("Missing Authorization header")

    parts = authorization.strip().split(" ", maxsplit=1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise UnauthenticatedException("Invalid Authorization header format")

    token = parts[1].strip()
    identity = MOCK_TOKEN_IDENTITIES.get(token)
    if identity is None:
        raise UnauthenticatedException("Invalid or unknown bearer token")

    return identity


def require_hr_category_creator(
    current_user: AuthenticatedCaller = Depends(get_current_user),
) -> AuthenticatedCaller:
    """Enforce HR role and explicit category creation permission."""
    if (
        not current_user.is_active
        or current_user.organization_id is None
        or current_user.role != "HR"
        or POLICY_CATEGORY_CREATE_PERMISSION not in current_user.permissions
    ):
        raise ForbiddenAccessException("Access denied")
    return current_user


def get_create_policy_category_service() -> CreatePolicyCategoryService:
    """Provide the CreatePolicyCategoryService wired with in-memory dependencies."""
    return CreatePolicyCategoryService(
        repository=_repository_singleton,
        idempotency_store=_idempotency_store_singleton,
        transaction_manager=_transaction_manager_singleton,
        audit_logger=_audit_logger_singleton,
    )
