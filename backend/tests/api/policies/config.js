/**
 * Configuration for POL-API-014 (Create Policy Category) Vitest API tests.
 *
 * Uses environment variables for overrides and restricts execution to local
 * development endpoints with mock authentication tokens only.
 */

const DEFAULT_BASE_URL = "http://127.0.0.1:8000";

function resolveLocalBaseUrl(rawUrl) {
  const candidate = (rawUrl || DEFAULT_BASE_URL).trim().replace(/\/+$/, "");
  const parsed = new URL(candidate);
  const allowedHosts = new Set(["127.0.0.1", "localhost", "::1", "[::1]"]);
  if (!allowedHosts.has(parsed.hostname)) {
    throw new Error(
      `Refusing to run API tests against non-local host "${parsed.hostname}". Set API_BASE_URL to localhost or 127.0.0.1.`
    );
  }
  return candidate;
}

const TEST_ENV = (process.env.TEST_ENV || "local").trim().toLowerCase();
if (TEST_ENV !== "local") {
  throw new Error(
    `Refusing to run local mock-auth API tests when TEST_ENV="${TEST_ENV}". Only TEST_ENV="local" is supported.`
  );
}

export const API_BASE_URL = resolveLocalBaseUrl(process.env.API_BASE_URL);

export const ENDPOINTS = Object.freeze({
  health: "/health",
  createPolicyCategory: "/api/v1/policy-categories",
});

export const REQUEST_TIMEOUT_MS = Number(
  process.env.API_REQUEST_TIMEOUT_MS || 5000
);

export const TEST_ENVIRONMENT = Object.freeze({
  env: TEST_ENV,
  baseUrl: API_BASE_URL,
  timeoutMs: REQUEST_TIMEOUT_MS,
});

/**
 * Local mock bearer token identifiers defined in backend/modules/Policies/dependencies.py.
 * Environment variables allow overriding without hardcoding real credentials.
 */
export const MOCK_TOKENS = Object.freeze({
  hrAuthorized:
    process.env.POLICY_TEST_HR_TOKEN || "mock-hr-authorized-token",
  hrOtherOrg:
    process.env.POLICY_TEST_HR_OTHER_ORG_TOKEN || "mock-hr-other-org-token",
  hrNoPermission:
    process.env.POLICY_TEST_HR_NO_PERMISSION_TOKEN ||
    "mock-hr-no-permission-token",
  employee: process.env.POLICY_TEST_EMPLOYEE_TOKEN || "mock-employee-token",
  admin: process.env.POLICY_TEST_ADMIN_TOKEN || "mock-admin-token",
  superAdmin:
    process.env.POLICY_TEST_SUPER_ADMIN_TOKEN || "mock-super-admin-token",
  unknown: process.env.POLICY_TEST_UNKNOWN_TOKEN || "unknown-invalid-token",
});
