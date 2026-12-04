import { describe, expect, it } from "vitest";
import { API_BASE_URL, ENDPOINTS, REQUEST_TIMEOUT_MS } from "./config.js";

describe("Policies Integration Gateway - Health API (GET /health)", () => {
  it("GET /health returns 200 OK with service health status", async () => {
    const response = await fetch(`${API_BASE_URL}${ENDPOINTS.health}`, {
      method: "GET",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });

    const body = await response.json();

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toContain("application/json");
    expect(body).toEqual({ status: "ok" });
  });
});
