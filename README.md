# Twiggy Genie

**AccioJob India AI Open — AI Engineer / Build track (Round 2)**

Twiggy Genie is a simulated food-ordering assistant using natural-language
requests. It searches an original competition catalogue of 120 restaurants
and 3,000 dishes, builds a cart according to the user's preferences, and
requires explicit approval before any simulated checkout. No real food,
payments or deliveries are involved.

## Live demo and evaluator access

| Resource | URL |
|---|---|
| Web app | https://twiggy-genie-0jkf.onrender.com |
| FastAPI backend health | https://twiggy-genie-backend-ee2n.onrender.com/api/health |
| API documentation | https://twiggy-genie-backend-ee2n.onrender.com/docs |
| MCP Streamable HTTP | https://twiggy-genie-backend-ee2n.onrender.com/mcp |
| Public source | https://github.com/ValiShaik03/twiggy-genie |

The public login screen and backend health response (ok, connected) were
independently checked on December 26, 2026. The repository was confirmed
public. The owner reported successful live use of the latest order-history and
tracking changes. The expanded public deployment smoke on code revision
7cba86f passed on retry: health (1.50 s), all 12 MCP tools, mandatory
commerce operations, replay rejection, cancellation, saved history,
shorthand tracking, cross-user isolation, real Groq chat, decline and separate
high-value approval and checkout. The first attempt stopped with an
AssertionError of unconfirmed cause. Controlled idle/cold-start verification
remains pending; see [deployment runbook](DEPLOYMENT.md).

The subsequent frontend-only readiness improvement checks the actual health
endpoint before login/signup, shows a startup message, and stops after a bounded
90-second connection attempt. It never retries login, signup or checkout itself.
Local regression: 23/23 frontend tests and production build passed, plus the
Chromium mocked-API journey with two startup failures. The new frontend's live
idle-start behavior still requires verification. See [cold-start guide](PHASE_6_COLD_START.md).

## What it does

- Profile-aware food discovery by city, dish, cuisine, dietary category,
  allergens, price, spice, rating and estimated ETA. Explicit non-vegetarian
  requests return meat/fish dishes, not veg or egg catalogue entries.
- Live cart and quantity edits, hard budget cap, deterministic confirmation
  and expiry checks. Orders above INR 2,000 require a separate second approval.
- Simulated order placement, cancellation, tracking, and the latest 50 saved
  orders loaded automatically on login; older orders can be tracked by full ID.
  Both `Track <UUID>` and `Track order <UUID>` work.
- Authenticated MCP tools accessible to other compatible assistants, using the
  same backend commerce rules as the web app.
- Independent reproducible evaluation runner and regression suites.

## Architecture

```mermaid
flowchart TD
  B[React / Vite browser] -->|HTTPS + JWT| A[FastAPI REST]
  A --> G[LangGraph dialogue policy]
  G -->|Read-only search schemas| L[Groq LLM]
  L -->|Proposed search calls| G
  G -->|Authenticated Streamable HTTP| M[MCP adapter]
  E[External MCP client] -->|HTTPS + JWT| M
  A -->|Direct REST reads and commerce adapters| S[Commerce service]
  M -->|Verified user + typed arguments| S
  S -->|Verified TLS / session connection| P[(Supabase PostgreSQL)]
  A -->|Owned profile and chat state| P
  R[Independent evaluation runner] -->|Fresh evaluator JWT + chat| A
  R -->|Scoped read-only audit| P
```

The LLM helps interpret discovery requests; LangGraph controls dialogue and
approval stages; deterministic server code enforces ownership, eligibility,
budget, expiry, snapshot consistency and atomic single-use checkout. The LLM
never gets the JWT or database credentials. Official expected outcomes are
only available to the independent grader. See [ARCHITECTURE.md](ARCHITECTURE.md).

**Stack:** Python 3.12, FastAPI, LangGraph, Groq (operator-declared evaluation
model openai/gpt-oss-120b), MCP Python SDK, PostgreSQL on Supabase, JWT / Argon2,
React 19, Vite, Render (web service + static site).

## Authentication and MCP contract

Create a **fresh isolated evaluation user** with the exact existing contract:

```http
POST /api/eval/token
Content-Type: application/json
```

```json
{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}
```

Response: `{"token":"..."}`. Use `Authorization: Bearer TOKEN` for authenticated
API and MCP requests. Never share or log a real token. Public endpoint:
`https://twiggy-genie-backend-ee2n.onrender.com/mcp` (no trailing slash).
The existing Streamable HTTP endpoint uses stateless MCP and typed tools.
It accepts preissued bearer JWTs; OAuth discovery is not implemented.

| Required tool | Purpose |
|---|---|
| search_restaurants | Compatible restaurant and matching-dish search |
| get_menu | Filtered restaurant menu |
| add_to_cart | Add a compatible item |
| view_cart | Read current authoritative cart |
| preview_order | Generate expiring checkout snapshot |
| place_order | Place only a valid confirmed simulated order |
| track_order | Retrieve status of an owned order |
| cancel_order | Cancel an eligible owned order |

