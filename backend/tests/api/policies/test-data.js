import crypto from "node:crypto";
import { MOCK_TOKENS } from "./config.js";

/**
 * Reusable test data, payload builders, and contract expectations for POL-API-014
 * (POST /api/v1/policy-categories). Derived strictly from the backend implementation.
 */

/**
 * Used by: Successful Category Creation tests (UUID & SHA-256 ETag format assertions).
 */
export const UUID_V4_OR_ANY_REGEX =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const SHA256_LOWERCASE_HEX_REGEX = /^[0-9a-f]{64}$/;

/**
 * Used by: All response header and envelope assertions in policy_category.test.js.
 */
export const EXPECTED_HEADERS = Object.freeze({
  cacheControl: "no-store",
  contentTypePrefix: "application/json",
});

/**
 * Used by: Request payload construction in policy_category.test.js to avoid repeating
 * JSON.stringify({ categoryName }) across individual test cases.
 */
export function buildCreateCategoryBody(categoryName) {
  return JSON.stringify({ categoryName });
}

/**
 * Used by: Valid creation, whitespace trimming, X-Request-Id echo, cross-org,
 * idempotency, duplicate check, and negative auth/media/query-param setup payloads.
 */
export function createUniqueCategoryName(prefix = "Policy Category") {
  const uniqueSuffix = `${Date.now()}-${crypto.randomBytes(4).toString("hex")}`;
  return `${prefix} ${uniqueSuffix}`;
}

/**
 * Used by: Boundary length test (200-character max categoryName).
 */
export function createExactLengthCategoryName(length, prefix = "Boundary") {
  const uniquePart = `${Date.now()}${crypto.randomBytes(3).toString("hex")}`;
  const base = `${prefix}-${uniquePart}-`;
  if (base.length >= length) {
    return base.slice(0, length);
  }
  return base + "x".repeat(length - base.length);
}

const ASCII_ONE_CHAR_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

/**
 * Used by: Boundary length test (1-character min categoryName).
 * Rotates across unused 1-character values because the backend uses an in-memory
 * store with no DELETE endpoint.
 */
export function createOneCharCategoryCandidates(extraFallbackCount = 10) {
  const candidates = [...ASCII_ONE_CHAR_ALPHABET];
  for (let i = candidates.length - 1; i > 0; i -= 1) {
    const j = crypto.randomInt(i + 1);
    [candidates[i], candidates[j]] = [candidates[j], candidates[i]];
  }
  for (let i = 0; i < extraFallbackCount; i += 1) {
    candidates.push(String.fromCharCode(0x4e00 + crypto.randomInt(20992)));
  }
  return candidates;
}

/**
 * Used by: Idempotency replay and Idempotency-Key conflict tests.
 */
export function createUniqueIdempotencyKey(prefix = "idem-pol-014") {
  return `${prefix}-${Date.now()}-${crypto.randomBytes(4).toString("hex")}`;
}

/**
 * Pre-seeded categories in backend/modules/Policies/repositories/create_policy_category_repository.py.
 * Used by: Duplicate & Uniqueness Rules (409 CONFLICT) tests.
 */
export const SEEDED_CATEGORIES = Object.freeze({
  orgA: "Code of Conduct",
  orgB: "Leave",
});

/**
 * Used by: Authentication & Authorization -> 401 UNAUTHORIZED parameterized tests.
 */
export const UNAUTHENTICATED_CASES = Object.freeze([
  {
    name: "missing Authorization header",
    authorizationHeader: undefined,
    expectedMessage: "Missing Authorization header",
  },
  {
    name: "empty Authorization header",
    authorizationHeader: "",
    expectedMessage: "Missing Authorization header",
  },
  {
    name: "non-Bearer scheme (Basic)",
    authorizationHeader: "Basic dXNlcjpwYXNz",
    expectedMessage: "Invalid Authorization header format",
  },
  {
    name: "Bearer scheme without token",
    authorizationHeader: "Bearer   ",
    expectedMessage: "Invalid Authorization header format",
  },
  {
    name: "unknown bearer token",
    authorizationHeader: `Bearer ${MOCK_TOKENS.unknown}`,
    expectedMessage: "Invalid or unknown bearer token",
  },
]);

