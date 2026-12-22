# API

Open `http://localhost:8000/docs` for live OpenAPI schemas and request syntax. The versioned API is under `/api/v1`. Readiness and liveness are exposed at `/ready` and `/health`.

| Area | Routes |
| --- | --- |
| Authentication | `/auth/login`, `/auth/logout`, `/auth/me` |
| Governance | `/organizations`, `/organizations/{id}/verify`, `/users`, `/policy` |
| Inventory | `/medicines`, `/medicines/export`, `/medicines/{id}/history`, `/archive` and `/submit` on batch resources |
| OCR | `/ocr/extract`, `/ocr/{id}`, `/ocr/{id}/image` |
| Review and expiry | `/verifications/pending`, `/verifications/{id}/{action}`, `/eligibility/{id}`, `/eligibility/evaluate/{id}`, `/expiry/summary`, `/expiry/upcoming`, `/expiry/refresh` |
| Demand and allocation | `/requests`, `/requests/{id}/cancel`, `/allocations/preview`, `/allocations/commit`, `/allocations/{id}` |
| Handover | `/transfers`, `/transfers/{id}/{action}`, `/transfers/{id}/qr`, `/transfers/lookup/{reference}` |
| Governance evidence | `/audit/events`, `/audit/export`, `/audit/verify`, `/notifications`, `/notifications/read-all` |
| Research | `/research/{kind}`, `/research/experiments`, `/research/experiments/{id}/export` |
| Dashboard | `/dashboard/summary` |

State-changing authenticated browser calls send the `X-CSRF-Token` header with the CSRF cookie value. Pagination uses `page` and `limit` and returns `items`, `total`, `page` and `limit`. Applicable list endpoints accept `q`, `status` and `sort`. An allocation commit repeats the strategy, request IDs, preview quantity tuples and an idempotency key. Stale plans return HTTP 409 and require a new preview.

Errors use `detail` with optional field-level `issues`. Authentication, authorization, unavailable resources, invalid state and invalid input are represented by 401, 403, 404, 409 and 422 respectively, with 503 for unavailable required dependencies.
