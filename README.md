# Twiggy Genie

India AI Open Round 2 — simulated food ordering through AI assistants.

## Implemented (Phases 1–5)

- FastAPI, React + Vite, Supabase PostgreSQL, Argon2 and JWT.
- User registration, login, profile and fresh evaluation users.
- Original competition catalogue importer preserving restaurant and dish IDs.
- Authenticated restaurant/menu search, compatible dish filters, sorting and pagination.
- Estimated ETA, cart editing, budget controls, expiring previews, high-value reconfirmation.
- Simulated orders, immutable purchase prices, tracking, cancellation and per-user isolation.
- Authenticated MCP Streamable HTTP adapter with structured tool schemas (Phase 3).
- LangGraph Genie chat backend with configurable Groq read-only search and deterministic commerce gates (Phase 4).
- Responsive React Genie workspace with real chat API integration, authoritative cart, safe approval controls, catalogue browsing and server-derived tracking (Phase 5).
- No real payments or deliveries.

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
The same validated JWT authenticates every MCP request at /mcp.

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

## MCP Streamable HTTP (Phase 3)

Endpoint: `http://localhost:8000/mcp` (exact path, no trailing slash).
Use Authorization: Bearer TOKEN from the evaluation-token endpoint above.
Official Python SDK `mcp==1.30.0`, stateless HTTP, JSON responses.
All tools use the same commerce services as REST with typed inputs and structured outputs.

Required: search_restaurants, get_menu, add_to_cart, view_cart, preview_order,
place_order, track_order, cancel_order.

Additional: set_quantity, remove_item, set_cart_budget, confirm_high_value.
The client must obtain actual user approval of the preview and separately approve
orders above INR 2000. No automatic budget increase, preview or confirmation.
This is preissued JWT authentication, not full OAuth discovery. See PHASE_3_GUIDE.md
for Inspector setup, host/origin allowlists, token usage, and manual verification.

## Test instructions
From backend in PowerShell:
```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -q
Remove-Item Env:RUN_DB_TESTS
```
Latest full backend regression (December 25, 2026): all 24 automated tests passed, including the 10 original Phase 1–3 tests and 14 Phase 4 tests.
Integration tests create temporary users and remove only their records; no catalogue row is changed. The original Phase 1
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
Official evaluation runner and deployment hardening. See ARCHITECTURE.md for design and remaining limitations.

## Phase 3 Verification Results

Tested on December 24, 2026.

- Python: 3.12.10
- Platform: Windows
- Total tests: 10
- Passed: 10
- Failed: 0
- Skipped: 0
- Warnings: 1 (Starlette deprecation warning)
- Execution time: 404.30 seconds

MCP Streamable HTTP and authenticated commerce
integration verified using the official Python MCP SDK.

All Phase 1 and Phase 2 tests continue to pass.

### Manual MCP Inspector Verification
Tested on December 24, 2026.

- MCP Inspector: v2.20.0
- Node.js: v24.24.0
- MCP protocol: 2025-11-25
- Transport: Streamable HTTP
- Authentication: Per-user JWT
- Tools discovered: 12/12
- Mandatory tools manually tested: 8/8

Verified restaurant search, menus, cart operations,
budget enforcement, dietary and allergen restrictions,
order previews, checkout, duplicate prevention,
tracking, cancellation and high-value reconfirmation.

Deployment and official AI intent evaluations
are pending.

## Phase 4 — Genie chat backend

POST /api/chat requires the existing bearer JWT. JSON: message (1–2000 chars),
request_id (UUID, unique per turn), optional conversation_id (UUID). Returns
assistant_message, conversation_id, request_id, authoritative cart (or null if unavailable),
pending_confirmation, preview/order when applicable, safe tool traces, latency_ms and
provider token usage. Costs are unavailable (null). LangGraph routes deterministic
commerce gates and configurable Groq catalogue discovery through the real MCP client.
Apply database/003_chat.sql once; append GROQ_API_KEY, GROQ_MODEL and GENIE_MCP_URL
to existing backend/.env. Do not reseed. See PHASE_4_GUIDE.md for Windows setup,
full regression suite, manual Groq demo and limitations. Phase 5 adds the chat UI;
official intent evaluation is not implemented.

## Phase 4 verification (December 24, 2026)