/**
 * Used by: Authentication & Authorization -> 403 FORBIDDEN parameterized tests.
 */
export const FORBIDDEN_ROLE_CASES = Object.freeze([
  {
    name: "HR user without policies:category:create permission",
    token: MOCK_TOKENS.hrNoPermission,
  },
  {
    name: "EMPLOYEE role",
    token: MOCK_TOKENS.employee,
  },
  {
    name: "ADMIN role (even with permission)",
    token: MOCK_TOKENS.admin,
  },
  {
    name: "SUPER_ADMIN role (even with permission)",
    token: MOCK_TOKENS.superAdmin,
  },
]);

/**
 * Used by: Media Type & Malformed Body Handling -> 415 UNSUPPORTED_MEDIA_TYPE tests.
 */
export const UNSUPPORTED_MEDIA_TYPE_CASES = Object.freeze([
  {
    name: "missing Content-Type header",
    contentType: undefined,
  },
  {
    name: "text/plain Content-Type",
    contentType: "text/plain",
  },
  {
    name: "application/x-www-form-urlencoded Content-Type",
    contentType: "application/x-www-form-urlencoded",
  },
]);

/**
 * Used by: Media Type & Malformed Body Handling -> 400 BAD_REQUEST tests.
 */
export const MALFORMED_BODY_CASES = Object.freeze([
  {
    name: "empty request body",
    rawBody: "",
    expectedMessage: "Request body must not be empty",
  },
  {
    name: "invalid JSON syntax",
    rawBody: '{"categoryName": "Broken JSON"',
    expectedMessage: "Malformed JSON request body",
  },
  {
    name: "JSON array instead of object",
    rawBody: JSON.stringify(["Code of Conduct"]),
    expectedMessage: "Request body must be a JSON object",
  },
  {
    name: "JSON primitive string instead of object",
    rawBody: JSON.stringify("Workplace Safety"),
    expectedMessage: "Request body must be a JSON object",
  },
  {
    name: "JSON primitive number instead of object",
    rawBody: "12345",
    expectedMessage: "Request body must be a JSON object",
  },
]);

/**
 * Used by: Request & Schema Validation -> 422 VALIDATION_ERROR parameterized tests.
 */
export const VALIDATION_ERROR_CASES = Object.freeze([
  {
    name: "missing required categoryName field",
    payload: {},
    expectedField: "body.categoryName",
  },
  {
    name: "extra unknown field (extra=forbid)",
    payload: {
      categoryName: "Valid Name",
      unexpectedField: "not-allowed",
    },
    expectedField: "body.unexpectedField",
  },
  {
    name: "empty categoryName string",
    payload: { categoryName: "" },
    expectedField: "body.categoryName",
  },
  {
    name: "whitespace-only categoryName string",
    payload: { categoryName: "    \t  " },
    expectedField: "body.categoryName",
  },
  {
    name: "categoryName exceeding 200 characters (201 chars)",
    payload: { categoryName: "a".repeat(201) },
    expectedField: "body.categoryName",
  },
  {
    name: "numeric categoryName (StrictStr violation)",
    payload: { categoryName: 12345 },
    expectedField: "body.categoryName",
  },
  {
    name: "boolean categoryName (StrictStr violation)",
    payload: { categoryName: true },
    expectedField: "body.categoryName",
  },
  {
    name: "null categoryName (StrictStr violation)",
    payload: { categoryName: null },
    expectedField: "body.categoryName",
  },
  {
    name: "array categoryName (StrictStr violation)",
    payload: { categoryName: ["Safety"] },
    expectedField: "body.categoryName",
  },
]);

/**
 * Used by: Idempotency Handling -> 422 VALIDATION_ERROR header tests.
 */
export const INVALID_IDEMPOTENCY_HEADER_CASES = Object.freeze([
  {
    name: "whitespace-only Idempotency-Key header",
    idempotencyKey: "   ",
  },
  {
    name: "Idempotency-Key header exceeding 255 characters",
    idempotencyKey: "k".repeat(256),
  },
]);