Additional tools: `set_quantity`, `remove_item`, `set_cart_budget`,
`confirm_high_value`. External MCP clients must obtain genuine user approval
before placement and separate approval above INR 2,000; the server enforces
the confirmation token and other transaction guards, but cannot infer a
human's consent merely from an external tool call.

REST additionally includes signup/login, profile, restaurant/menu, cart,
preview/confirm/place, `GET /api/orders`, order tracking/cancel and
`POST /api/chat`. Chat accepts message, unique request_id UUID and optional
conversation_id UUID; returns assistant response, current cart, approval stage,
preview/order where applicable, safe tool traces, latency and reported token use.

## Local setup (Windows PowerShell)

Use the existing private development database. Follow
[Phase 1](PHASE_1_GUIDE.md) for a fresh database, then apply migrations 002
and 003 exactly once as described in [Phase 2](PHASE_2_GUIDE.md) and
[Phase 4](PHASE_4_GUIDE.md). Import the authorized original dataset once using
the documented seed procedure; never rerun migrations or reseed an existing
catalogue. Dataset and credentials are intentionally excluded from Git.

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure private backend/.env with DATABASE_URL, DB_SSL_ROOT_CERT, JWT_SECRET,
GROQ_API_KEY, GROQ_MODEL, GENIE_MCP_URL and explicit FRONTEND_ORIGINS; consult
[DEPLOYMENT.md](DEPLOYMENT.md) and phase guides for exact values. The MCP URL
for local development is http://127.0.0.1:8000/mcp. Use the Windows launcher:

```powershell
.\.venv\Scripts\python.exe run_server.py
```

In another terminal, from repository root:

```powershell
cd frontend
npm.cmd ci
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm.cmd run dev
```

Only a public API origin belongs in Vite environment variables. Align the
backend's explicit CORS origins with the Vite address. See
[Phase 5](PHASE_5_GUIDE.md) for the UI and recovery behavior.

## Evaluation (M6)

All 40 original official intents were attempted and completed in the final
repeat of the previously evaluated V2 revision. No intent was excluded or
rewritten to satisfy the grader. Independent runner uses live HTTP chat,
LangGraph, Groq, authenticated MCP, real PostgreSQL, isolated evaluation
users and a read-only audit. Expected outcomes are not sent to the agent.

| Metric | Baseline | V2 final repeat |
|---|---:|---:|
| Passed / all official intents | 24 / 40 | 34 / 40 |
| Task success rate | 60% | 85% |
| Attempted / completed | 40 / 39 | 40 / 40 |
| Failed | 5 | 2 |
| Unevaluable | 11 | 4 |
| Detected diet, allergy, budget or approval violations | 0 | 0 |
| Mean MCP calls / completed case | 2.33 | 2.20 |
| Mean / p95 case wall time (s) | 25.36 / 46.50 | 27.54 / 58.41 |
| Reported input / output tokens | 50,558 / 10,124 | 52,468 / 12,561 |
| Usage reporting turns / successful chat turns | 23 / 44 | 34 / 45 |
| Estimated USD cost, reported usage only | 0.02387218 | 0.02623275 |

Other measured runs: V1 80%, V2 initial 82.5%. The 85% result was obtained
on `phase6-hotfix-v2` (run `hotfix-v2-final`), December 26, 2026, before
the later nonveg and history/tracking fixes. It is not a fresh 40-intent score
for commit 7cba86f or an organizer hidden-test score. Some token usage was not
reported. The estimate uses historical operator-reported prices of USD
0.33/0.71 per million input/output tokens, not an actual bill. Mean and p95
include case setup, chat, audits and any in-case delay; not pure LLM time.
Zero detected violations is limited to audited evidence.

Cases 15 and 29 failed the confirmation expectation because the requested
dish was unavailable in the applicable catalogue. Cases 5, 6, 20 and 34
were unevaluable (unexercised high-value or injection expectation and
unsupported max-total checks). They remain in the denominator. See the full
[EVALUATION_REPORT.md](EVALUATION_REPORT.md) and [Phase 6 guide](PHASE_6_GUIDE.md).

Reproduce a **new** run with the currently checked-out code, existing private
development configuration and matching local server running:

```powershell
cd backend
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$rev = (git rev-parse --short HEAD).Trim()
.\.venv\Scripts\python.exe -m scripts.evaluate_intents --zip $zip --run "submission-$rev" --revision $rev --limit 40 --delay 15 --model openai/gpt-oss-120b
```

Reports are in ignored evals/private. Resume an interrupted run using the same
run label/configuration; use a new label for different code or a fresh run.
Do not publish private data or recreate historical scores from the new code.

## Regression evidence

Backend and earlier frontend evidence at **7cba86f**, December 26, 2026, owner-run Windows
Python 3.12.10 and Vite 7.3.8. No failed/skipped tests in these full suites.

