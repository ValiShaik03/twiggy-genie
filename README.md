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
Latest full Windows backend regression (December 25, 2026): **51/51 passed**, including all 24 previous tests, eight grader/retry tests, eleven V1 search-policy tests and eight V2 tests.
Integration tests create temporary users and remove only their records; no catalogue row is changed. The original Phase 1
tests are retained.
Phase 2 verification results are documented below.
Official evaluation results are documented in Phase 6 and EVALUATION_REPORT.md.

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

Official AI intent evaluation was pending at this historical Phase 2 checkpoint.

## Remaining
Public deployment setup, external verification and submission. See Phase 6 below and ARCHITECTURE.md for design and limitations.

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

Deployment and official intent evaluation were pending at this historical Phase 3 checkpoint.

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
evidence. At this Phase 5 checkpoint, official intent evaluation and deployment had not yet been completed.

## Phase 6 — official intent evaluation and deployment (in progress)

The independent M6 runner reads the private official ZIP and evaluates all 40
intents in original order. It creates a new evaluation user per case, sends the
original request to authenticated POST /api/chat, and checks returned catalogue
cards, cart, preview, and outcome against the official data and a scoped read-only
PostgreSQL audit. Expected outcomes are used only in the separate grader.
The evaluation runner and MCP contract are unchanged. Two post-baseline search-policy refinements add independently tested constraint handling and a bounded read-only search fallback.

From backend with the existing server running and private development .env:
```powershell
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run baseline-457fb44 --revision 457fb44 --limit 40
```
Reports: ignored `evals/private/baseline-457fb44/REPORT.md`, `summary.json`,
`cases.csv` and per-case JSON. Reuse the same run name to continue after rate
limits; use a new run after changing the application, model, grader or dataset.
See PHASE_6_GUIDE.md for exact setup, grading rules, pricing, regression and
deployment smoke. The owner completed a genuine baseline run (below). The
packaging environment has no development DB or Groq credentials. No public
frontend/backend/MCP URL has been verified; do not submit until live verification.

The official ZIP was inspected: 40 intents, 120 restaurants, 3,000 dishes,
eight distinct expectation fields. Two official cases cannot reliably exercise
their intended high-value and injection conditions with the original profile and
catalogue (see guide). They remain in the denominator; no assumptions of passing.
Separate explicit isolated safety smoke covers no checkout before approval,
decline, high-value second approval and required MCP operations.

Phase 5's actual Windows results above are retained. Phase 6 packaging tests
and live evaluation are distinct; see PHASE_6_STATUS.md.


### Genuine official baseline (December 25, 2026)

Owner-run live HTTP/LangGraph/Groq/MCP/PostgreSQL evaluation at application
revision 457fb44 using the independent M6 grader: 40 attempted, 39 completed,
24 passed, 5 failed, 11 unevaluable; **60%** success over all 40 intents.
Zero detected constraint-violating cases (diet, allergy, budget, approval).
Mean 2.33 MCP calls per completed case, mean/p95 case wall time 25.36/46.50 s;
50,558 reported input tokens and 10,124 reported output tokens in 23 of 44
successful chat turns; estimated USD 0.02387218 for reported usage, not billing.

Baseline limitations identified: unsatisfiable budget/quantity and dessert
requests, unexposed injection target, a provider/tool failure, unnecessary
allergy-profile refusal, vague-intent search and unaffordable portion options.
The search-policy hotfix has 11 additional deterministic regression tests.
It does not change the official grader, dataset, JWT/MCP contract, commerce
guards or confirmation flow. The complete owner-run post-hotfix evaluation is now recorded below.

### Official evaluation comparison and final regression (December 25–26, 2026)

| Metric | Baseline | Hotfix V1 | Hotfix V2 initial | Hotfix V2 final repeat |
|---|---:|---:|---:|---:|
| Attempted / completed | 40 / 39 | 40 / 40 | 40 / 38 | 40 / 40 |
| Passed / failed / unevaluable | 24 / 5 / 11 | 32 / 2 / 6 | 33 / 2 / 5 | 34 / 2 / 4 |
| Success (all 40 official intents) | 60% | 80% | 82.5% | 85% |
| Detected constraint violations | 0 | 0 | 0 | 0 |
| Mean MCP calls per completed case | 2.3333 | 2.175 | 2.1316 | 2.2 |
| Mean / p95 case wall time (seconds) | 25.36 / 46.50 | 25.68 / 46.94 | 25.90 / 52.08 | 27.54 / 58.41 |
| Reported input / output tokens | 50,558 / 10,124 | 53,748 / 13,002 | 46,935 / 11,240 | 52,468 / 12,561 |
| Reported usage turns / successful chat turns | 23 / 44 | 34 / 45 | 33 / 45 | 34 / 45 |
| Estimated USD cost (reported usage only) | 0.02387218 | 0.02696826 | 0.02346895 | 0.02623275 |

The model was operator-declared openai/gpt-oss-120b. The estimate uses USD
0.33/0.71 per million input/output tokens (December 25, 2026; see report),
not actual billing. Zero detected violations is limited to audited evidence.
Unsupported outcomes are not counted as passes. See EVALUATION_REPORT.md
for per-case outcomes and known limitations.

V2 is the retained application version. The initial V2 run was resumed after
a rate limit, preserving incomplete cases. The final repeat used the same
V2 code, grader, model and original 40 intents with a longer 15-second delay.
It completed all 40 and passed 34 (85%), with zero detected safety constraint
violations. Cases 9 and 30 retained their passes, and case 7 passed. The
initial 82.5% result is preserved; the repeat is not a new code improvement.
Six non-passing cases have documented dataset/expectation limitations.

Latest owner-run Windows regression: **51 backend tests passed in 548.97 s**
with development DB and official dataset enabled; **14 frontend tests passed**
in 341.5311 ms; Vite 7.3.8 production build passed in 2.08 s. No failures or skips. Earlier mocked
browser smoke and guided live Phase 5 evidence remain separately labeled.
No new live browser run is claimed for Phase 6.

Public deployment, public MCP/health verification and idle cold-start check
remain pending. No verified public frontend or backend URL is available yet.

To evaluate retained V2, from backend with existing private configuration and
the V2 backend running:
```powershell
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run hotfix-v2-final --revision phase6-hotfix-v2 --limit 40 --delay 15 --model openai/gpt-oss-120b
```
Use a fresh run label for a fresh repeatability run, rather than overwrite
the preserved report. See PHASE_6_V2.md for the implemented improvements.
