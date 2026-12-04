# API Tests: Policies

## 1. What Is This Folder?

Black-box HTTP API automation tests for the **Policies** module (`POL-API-014`) and the Integration Gateway health endpoint (`GET /health`), written in JavaScript using **Vitest** and native `fetch()`.

## 2. Why Do We Need It?

It verifies that the live FastAPI endpoints enforce HTTP status codes, JSON request/response contracts, header rules, authentication/authorization checks, duplicate uniqueness, and idempotency without modifying backend code.

## 3. Main Responsibility

Maintaining isolated, deterministic HTTP test suites:
- [policy_category.test.js](policy_category.test.js) for **POL-API-014 (`POST /api/v1/policy-categories`)** only.
- [health.test.js](health.test.js) for **`GET /health`** only.

## 4. How It Works

Vitest loads configuration from [config.js](config.js) and fixtures/builders from [test-data.js](test-data.js), then sends live HTTP requests via `fetch()` to the locally running FastAPI server (`backend/integration/main.py`).

### Verified Backend Contract (`POL-API-014`)

- **Endpoint**: `POST /api/v1/policy-categories` (`GET /health` is tested separately in `health.test.js`)
- **Authentication**: `Authorization: Bearer <token>` (case-insensitive `bearer` scheme; requires `APP_ENV=local` and `EMP_ENABLE_MOCK_AUTH=true`)
- **Authorization**: Only active `HR` callers with `policies:category:create` permission (`403 FORBIDDEN` for `EMPLOYEE`, `ADMIN`, `SUPER_ADMIN`, or `HR` without permission)
- **Request Headers**: `Content-Type: application/json` (`415` otherwise), optional `Idempotency-Key` (`1..255` non-whitespace chars), optional `X-Request-Id` (`<= 128` printable chars)
- **Query Parameters**: Not allowed (`422 VALIDATION_ERROR`)
- **Request Body** (`CreatePolicyCategoryRequest`, `extra="forbid"`): `{ "categoryName": "<1-200 non-whitespace StrictStr>" }` (trimmed before save)
- **Success Response (`201 Created`)**: `{ "data": { "categoryId": "<uuid>", "categoryName": "<trimmed>", "status": "ACTIVE", "categoryETag": "<64-char sha256 hex>" }, "requestId": "<string>" }` with `X-Request-Id` and `Cache-Control: no-store`
- **Error Responses (`ErrorResponseEnvelope`)**: `400 BAD_REQUEST`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `405 METHOD_NOT_ALLOWED`, `409 CONFLICT`, `415 UNSUPPORTED_MEDIA_TYPE`, `422 VALIDATION_ERROR`, `503 SERVICE_UNAVAILABLE`

## 5. What This Folder Contains

```text
backend/tests/api/policies/
├── .gitkeep                 # Git directory placeholder
├── config.js                # Base URL, endpoint paths, timeout, env guards, mock token lookup
├── test-data.js             # Unique generators, payload builders, and scenario fixture matrices
├── policy_category.test.js  # Vitest suite strictly for POL-API-014 (/api/v1/policy-categories)
├── health.test.js           # Vitest suite strictly for GET /health
└── README.md                # Full QA setup, maintenance, execution, and result guide
```

## 6. File Responsibilities

| File | Purpose | Used By |
|---|---|---|
| `.gitkeep` | Preserves the directory in Git version control. | Git VCS |
| `config.js` | Centralizes local URL, endpoints, timeout, env validation, and mock token config. | `test-data.js`, `policy_category.test.js`, `health.test.js` |
| `test-data.js` | Stores unique data generators, `buildCreateCategoryBody()`, and parameterized error data sets. | `policy_category.test.js` |
| `policy_category.test.js` | Executes positive and negative HTTP API tests for `POL-API-014`. | Vitest CLI |
| `health.test.js` | Executes the `GET /health` availability check independently from category tests. | Vitest CLI |
| `README.md` | Documents dependencies, startup, env vars, test data maintenance, commands, and results. | QA & Developers |