| Check | Result |
|---|---|
| Full backend suite (official ZIP + development DB enabled) | 84/84 passed; 667.30 s |
| Frontend controller tests (controlled HTTP boundary) | 18/18 passed; 322.13 ms |
| Vite production build | Passed; 2.42 s |
| Expanded Chromium desktop/mobile smoke (mocked HTTP) | Passed before tracking-only backend update |
| Public frontend and health | Independently reachable Dec 26 |
| Public UI search, cart, budget rejection, decline, checkout | Owner-supplied live transcript |
| Latest history and shorthand tracking | Owner reported working on live app |
| Expanded public deployment smoke (7cba86f) | Passed on retry; all 12 tools, real Groq and cross-user history/tracking |

Includes all earlier 24 backend/14 frontend tests and additional grading,
search, tracking and history regressions. Historical Phase 5 owner-run evidence
(December 25): 24/24 backend tests in 532.35 s, 14/14 frontend tests,
Vite production build in 2.16 s, Chromium smoke with mocked API, and 10/10
guided live browser scenarios. These included real catalogue selection,
budget rejection, preview/decline, checkout, tracking, cancellation, two-step
high-value approval, reset and visible account separation. A normal ₹456
simulated order and a separate ₹2,288 order under an explicitly raised ₹3,000
budget demonstrated the two approval paths. Phase 6 subsequent full backend
regressions were 43, 51, 66 and 84 passing tests. Backend suite combines deterministic
fixture tests, real HTTP transport tests and real development database
integration; it is not 84 live Groq calls. Original Phase 5 live scenarios
remain documented in [Phase 5 guide](PHASE_5_GUIDE.md), with chronological
evidence in [engineering challenges](ENGINEERING_CHALLENGES.md).

Backend tests (from backend):
```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -v
Remove-Item Env:RUN_DB_TESTS -ErrorAction SilentlyContinue
```

Frontend tests (from frontend):
```powershell
npm.cmd test
npm.cmd run build
```

## Safety and limitations

- Signed expiring JWT, Argon2 password hashes, owned query scopes, explicit
  exact-origin CORS, verified database TLS; credentials stay backend-only.
- User/diet/allergen/budget/restaurant checks and single-use, expiring cart
  snapshot confirmation are enforced by the service. Catalogue records are
  untrusted data; search cannot invoke checkout tools.
- No auto-approval, no actual payment/delivery, no inventory or live traffic
  integration. ETA and order statuses are simulated. Catalogue metadata is
  not a real-world allergy guarantee.
- Public evaluator access is intentional for the contest; additional abuse
  protection, monitoring, quota control, user cleanup, session revocation and
  scaling are future production-hardening work.
- Render free service may sleep; Supabase free-tier availability and Groq quota
  may affect latency. Keep service available through January 31 as instructed
  by organizers; do not claim guaranteed uptime. See [DEPLOYMENT.md](DEPLOYMENT.md).
- Conversation UI history is session-only; saved receipts are persisted and
  loaded by account. Latest 50 shown, older orders accessible by full UUID.
- External MCP callers must explicitly obtain human consent; the chat policy
  provides the in-app approval flow.

## Documentation

- [Architecture and safety boundaries](ARCHITECTURE.md)
- [Official evaluation evidence](EVALUATION_REPORT.md)
- [Phase 6 evaluation guide](PHASE_6_GUIDE.md)
- [Order history and tracking change](PHASE_6_ORDER_HISTORY.md)
- [Deployment and verification](DEPLOYMENT.md)
- [Engineering challenges and fixes](ENGINEERING_CHALLENGES.md)
- [Submission and walkthrough](SUBMISSION_GUIDE.md)

## Test Login Instructions

Evaluators can create a fresh test account directly from the live
application without contacting the developer.

Suggested test profile:
- Email: A unique test email address
- Password: Choose a password of at least 10 characters
- City: Hyderabad
- Delivery address: Demo Address, Hyderabad
- Diet: Vegetarian
- Default budget: INR 500
- Allergens: peanut

After signing up, evaluators can log out and log back in using
their chosen credentials.

For automated API and MCP evaluation, POST /api/eval/token creates
a fresh isolated test user. No shared passwords are required.

All orders are simulated. No real payment or delivery takes place.

## AI Usage Log

AI tool used: ChatGPT.

| Development stage | AI assistance |
|---|---|
| Architecture | System design and implementation planning |
| Backend | FastAPI, PostgreSQL, authentication and commerce code assistance |
| AI agent | LangGraph orchestration, Groq integration and MCP tool implementation |
| Frontend | React UI, state management and cold-start handling |
| Evaluation | Evaluation runner, grading logic and regression test development |
| Debugging | Error diagnosis, search relevance, order history and tracking fixes |
| Deployment | Render configuration, database permissions and troubleshooting |
| Documentation | README, architecture, evaluation reports and submission preparation |

ChatGPT assisted with code generation, modifications, debugging,
testing guidance and documentation. The developer configured,
integrated, tested and deployed the project, and reviewed the
implementation throughout development.

implementation throughout development.

## Environment Templates

- [Backend environment template](backend/.env.example)
- [Frontend environment template](frontend/.env.example)

Configure private credentials locally. Never commit populated .env files.

