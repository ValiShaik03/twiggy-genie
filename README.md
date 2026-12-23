# Twiggy Genie

India AI Open Round 2 — simulated food ordering through AI assistants.

## Implemented (Phase 1 + Phase 2)

- FastAPI, React + Vite, Supabase PostgreSQL, Argon2 and JWT.
- User registration, login, profile and fresh evaluation users.
- Original competition catalogue importer preserving restaurant and dish IDs.
- Authenticated restaurant/menu search, compatible dish filters, sorting and pagination.
- Estimated ETA, cart editing, budget controls, expiring previews, high-value reconfirmation.
- Simulated orders, immutable purchase prices, tracking, cancellation and per-user isolation.
- No real payments or deliveries. No runtime LLM or MCP yet.

## Setup
Use PHASE_1_GUIDE.md to set up Windows, dependencies, PostgreSQL and the original catalogue.
For existing Phase 1 installations, apply database/002_commerce.sql once, then follow
PHASE_2_GUIDE.md. Do not run database/001_initial_schema.sql again or reseed the catalogue.
Keep backend/.env, official ZIP and certificate private. Use a development database for tests.

## Evaluation token
POST /api/eval/token with Content-Type: application/json:
```json
{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}
```
Response: {"token":"..."} — creates a fresh isolated user.
Use Authorization: Bearer TOKEN for protected requests.
The same validated JWT will authenticate /mcp in a later phase.

## Commerce API
All routes below require bearer authentication.

- GET /api/restaurants — typed filters: city, cuisine, q, diet, veg_type, min_price,
  max_price, min_rating (restaurant), min_dish_rating, min_spice, max_spice,
  max_eta_minutes, sort, page, page_size.
- GET /api/restaurants/{restaurant_id}/menu — same filters.
- GET /api/cart; POST /api/cart/items; PUT/DELETE /api/cart/items/{dish_id}.
- PUT /api/cart/budget — set an explicitly requested cart budget or null to revert to default.
- POST /api/orders/preview — five-minute, single-use preview.
- POST /api/orders/confirm-high-value — separate explicit acknowledgement for total > INR 2000.
- POST /api/orders/place — requires the valid confirmation_id.
- GET /api/orders/{order_id}; POST /api/orders/{order_id}/cancel.

Swagger: http://localhost:8000/docs. All prices are INR and Decimal response values
are JSON strings so precision is preserved. Use the order ID to recover the status
of a successful checkout; retrying the same confirmation never places another order.

## Test instructions
From backend in PowerShell:
```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -q
Remove-Item Env:RUN_DB_TESTS
```
Expected 8 passed, if all existing and new tests pass. Integration tests create temporary
users and remove only their records; no catalogue row is changed. The original Phase 1
tests are retained.
Phase 2 verification results are documented below.
No official agent evaluation metrics are claimed yet.

## Phase 2 Verification Results

Tested on December 23, 2026.

- Python: 3.12.10
- Platform: Windows
- Total automated tests: 8
- Passed: 8
- Failed: 0
- Warnings: 1 (Starlette deprecation warning)
- Execution time: 194.20 seconds

**Official catalogue integrity:**
- 120 unique restaurants
- 3,000 unique dishes
- Zero orphan dishes

Commerce lifecycle, dietary restrictions, allergens,
budget enforcement, order confirmation, concurrent
checkout, cancellation and user isolation verified.

Official AI intent evaluations are pending.

## Remaining
MCP Streamable HTTP, LangGraph/Groq agent, chat UI, official evaluation runner
and deployment hardening. See ARCHITECTURE.md for design and remaining limitations.