## 7. Required Dependencies

- **Node.js & npm**: Node.js `v24.x` (provides native `fetch`, `AbortSignal.timeout`, and `node:crypto`) and npm `11.x`.
- **JavaScript Test Framework** (defined in root `package.json`):
  - `vitest` (`^3.2.4`, installed `3.2.7`)
  - `rollup` overridden to official `@rollup/wasm-node` (`^4.70.0`) so Vitest executes cleanly on Windows hosts where Application Control blocks unsigned native `.node` binaries.
- **Backend Runtime**: Python `3.14+` with `fastapi` (`0.165.1`) and `uvicorn` (`0.40.0`).

Install JS dependencies from the repository root (`C:\Users\hp\Desktop\API-design`):

```powershell
npm install
```

## 8. How `config.js` Works

1. **Production Guard**: Reads `TEST_ENV` (defaults to `"local"`) and throws immediately if `TEST_ENV !== "local"`.
2. **Local Host Guard**: `resolveLocalBaseUrl()` parses `API_BASE_URL` (defaults to `"http://127.0.0.1:8000"`) and rejects any host other than `127.0.0.1`, `localhost`, `::1`, or `[::1]`.
3. **Centralized Endpoints**: Exports `ENDPOINTS.createPolicyCategory` (`"/api/v1/policy-categories"`) and `ENDPOINTS.health` (`"/health"`).
4. **Timeout**: Reads `API_REQUEST_TIMEOUT_MS` (default `5000` ms).
5. **Mock Auth Tokens**: Reads `POLICY_TEST_*` environment variables with local mock token fallbacks matching `backend/modules/Policies/dependencies.py`. Real passwords or production tokens must never be stored here.

## 9. How `test-data.js` Is Maintained

- **Separation of Concerns**: All static fixtures, payload builders, and random generators live in `test-data.js`, keeping `policy_category.test.js` focused on assertions.
- **Avoiding Repetition**: `buildCreateCategoryBody(categoryName)` centralizes `JSON.stringify({ categoryName })`.
- **Fixed vs. Unique Data**:
  - Use **fixed data** (`SEEDED_CATEGORIES`, `UNAUTHENTICATED_CASES`, `FORBIDDEN_ROLE_CASES`, `VALIDATION_ERROR_CASES`, etc.) only when testing seeded conflicts or deterministic validation/error rules.
  - Use **unique generators** whenever duplicate conflicts are not intended.
- **Documented Mapping**: Every export in `test-data.js` includes a JSDoc comment naming the exact test group that consumes it.

### How to Generate Unique Test Data

- `createUniqueCategoryName(prefix)`: Appends `${Date.now()}-${randomHex}` so parallel or repeated runs never collide.
- `createExactLengthCategoryName(200)`: Builds a unique 200-character name for the max-length boundary test.
- `createOneCharCategoryCandidates()`: Produces a shuffled list of 36 single-character ASCII candidates plus 10 single-character BMP fallbacks so the 1-character test finds an unused character even across repeated runs.
- `createUniqueIdempotencyKey(prefix)`: Produces unique `Idempotency-Key` header values.

### How to Reuse Existing Test Data & Add a New Test Scenario

1. Add any new payload/fixture array or helper in `test-data.js` with a JSDoc comment explaining which scenario uses it.
2. Reuse `buildCreateCategoryBody()`, `createUniqueCategoryName()`, `buildAuthorizedHeaders()`, `sendPolicyCategoryRequest()`, `assertStandardResponseHeaders()`, and `assertErrorEnvelope()` inside `policy_category.test.js`.
3. Use `it.each(YOUR_CASES)` for parameterized negative/validation matrices so new cases require adding only one object in `test-data.js`.

## 10. How Test Data Is Cleaned or Reset