Development machine: Windows, Python 3.12.10, pytest 9.2.0.
Full suite: **24 passed, 0 failed, 0 skipped in 547.13 seconds (9:07)**.
No warning was reported in this run. All ten Phase 1–3 tests and fourteen
Phase 4 tests passed, including authenticated live development-database chat
integration with controlled fake model. The separate manual Swagger demonstration
used genuine Groq and authenticated MCP against the development database.

Manually verified: compatible catalogue search/menu, add-to-cart, multi-turn quantity,
budget rejection without cart change, explicit budget change, preview then approval,
normal simulated checkout, same-request replay, tracking, high-value two-turn approval
and checkout at INR 2058, budget reset and cleared cart.

After the hotfix, fresh live searches showed:
| Query | Before: relevant / returned | After: relevant / returned | Tokens before → after | Search calls before → after | Latency before → after |
|---|---:|---:|---:|---:|---:|
| Spicy vegetarian biryani under INR 300 | 8/10 | 9/9 | 2246 → 1164 | 2 → 1 | 19.704s → 14.390s |
| Paneer biryani under INR 400 | 0/0 (no results) | 10/10 | 7351 → 1247 | 3 → 1 | 22.422s → 15.672s |

These are two individual live query comparisons, not aggregate or official evaluation scores.
Windows async Psycopg compatibility uses `python run_server.py` from backend.
The original dataset and commerce guards are unchanged. At the Phase 4 milestone, no
chat UI, official intent evaluation, deployment or live payment was claimed. See PHASE_4_HOTFIX.md for design scope.

## Phase 5 — Genie web application

From backend, start the existing `python run_server.py` launcher. From frontend,
run `npm ci`, set `VITE_API_BASE_URL=http://localhost:8000` in frontend/.env
(public API base only), and run `npm run dev`. Allow the actual frontend origin
in backend FRONTEND_ORIGINS; never use wildcard CORS. Open the printed Vite URL.
No new migration, seed, frontend dependencies or backend changes.

Use signup/login, profile preferences, restaurant/menu discovery, Genie chat,
live cart, explicit order preview and deliberate one/two-step confirmation.
Order tracking reads actual status and cancellation uses the existing chat
policy. All ordering remains simulated. The browser holds JWT, conversation
history and working cart/order state in memory only; logout or 401 clears it.
The frontend never sends a hidden approval or calls the placement endpoint.
See PHASE_5_GUIDE.md for request recovery and the Windows acceptance checklist.

### Phase 5 verification (December 25, 2026)

| Check | Result |
|---|---|
| Windows frontend controller tests (mock API boundary) | 14 passed, 0 failed, 0 skipped |
| Windows production build (Vite 7.3.8) | Passed, 2.16 seconds |
| Windows full backend regression (Python 3.12.10, pytest 9.2.0, development DB and official dataset) | 24 passed, 0 failed, 0 skipped; 532.35 seconds |
| Chromium desktop/mobile smoke (mock HTTP API) | Passed |
| Guided live browser scenarios (user-provided screenshots) | 10/10 completed |

The live browser demonstration exercised authentication, real catalogue search and
tool trace, add-to-cart, quantity/budget rejection, preview/decline, normal checkout,
tracking, cancellation, high-value double approval, cart/budget reset, and visible
session isolation after changing accounts. A ₹228 dish was increased to two
portions (₹456); the third was rejected by the ₹500 cap. Normal checkout placed
₹456; a separate ₹286 order was cancelled after 29 seconds. A ₹2,288 order under
an explicitly set ₹3,000 cap required two approvals before placement. The cart
then returned to ₹0 and the default ₹500 budget. A new profile showed no orders
in that session. Backend ownership is covered separately by automated tests.

The search trace reported 14.64 seconds, 965 input and 157 output tokens; these
are measurements for one request, not aggregate or official evaluation metrics.
Earlier isolated packaging checks (19 backend passed, 5 skipped without DB/ZIP)
are superseded by the full Windows regression. The browser smoke uses synthetic
fixtures, not live commerce data. Live evidence was supplied by the project owner,
not independently rerun by the packaging environment.

Additional edge-case coverage (expired previews, stale profile/cart, request
retries, API errors, duplicate clicks and foreign-resource isolation) comes from
automated tests; not every optional manual checklist step has live screenshot
evidence. Official intent evaluation and deployment remain pending.
