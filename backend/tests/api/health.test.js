import { describe, expect, it } from "vitest";

const DEFAULT_BASE_URL = "http://127.0.0.1:8000";
const HEALTH_ENDPOINT = "/health";
const REQUEST_TIMEOUT_MS = Number(
  process.env.API_REQUEST_TIMEOUT_MS || 5000
);

function resolveLocalBaseUrl(rawUrl) {
  const candidate = (rawUrl || DEFAULT_BASE_URL).trim().replace(/\/+$/, "");
  const parsed = new URL(candidate);
  const allowedHosts = new Set(["127.0.0.1", "localhost", "::1", "[::1]"]);
  if (!allowedHosts.has(parsed.hostname)) {
    throw new Error(
      `Refusing to run health API tests against non-local host "${parsed.hostname}". Set API_BASE_URL to localhost or 127.0.0.1.`
    );
  }
  return candidate;
}

const API_BASE_URL = resolveLocalBaseUrl(process.env.API_BASE_URL);

describe("Integration Gateway - Health API (GET /health)", () => {
  it("GET /health returns 200 OK with service health status", async () => {
    const response = await fetch(`${API_BASE_URL}${HEALTH_ENDPOINT}`, {
      method: "GET",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });

    const body = await response.json();

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toContain("application/json");
    expect(body).toEqual({ status: "ok" });
  });
});
