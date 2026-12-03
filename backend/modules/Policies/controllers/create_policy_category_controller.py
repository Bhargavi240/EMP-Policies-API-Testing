"""Controller for POL-API-014 (Create Policy Category)."""

import json

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from modules.Policies.dependencies import (
    get_create_policy_category_service,
    require_hr_category_creator,
)
from modules.Policies.exceptions import (
    MalformedRequestException,
    RequestValidationException,
    UnsupportedMediaTypeException,
    resolve_request_id,
)
from modules.Policies.schemas.create_policy_category_schema import (
    CreatePolicyCategoryRequest,
    CreatePolicyCategoryResponse,
    ErrorResponseEnvelope,
)
from modules.Policies.services.create_policy_category_service import(
    AuthenticatedCaller,
    CreatePolicyCategoryService,
)

router = APIRouter(tags=["Policies"])


@router.post(
    "/api/v1/policy-categories",
    status_code=status.HTTP_201_CREATED,
    response_model=CreatePolicyCategoryResponse,
    responses={
        400: {"model": ErrorResponseEnvelope, "description": "Malformed request"},
        401: {"model": ErrorResponseEnvelope, "description": "Unauthenticated"},
        403: {"model": ErrorResponseEnvelope, "description": "Access denied"},
        409: {"model": ErrorResponseEnvelope, "description": "Conflict"},
        415: {"model": ErrorResponseEnvelope, "description": "Unsupported media type"},
        422: {"model": ErrorResponseEnvelope, "description": "Validation error"},
        500: {"model": ErrorResponseEnvelope, "description": "Internal error"},
        503: {"model": ErrorResponseEnvelope, "description": "Dependency unavailable"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": CreatePolicyCategoryRequest.model_json_schema(),
                }
            },
        }
    },
)
async def create_policy_category(
    request: Request,
    current_user: AuthenticatedCaller = Depends(require_hr_category_creator),
    service: CreatePolicyCategoryService = Depends(get_create_policy_category_service),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> JSONResponse:
    """Create a new policy category for the authenticated HR user's organization."""
    request_id = resolve_request_id(request)

    if request.query_params:
        raise RequestValidationException(
            "Unsupported query parameters are not allowed",
            details=[
                {"field": f"query.{key}", "message": "Unsupported query parameter"}
                for key in request.query_params.keys()
            ],
        )

    raw_content_type = request.headers.get("content-type", "")
    media_type = raw_content_type.split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise UnsupportedMediaTypeException()

    raw_bytes = await request.body()
    if not raw_bytes:
        raise MalformedRequestException("Request body must not be empty")

    try:
        parsed_body = json.loads(raw_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MalformedRequestException("Malformed JSON request body") from exc

    if not isinstance(parsed_body, dict):
        raise MalformedRequestException("Request body must be a JSON object")

    try:
        validated_payload = CreatePolicyCategoryRequest.model_validate(parsed_body)
    except ValidationError as exc:
        details = [
            {
                "field": "body." + ".".join(str(part) for part in err.get("loc", ())),
                "message": str(err.get("msg", "Invalid value")),
            }
            for err in exc.errors()
        ]
        raise RequestValidationException("Validation error", details=details) from exc

    category_data = service.create_policy_category(
        caller=current_user,
        category_name=validated_payload.categoryName,
        idempotency_key=idempotency_key,
    )

    response_payload = CreatePolicyCategoryResponse(
        data=category_data,
        requestId=request_id,
    )
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=response_payload.model_dump(mode="json"),
        headers={
            "X-Request-Id": request_id,
            "Cache-Control": "no-store",
        },
    )
