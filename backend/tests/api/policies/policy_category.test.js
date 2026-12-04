import { describe, expect, it } from "vitest";
import {
  API_BASE_URL,
  ENDPOINTS,
  MOCK_TOKENS,
  REQUEST_TIMEOUT_MS,
} from "./config.js";
import {
  EXPECTED_HEADERS,
  FORBIDDEN_ROLE_CASES,
  INVALID_IDEMPOTENCY_HEADER_CASES,
  MALFORMED_BODY_CASES,
  SEEDED_CATEGORIES,
  SHA256_LOWERCASE_HEX_REGEX,
  UNAUTHENTICATED_CASES,
  UNSUPPORTED_MEDIA_TYPE_CASES,
  UUID_V4_OR_ANY_REGEX,
  VALIDATION_ERROR_CASES,
  buildCreateCategoryBody,
  createExactLengthCategoryName,
  createOneCharCategoryCandidates,
  createUniqueCategoryName,
  createUniqueIdempotencyKey,
} from "./test-data.js";

/**
 * Send an HTTP request to POL-API-014 (/api/v1/policy-categories) using native fetch.
 */
async function sendPolicyCategoryRequest({
  method = "POST",
  headers = {},
  body,
  query = "",
}) {
  const url = `${API_BASE_URL}${ENDPOINTS.createPolicyCategory}${query}`;
  const response = await fetch(url, {
    method,
    headers,
    body,
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const text = await response.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null;
  }
  return { response, text, json };
}

function buildAuthorizedHeaders(token = MOCK_TOKENS.hrAuthorized, extra = {}) {
  return {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
    ...extra,
  };
}

function assertStandardResponseHeaders(response, expectedRequestId) {
  expect(response.headers.get("content-type")).toContain(
    EXPECTED_HEADERS.contentTypePrefix
  );
  expect(response.headers.get("cache-control")).toBe(
    EXPECTED_HEADERS.cacheControl
  );

  const responseRequestId = response.headers.get("x-request-id");
  expect(responseRequestId).toBeTruthy();
  if (expectedRequestId) {
    expect(responseRequestId).toBe(expectedRequestId);
  }
  return responseRequestId;
}

function assertErrorEnvelope(
  response,
  json,
  { expectedCode, expectedMessage, expectedRequestId }
) {
  const headerRequestId = assertStandardResponseHeaders(
    response,
    expectedRequestId
  );

  expect(json).toBeTypeOf("object");
  expect(json).not.toBeNull();
  expect(json.requestId).toBe(headerRequestId);
  expect(json.error).toBeTypeOf("object");
  expect(json.error.code).toBe(expectedCode);
  if (expectedMessage) {
    expect(json.error.message).toBe(expectedMessage);
  } else {
    expect(json.error.message).toBeTypeOf("string");
    expect(json.error.message.length).toBeGreaterThan(0);
  }
  expect(Array.isArray(json.error.details)).toBe(true);
}

describe("Policies API - POL-API-014 (POST /api/v1/policy-categories)", () => {
  describe("Successful Category Creation (201 Created)", () => {
    it("creates a policy category with valid HR token and returns full contract payload", async () => {
      const categoryName = createUniqueCategoryName("Workplace Safety");
      const { response, json } = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        body: buildCreateCategoryBody(categoryName),
      });

      expect(response.status).toBe(201);
      const headerRequestId = assertStandardResponseHeaders(response);

      expect(json).toEqual({
        data: {
          categoryId: expect.stringMatching(UUID_V4_OR_ANY_REGEX),
          categoryName,
          status: "ACTIVE",
          categoryETag: expect.stringMatching(SHA256_LOWERCASE_HEX_REGEX),
        },
        requestId: headerRequestId,
      });
    });

    it("trims leading and trailing whitespace and accepts Content-Type with charset", async () => {
      const trimmedName = createUniqueCategoryName("Trimmed Policy");
      const paddedName = `   ${trimmedName}   `;
      const { response, json } = await sendPolicyCategoryRequest({
        headers: {
          Authorization: `bearer ${MOCK_TOKENS.hrAuthorized}`,
          "Content-Type": "application/json; charset=utf-8",
        },
        body: buildCreateCategoryBody(paddedName),
      });

      expect(response.status).toBe(201);
      assertStandardResponseHeaders(response);
      expect(json.data.categoryName).toBe(trimmedName);
      expect(json.data.status).toBe("ACTIVE");
    });

    it("echoes a valid X-Request-Id header in both response header and body", async () => {
      const customRequestId = `req-${Date.now()}-policies`;
      const categoryName = createUniqueCategoryName("Request ID Echo");
      const { response, json } = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
          "X-Request-Id": customRequestId,
        }),
        body: buildCreateCategoryBody(categoryName),
      });

      expect(response.status).toBe(201);
      assertStandardResponseHeaders(response, customRequestId);
      expect(json.requestId).toBe(customRequestId);
    });

    it("accepts boundary categoryName lengths (1 character and 200 characters)", async () => {
      let oneCharName = null;
      let minRes = null;
      for (const candidate of createOneCharCategoryCandidates()) {
        const attempt = await sendPolicyCategoryRequest({
          headers: buildAuthorizedHeaders(),
          body: buildCreateCategoryBody(candidate),
        });
        oneCharName = candidate;
        minRes = attempt;
        if (attempt.response.status !== 409) {
          break;
        }
      }
      expect(minRes).not.toBeNull();
      expect(minRes.response.status).toBe(201);
      expect(minRes.json.data.categoryName).toBe(oneCharName);
      expect(minRes.json.data.categoryName).toHaveLength(1);

      const maxLenName = createExactLengthCategoryName(200);
      expect(maxLenName).toHaveLength(200);
      const maxRes = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        body: buildCreateCategoryBody(maxLenName),
      });
      expect(maxRes.response.status).toBe(201);
      expect(maxRes.json.data.categoryName).toBe(maxLenName);
    });

    it("allows creating the same category name in two different organizations", async () => {
      const sharedName = createUniqueCategoryName("Cross Org Policy");

      const orgARes = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized),
        body: buildCreateCategoryBody(sharedName),
      });
      expect(orgARes.response.status).toBe(201);

      const orgBRes = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrOtherOrg),
        body: buildCreateCategoryBody(sharedName),
      });
      expect(orgBRes.response.status).toBe(201);
      expect(orgBRes.json.data.categoryName).toBe(sharedName);
      expect(orgBRes.json.data.categoryId).not.toBe(
        orgARes.json.data.categoryId
      );
    });
  });

  describe("Idempotency Handling (Idempotency-Key)", () => {
    it("replays identical category data when Idempotency-Key and payload match", async () => {
      const categoryName = createUniqueCategoryName("Idempotent Policy");
      const idempotencyKey = createUniqueIdempotencyKey();

      const first = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
          "Idempotency-Key": idempotencyKey,
        }),
        body: buildCreateCategoryBody(categoryName),
      });
      expect(first.response.status).toBe(201);

      const replay = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
          "Idempotency-Key": idempotencyKey,
        }),
        body: buildCreateCategoryBody(`  ${categoryName}  `),
      });
      expect(replay.response.status).toBe(201);
      expect(replay.json.data).toEqual(first.json.data);
    });

    it("returns 409 CONFLICT when reusing Idempotency-Key with a different payload", async () => {
      const idempotencyKey = createUniqueIdempotencyKey("idem-conflict");
      const firstName = createUniqueCategoryName("Idem First");
      const secondName = createUniqueCategoryName("Idem Second");

      const first = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
          "Idempotency-Key": idempotencyKey,
        }),
        body: buildCreateCategoryBody(firstName),
      });
      expect(first.response.status).toBe(201);

      const conflict = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
          "Idempotency-Key": idempotencyKey,
        }),
        body: buildCreateCategoryBody(secondName),
      });
      expect(conflict.response.status).toBe(409);
      assertErrorEnvelope(conflict.response, conflict.json, {
        expectedCode: "CONFLICT",
        expectedMessage:
          "Idempotency-Key conflict with a different request payload",
      });
    });

    it.each(INVALID_IDEMPOTENCY_HEADER_CASES)(
      "returns 422 VALIDATION_ERROR for $name",
      async ({ idempotencyKey }) => {
        const { response, json } = await sendPolicyCategoryRequest({
          headers: buildAuthorizedHeaders(MOCK_TOKENS.hrAuthorized, {
            "Idempotency-Key": idempotencyKey,
          }),
          body: buildCreateCategoryBody(
            createUniqueCategoryName("Invalid Idem Header")
          ),
        });

        expect(response.status).toBe(422);
        assertErrorEnvelope(response, json, {
          expectedCode: "VALIDATION_ERROR",
          expectedMessage: "Validation error",
        });
        expect(json.error.details).toEqual([
          {
            field: "header.Idempotency-Key",
            message:
              "Idempotency-Key must be 1 to 255 non-whitespace characters",
          },
        ]);
      }
    );
  });

  describe("Duplicate & Uniqueness Rules (409 CONFLICT)", () => {
    it("returns 409 CONFLICT for pre-seeded Org A category regardless of casing", async () => {
      const { response, json } = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        body: buildCreateCategoryBody(SEEDED_CATEGORIES.orgA.toLowerCase()),
      });

      expect(response.status).toBe(409);
      assertErrorEnvelope(response, json, {
        expectedCode: "CONFLICT",
        expectedMessage: "Category already exists",
      });
    });

    it("returns 409 CONFLICT when creating a duplicate of a newly created category (case-insensitive)", async () => {
      const categoryName = createUniqueCategoryName("Duplicate Check");

      const created = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        body: buildCreateCategoryBody(categoryName),
      });
      expect(created.response.status).toBe(201);

      const duplicate = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        body: buildCreateCategoryBody(categoryName.toUpperCase()),
      });
      expect(duplicate.response.status).toBe(409);
      assertErrorEnvelope(duplicate.response, duplicate.json, {
        expectedCode: "CONFLICT",
        expectedMessage: "Category already exists",
      });
    });
  });

  describe("Authentication & Authorization (401 / 403)", () => {
    it.each(UNAUTHENTICATED_CASES)(
      "returns 401 UNAUTHORIZED for $name",
      async ({ authorizationHeader, expectedMessage }) => {
        const headers = { "Content-Type": "application/json" };
        if (authorizationHeader !== undefined) {
          headers.Authorization = authorizationHeader;
        }

        const { response, json } = await sendPolicyCategoryRequest({
          headers,
          body: buildCreateCategoryBody(createUniqueCategoryName("Unauth")),
        });

        expect(response.status).toBe(401);
        assertErrorEnvelope(response, json, {
          expectedCode: "UNAUTHORIZED",
          expectedMessage,
        });
      }
    );

    it.each(FORBIDDEN_ROLE_CASES)(
      "returns 403 FORBIDDEN for $name",
      async ({ token }) => {
        const { response, json } = await sendPolicyCategoryRequest({
          headers: buildAuthorizedHeaders(token),
          body: buildCreateCategoryBody(createUniqueCategoryName("Forbidden")),
        });

        expect(response.status).toBe(403);
        assertErrorEnvelope(response, json, {
          expectedCode: "FORBIDDEN",
          expectedMessage: "Access denied",
        });
      }
    );
  });

  describe("Media Type & Malformed Body Handling (415 / 400)", () => {
    it.each(UNSUPPORTED_MEDIA_TYPE_CASES)(
      "returns 415 UNSUPPORTED_MEDIA_TYPE for $name",
      async ({ contentType }) => {
        const headers = {
          Authorization: `Bearer ${MOCK_TOKENS.hrAuthorized}`,
        };
        if (contentType !== undefined) {
          headers["Content-Type"] = contentType;
        }

        const { response, json } = await sendPolicyCategoryRequest({
          headers,
          body: buildCreateCategoryBody(
            createUniqueCategoryName("Unsupported Media")
          ),
        });

        expect(response.status).toBe(415);
        assertErrorEnvelope(response, json, {
          expectedCode: "UNSUPPORTED_MEDIA_TYPE",
          expectedMessage: "Content-Type must be application/json",
        });
      }
    );

    it.each(MALFORMED_BODY_CASES)(
      "returns 400 BAD_REQUEST for $name",
      async ({ rawBody, expectedMessage }) => {
        const { response, json } = await sendPolicyCategoryRequest({
          headers: buildAuthorizedHeaders(),
          body: rawBody,
        });

        expect(response.status).toBe(400);
        assertErrorEnvelope(response, json, {
          expectedCode: "BAD_REQUEST",
          expectedMessage,
        });
      }
    );
  });

  describe("Request & Schema Validation (422 VALIDATION_ERROR)", () => {
    it("returns 422 VALIDATION_ERROR when query parameters are passed", async () => {
      const { response, json } = await sendPolicyCategoryRequest({
        headers: buildAuthorizedHeaders(),
        query: "?dryRun=true",
        body: buildCreateCategoryBody(createUniqueCategoryName("Query Param")),
      });

      expect(response.status).toBe(422);
      assertErrorEnvelope(response, json, {
        expectedCode: "VALIDATION_ERROR",
        expectedMessage: "Unsupported query parameters are not allowed",
      });
      expect(json.error.details).toEqual([
        {
          field: "query.dryRun",
          message: "Unsupported query parameter",
        },
      ]);
    });

    it.each(VALIDATION_ERROR_CASES)(
      "returns 422 VALIDATION_ERROR for $name",
      async ({ payload, expectedField }) => {
        const { response, json } = await sendPolicyCategoryRequest({
          headers: buildAuthorizedHeaders(),
          body: JSON.stringify(payload),
        });

        expect(response.status).toBe(422);
        assertErrorEnvelope(response, json, {
          expectedCode: "VALIDATION_ERROR",
          expectedMessage: "Validation error",
        });
        expect(json.error.details.length).toBeGreaterThan(0);
        expect(
          json.error.details.some((detail) => detail.field === expectedField)
        ).toBe(true);
      }
    );
  });

  describe("Unsupported HTTP Methods (405 METHOD_NOT_ALLOWED)", () => {
    it("returns 405 METHOD_NOT_ALLOWED for GET /api/v1/policy-categories", async () => {
      const { response, json } = await sendPolicyCategoryRequest({
        method: "GET",
        headers: {
          Authorization: `Bearer ${MOCK_TOKENS.hrAuthorized}`,
        },
      });

      expect(response.status).toBe(405);
      assertErrorEnvelope(response, json, {
        expectedCode: "METHOD_NOT_ALLOWED",
      });
    });
  });
});