- **No Delete API Exists**: `POL-API-014` currently provides only `POST /api/v1/policy-categories` backed by `InMemoryPolicyCategoryRepository` (`backend/modules/Policies/repositories/create_policy_category_repository.py`). Do not assume a `DELETE` endpoint exists.
- **Avoiding Collisions**: Unique generators ensure new runs do not collide with prior records.
- **Full Reset**: Stop and restart the Uvicorn backend process to clear all test-created records and idempotency entries from memory (resetting to only the two seeded records: `"Code of Conduct"` in Org A and `"Leave"` in Org B).

## 11. Environment Variables

**Backend Process (Required for Local Mock Auth):**
- `APP_ENV=local`
- `EMP_ENABLE_MOCK_AUTH=true`

**Test Runner (Optional Overrides in `config.js`):**
- `TEST_ENV` (default: `local`)
- `API_BASE_URL` (default: `http://127.0.0.1:8000`)
- `API_REQUEST_TIMEOUT_MS` (default: `5000`)
- `POLICY_TEST_HR_TOKEN`, `POLICY_TEST_HR_OTHER_ORG_TOKEN`, `POLICY_TEST_HR_NO_PERMISSION_TOKEN`, `POLICY_TEST_EMPLOYEE_TOKEN`, `POLICY_TEST_ADMIN_TOKEN`, `POLICY_TEST_SUPER_ADMIN_TOKEN`, `POLICY_TEST_UNKNOWN_TOKEN`

## 12. Backend Startup Instructions (PowerShell, Local Only)

Open **Terminal 1** from `C:\Users\hp\Desktop\API-design`:

```powershell
Set-Location backend
$env:APP_ENV = "local"
$env:EMP_ENABLE_MOCK_AUTH = "true"
python -m uvicorn integration.main:app --host 127.0.0.1 --port 8000
```

Verify the server is healthy from **Terminal 2**:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

## 13. Test Execution Commands (PowerShell)

From the repository root (`C:\Users\hp\Desktop\API-design`):

- **Run all Policies API tests (`policy_category.test.js` + `health.test.js`) with verbose output:**
```powershell
npm run test:policies -- --reporter=verbose
```

- **Run only `POL-API-014` tests (`policy_category.test.js`):**
```powershell
npx vitest run backend/tests/api/policies/policy_category.test.js --reporter=verbose
```

- **Run only Health API tests (`health.test.js`):**
```powershell
npx vitest run backend/tests/api/policies/health.test.js --reporter=verbose
```

- **Run only `POL-API-014` Positive test cases (`6` cases):**
```powershell
npx vitest run backend/tests/api/policies/policy_category.test.js -t "Successful Category Creation|replays identical category data" --reporter=verbose
```

- **Run only `POL-API-014` Negative test cases (`33` cases):**
```powershell
npx vitest run backend/tests/api/policies/policy_category.test.js -t "returns 409|returns 422|returns 401|returns 403|returns 415|returns 400|returns 405" --reporter=verbose
```

## 14. How to Understand Test Results

- `Test Files  2 passed (2)`: Both `health.test.js` and `policy_category.test.js` completed with zero failures.
- `Tests  40 passed (40)` (or `39` in `policy_category.test.js` + `1` in `health.test.js`): Total collected and executed assertions.
- `skipped`: Appears only when filtering with `-t`; full runs should show `0` skipped.
- **Common Failures**:
  - `fetch failed` / `ECONNREFUSED`: Backend server is not running on `127.0.0.1:8000`.
  - `503 SERVICE_UNAVAILABLE`: Backend was started without `$env:APP_ENV = "local"` and `$env:EMP_ENABLE_MOCK_AUTH = "true"`.
  - `Refusing to run ...`: `TEST_ENV` or `API_BASE_URL` points to a non-local target.

## 15. Related Folders

- [API Tests Root](../README.md)
- [Policies Module](../../../modules/Policies/README.md)
