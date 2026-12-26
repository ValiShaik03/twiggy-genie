# Architecture

Latest code revision: 7cba86f (December 26, 2026). Browser → FastAPI →
LangGraph → Groq (read-only discovery proposals) / authenticated MCP →
commerce service → private PostgreSQL schema (twiggy). FastAPI also provides
direct REST adapters and owned profile/chat reads. The browser never gets a
database or provider credential. Public endpoints are listed in README.md;
deployment settings and evidence are in DEPLOYMENT.md.

## Data
users (UUID) stores authentication and a profile. Migration 002 adds optional
delivery_lat/delivery_lng plus an automatically incremented profile_version.
restaurants (original R IDs) -> dishes (original D IDs), one-to-many.
Existing catalogue and IDs are unchanged. The importer runs transactionally with upserts.
The commerce migration adds:
- users -> carts: one reusable cart per user, a monotonically increasing revision,
  and optional explicit budget override.
- carts -> cart_items: one row per dish; quantity 1–99.
- carts/users -> order_confirmations: opaque UUID, revision, profile version,
  cart JSONB snapshot, exact total, expiry, optional additional approval and consumption time.
- users/confirmations -> orders: unique confirmation ID and delivery/price snapshot.
- orders -> order_items: dish/restaurant IDs, names, quantity and purchase unit price.

Foreign keys enforce references. Catalogue rows are not deleted by commerce.
Restaurant descriptions are untrusted and omitted from commerce projections.
The evaluator's expected results are never loaded by the application.

## Identity
Argon2 one-way salted password hashes; HS256 signed, expiring JWTs.
The verified token's subject determines every user ID. No commerce request accepts
user_id. Fresh evaluation users are passwordless with an empty initial address.
Phase 1 login and token contracts are unchanged. Profile updates accept optional
coordinates; omitted coordinates are preserved only for the same address/city.
Profile lookups return optional coordinates, never password hashes.

## Services
commerce_models.py: typed input/output contracts, Decimal money.
commerce_rules.py: deterministic dietary and allergy checks, ETA, and lifecycle clock.
commerce.py: SQL and business logic; reusable for MCP.
commerce_routes.py: REST, verified user identity, commit after successful service call.
The database dependency rolls back on exceptions. The Phase 3 MCP adapter uses the same transaction pattern and verified identity.

## Search / ETA
Filter within the profile's city and open restaurants, respect user diet and allergens.
The requested diet is an additional restriction, never a relaxation. veg_type
is an exact dish category filter; Jain requires both veg and jain_friendly.
Cuisine is the restaurant's official cuisine. Sort restaurant results by rating
(descending), lowest matching dish price or fastest matching dish ETA. These minima
may describe different dishes; each sample dish exposes its actual own price and ETA.
Menu pagination and sorting apply to matching dishes. Search checks effective
budget per dish; cart enforces it across the total. Store no invented inventory.
The dataset has no stock quantity. A dish is orderable only when it exists, the
restaurant is open and profile/budget rules allow it. The official is_open
flag is authoritative for this simulator; open_hours is displayed, not recalculated.
Unknown allergies or missing/unrecognized catalogue allergy labels fail closed.
Alias examples: peanuts -> peanut; milk -> dairy. In real deployment, catalogue
metadata cannot guarantee no traces/cross-contamination; this is a dataset simulation.

ETA = prep_minutes + max(5, ceil(haversine_distance_km / 25 * 60)).
With provided coordinates use those; without use approximate, fixed city centres
listed in commerce_rules.py, not an inferred user's real location. Cart ETA is the
maximum item estimate, modelling concurrent preparation and delivery; quantity
does not multiply prep time because the official catalogue lacks capacity data.
Real delivery, traffic, routes and geocoding are not simulated.
Every ETA is labelled estimated. Order lifecycle is separately accelerated.

## Cart and budget
Default budget is a hard cap on the total. PUT /api/cart/budget can explicitly set
a different cap (higher OR lower) when the user states a different budget. It
persists until explicitly changed/reset or checkout. Merely raising a search
max_price does not override the cart budget. Never raise it automatically.
Search is not a reservation. Each mutation rechecks catalogue and full cart total.
Removing/reducing items is allowed if a later profile change renders a cart invalid;
checkout still rejects all remaining violations.

## Confirmation and concurrency
Every cart mutation and checkout first locks its user's row (SELECT FOR UPDATE),
then cart, before changing it. Profile writes acquire that same row lock.
Cart revisions invalidate old previews even if items are later restored.
Profile trigger invalidates previews when safety, address or budget changes.
Preview saves a canonical typed cart snapshot for five minutes. Checkout locks the
user, cart and confirmation, checks ownership, revision, profile version,
expiry and unused state, then takes shared locks on the catalogue rows. It revalidates
all restrictions and compares the exact snapshot. An atomic expiry-checked consume,
order insert, item snapshots and cart clearing occur in one transaction.
A unique confirmation ID on orders is a second barrier against a duplicate order.
A replay returns 409; a foreign/unknown ID returns 404.
Above INR 2000, the additional endpoint must receive explicit JSON true and record
approval on that same still-valid confirmation. Checkout refuses it without this
record. At exactly INR 2000 this additional step is not required.
The normal place endpoint itself is the manual confirmation action after preview;
the Genie agent must wait for user yes before invoking it. MCP must expose
the extra approval as an explicit step rather than silently claiming consent.

## Simulated lifecycle
From order placement: 0–29 seconds PLACED, 30–59 ACCEPTED, 60–119 PREPARING,
120–179 OUT_FOR_DELIVERY, 180+ DELIVERED. Status is refreshed on tracking; no
background worker is needed. The clock is database time; status does not regress.
Cancellation is permitted only before PREPARING (less than 60 seconds), is terminal,
and repeated cancellation returns the same cancelled order.
Orders keep price and delivery details as snapshots. No actual delivery/payment.

## Deployment and production-hardening boundaries
MCP calls the same services; Genie reuses MCP rather than duplicating guardrails.
Deployed on Render HTTPS plus existing Supabase PostgreSQL. Owner configured
restricted runtime role, verified TLS/session pooler and narrow CORS/hosts.
Additional abuse controls for signup/login/eval-token and commerce, monitoring,
test-user/expired-confirmation cleanup, revocation, resource quotas and scaling
remain production-hardening work; see DEPLOYMENT.md.


## Phase 3 MCP adapter

Official Python MCP SDK 1.30.0 (maintained v1 line), stateless Streamable HTTP,
JSON responses, mounted via an exact Starlette ASGI Route at /mcp. The FastAPI
lifespan enters the initialized SDK session manager. No persistent client sessions
or global user variables. Transport security requires explicit Host and Origin
allowlists, 256 KiB SDK request body limit; MCP-only CORS supports protocol headers
while the REST CORS policy is preserved. Production must set TWIGGY_ENV=production
and explicit MCP_ALLOWED_HOSTS / MCP_ALLOWED_ORIGINS; use HTTPS and trusted frontend
origins. Native clients with no Origin still require authentication.

AuthenticatedMCP validates the existing JWT (signature, expiry, issuer, audience,
subject) and existing user on each protocol request before dispatch, including
initialize and tools/list. The verified UUID is request-scope state; SDK Context
maps to the current HTTP request. The adapter offloads sync DB operations to a worker
thread and uses a fresh transaction for each tool. Output is validated against the
existing response models before commit; known commerce HTTP exceptions become
ToolError messages while unexpected exceptions become generic failures. No JWT or SQL
error is included in tool results.

Eight required tools plus set_quantity, remove_item, set_cart_budget and
confirm_high_value. No separate business logic or database migration. The MCP
client must ask the human before place_order and confirm_high_value; the backend
cannot infer genuine human consent merely from a tool call. Phase 4 enforces
the dialogue policy, while preview/expiry/ownership/high-value checks remain in code.
MCP's preissued JWT contract supports Inspector and direct bearer clients; OAuth
discovery and generic third-party sign-in are not implemented.

## Phase 3 Verification

Verified on December 24, 2026:

- Full Supabase regression and MCP HTTP integration:
  10 tests passed, zero failures, zero skipped,
  1 non-blocking Starlette deprecation warning.
- Execution time: 404.30 seconds.
- Official MCP Inspector v2.20.0 connected successfully
  using Streamable HTTP, MCP protocol 2025-11-25
  and per-user JWT authentication.
- All 12 tools discovered; all eight mandatory tools
  manually exercised.
- Budget, dietary and allergen guardrails verified.
- Order preview, replay prevention, tracking,
  cancellation and high-value reconfirmation verified.

At this historical Phase 3 checkpoint production deployment and official intent evaluation were pending. See PHASE_3_GUIDE.md.
## Phase 4 — Genie conversational backend

The POST /api/chat route uses existing JWT authentication. It reserves a durable
request ID and owns a dedicated PostgreSQL session advisory lock per user, not
a commerce row lock across MCP requests. Use direct/session-pooler PostgreSQL
connections. Conversation and request records enforce ownership via composite FK.
Completed request responses are cached transactionally with conversation state;
a crash-reserved request cannot repeat automatically. External effects and chat
state are not a distributed transaction. No credentials or raw current profile
address are passed to Groq; known sensitive strings are redacted from user text.
Free text can contain unexpected sensitive data, so do not enter private information.

LangGraph nodes interpret, clarify, select, execute, review and respond. The
official MCP client initializes and discovers twelve tools at the configured
trusted URL per turn, forwards the request JWT only to MCP, validates input/output
schemas and handles errors. Groq receives only read-only search/menu schemas.
Explicit cart operations are deterministic and require an unambiguous selection
from catalogue results (or current cart). Returned tool data is untrusted, and
model text cannot claim a success or authorize a mutation. Search pages and
model/tool iterations are bounded. Backend guardrails are unchanged. Two-call
swaps add first then remove, can be rejected on temporary budget, and are not atomic.

A pending preview stores the actual cart snapshot, revision, profile version,
expiry and approval stage. A whole subsequent affirmative user turn is required.
A second separate turn is mandatory above INR 2000. Any stale preview, refusal,
or other turn invalidates approval; a fresh preview may be shown, but another
affirmative turn is needed. Existing MCP checks enforce ownership, expiry,
profile/cart revision, exact price and one-time usage atomically. No automatic
placement retries or model-selected confirmation. Explicit budget override is
deterministic and never inferred from a search price. Actual token metadata and
time are returned, with estimated cost null. Chat records need a retention policy
before deployment. See PHASE_4_GUIDE.md for verification status and walkthrough.

Windows async database operations require a compatible selector event loop.
The shared launcher and HTTP test fixture use the same loop factory.
Simple explicit price-bounded dish searches use a canonical dish-name q filter
derived from the latest request, relevant diet/spice/price constraints, and
dish-name relevance validation. Identical normalized search calls in a turn are
skipped. Complex requests use the model's read-only tool selection. This narrow
parser is not a general semantic search engine; manual relevance comparisons
do not establish universal accuracy.

Verification: December 24, 2026, Windows/Python 3.12.10: all 24 automated tests
passed (547.13 seconds), zero failures/skips. This includes the original commerce,
auth and MCP tests, deterministic agent tests, actual loopback MCP HTTP smoke,
and development-DB chat HTTP integration with a controlled fake model. Genuine
Groq manual verification separately demonstrated search, cart, budget, checkout,
idempotent replay, tracking and two-stage high-value confirmation through the
agent. See README.md and PHASE_4_GUIDE.md for results and limitations.
The SDK lifespan is single-use, so the shared test HTTP fixture is session-scoped.
At this Phase 4 checkpoint, intent evaluation and deployment were pending.

## Phase 5 — React client

React/Vite uses the preexisting signup/login/profile APIs. The auth form and
profile editor preserve the six catalogue cities, diet/allergen fields,
integer budget and password bounds. Coordinate fields are intentionally
omitted from PUT so the server preserves them only if city/address match.
No token, password or profile data is persisted in browser storage.

A session-scoped controller is the sole owner of cart, pending preview,
conversation ID, message timeline, known order snapshots and retry body.
React subscribes to it via useSyncExternalStore. A synchronous request lock
prevents overlapping chat/profile/cart-refresh mutations; the disposed
controller suppresses late results, clears state and credentials. GET browse
requests are read-only, cancel their UI updates on dependency change and
cannot change the cart. An explicit 401 triggers logout. Orders poll via
authenticated GET only while a known selected order is nonterminal and the
session is idle; a poll superseded by a mutation is ignored.

Each user chat turn calls POST /api/chat with a fresh secure UUID and latest
server-returned conversation ID. After network/5xx/409/429 uncertainty the
original immutable body is retained for explicit same-ID retry, not automatic
mutation replay. A successful retry also refreshes authoritative cart state.
A user can inspect the actual cart and track known orders, then explicitly
abandon uncertainty and start a fresh conversation. The original Phase 5 API lacked prior-order listing. The final revision adds authenticated history reconciliation as described below; uncertain mutations are never blindly replayed.

The chat renders text safely and parses the deterministic catalogue reply into
cards only when every result line matches its documented format. IDs shown in
that response are the only direct Add/Replace card actions; browse/menu REST
results only seed an explicit Genie menu-search prompt. No hidden model or
automatic ordering call is introduced. The latest successful server CartView
is authoritative, with money displayed using integer paise; null/failed cart
reads are marked stale and cart approval/actions disabled until refreshed.
Tools and usage display actual response metadata. API is non-streaming.

Review sends an explicit chat intent; preview controls depend on pending stage,
expiry, current cart revision/snapshot and violation checks. Profile save
clears local approval and starts a fresh conversation. The second high-value
approval is a separate deliberate user turn. The browser never calls direct
placement, preview or high-value REST endpoints and never fabricates success.
Server-side authorization, expiry, profile version, snapshot checks and MCP
commerce guards remain authoritative. Phase 5 added no migration, payment or delivery. Message history remains session-local; the final revision loads persisted orders by authenticated account.

Verification (December 25, 2026): Windows frontend controller tests passed
14/14 and Vite production build succeeded in 2.16 seconds. The full unchanged
backend suite passed 24/24, zero failures/skips, in 532.35 seconds with the
development database and official catalogue. Separate Chromium smoke passed
with mocked HTTP responses. The project owner's live browser screenshots show
authentication, real search, live cart/quantity and budget rejection, preview
and refusal, checkout, tracking, cancellation, two-stage high-value approval,
budget reset and visible isolation after account change. Additional edge-case
and server ownership checks are covered by automated tests, not claimed as
individually demonstrated live. At this Phase 5 checkpoint, intent evaluation and deployment were pending (see PHASE_5_GUIDE.md).

## Phase 6 evaluation and deployment boundary

Browser (React) → authenticated FastAPI REST → LangGraph dialogue policy.
For discovery, the graph sends sanitized user intent and read-only MCP schemas
to Groq; only the graph's deterministic gates may perform commerce mutations.
The graph calls the exact authenticated /mcp HTTP endpoint with the user's JWT.
The MCP adapter independently verifies identity and delegates to the same
transactional commerce service used by REST, which alone accesses PostgreSQL.
The browser never receives database or model credentials. The provider is not
given the bearer token or raw database records.

An independent local evaluator creates passwordless isolated users via the
existing public eval-token contract and uses the same chat route as the browser.
Official expectations and catalogue reference data live only in its separate
offline grader. Grading reads response evidence and uses a read-only scoped
database audit to check actual cart, profile and order/confirmation counts.
The runner never alters the catalogue, never raises a user's budget, and never
approves an official intent order. Follow-up selections use the first displayed
choice, not expected outcomes. A separately opt-in deployment smoke creates
its own evaluation users and exercises explicit simulated approvals.

Resume uses one persisted manifest and unique case records in ignored private
output; uncertain chat retry reuses the original request body and identifier.
The runner leaves isolated users in the database for later authorized cleanup;
it does not delete shared records. Owner-run official evaluation results are documented in EVALUATION_REPORT.md. Deployment uses managed HTTPS and exact origin/host allowlists,
verified TLS to a session-capable PostgreSQL endpoint, and server-only secrets.
The public frontend and backend health were independently checked on Dec 26. The owner-run expanded public smoke on 7cba86f passed on retry, including real Groq, mandatory MCP operations, replay rejection, cancellation, history/tracking isolation and high-value approval. See README.md and DEPLOYMENT.md for evidence and the initial incomplete attempt. Controlled cold-start verification remains pending.


### Frontend readiness boundary

The anonymous login screen probes the actual database-backed health endpoint
before enabling login or signup. Probes are bounded to 90 seconds, each
request is abortable, and successful readiness is rechecked before credential
submission when older than 30 seconds. Only health GETs are retried; auth POSTs
and commerce operations are never automatically retried by this mechanism.
No credentials are sent in health requests and no continuous keep-alive runs.

### Post-baseline search-policy refinement

The chat route reads profile version and saved allergen labels from the same
database row, under the existing per-user chat lock. These labels stay in
deterministic graph state; they are not passed as new profile data to Groq.
Only clearly parsed restrictions already present in the authenticated profile
may proceed; new, ambiguous or unknown restrictions require profile editing.
Search results are additionally checked against the explicit labels, and
stale profile-version choices cannot be selected without a new search.
The commerce service independently rechecks current profile restrictions.
For a clear requested serving count the per-dish search cap is reduced using
the remaining cart budget and any explicitly stated total limit; no budget
is increased. Explicit minute limits are treated as ETA rather than money.
Generic meal/category and named-portion requests use bounded deterministic
filter normalization of the read-only model tool call. Vague requests ask
for clarification. Confirmation and mutation authorization are unchanged.

### V2 bounded search fallback

If a successful Groq response contains no tool calls, the deterministic
compiler may generate one constrained read-only search through the same MCP
gateway for a recognized request. Provider errors, malformed or unauthorized
proposals do not trigger the fallback. Explicit diet filters are rechecked
against returned dish metadata. Named restaurant-only requests do not
silently broaden or reuse an unrelated previous selection. If multiple
portions cannot fit the remaining cap, the agent asks for an alternative
without changing the cart or budget. No write or approval path was changed.

## Final search relevance and authenticated order history

An explicit meat/fish-only request is treated as an additional exact
`veg_type=nonveg` restriction rather than the broader nonveg profile
compatibility rule. This is reapplied to returned candidates and selection;
egg and veg are excluded from that explicit result. Mixed diet requests and
general biryani requests retain their intended semantics. No matching dish
does not trigger relaxation. No catalogue rows changed.

`GET /api/orders` uses the verified JWT subject and two bounded user-scoped
read queries; up to the latest 50 receipts, newest first. Current simulated
status is derived from database time without updating rows in this listing.
The existing order detail and cancellation paths remain unchanged. Response
is private/no-store and contains existing public OrderView data, not
credentials or another user's details. The existing user/placed_at index
supports ordering. Newest order is selected by default; the selected active
order continues polling. History errors are distinguishable from empty history.
Refresh reconciles both cart and orders before uncertainty is abandoned.
No new schema changes.

The deterministic tracking router recognizes a full UUID with `Track`,
`Track order`, or supported natural variants, with no LLM search. Status,
total and estimated ETA are returned with structured receipt. Multiple or
truncated IDs ask for the full ID rather than guessing a cached order.
A mixed tracking/cancellation request requires clarification; cancellation
remains separate and a shortened cancellation ID cannot silently use a cached
order. MCP and service ownership checks remain authoritative.

Latest owner-run regression: 84/84 backend, 18/18 frontend, production build
successful at code revision 7cba86f. The 85% evaluation result belongs to the
earlier V2 revision, not this release. See EVALUATION_REPORT.md.

## Architecture Diagram

```mermaid
flowchart TD
    A[React Frontend] -->|HTTPS and JWT| B[FastAPI Backend]
    B --> C[LangGraph Agent]
    C --> D[Groq LLM]
    C --> E[Authenticated MCP Tools]
    E --> F[Commerce Service]
    B --> F
    F --> G[Supabase PostgreSQL]

```

## Design Trade-offs

| Decision | Benefit | Limitation |
|---|---|---|
| Groq | Hosted LLM inference | Provider rate limits |
| LangGraph | Controlled agent workflow | Additional complexity |
| MCP | Reusable standardized tools | Additional request latency |
| Server-side validation | Stronger ordering safeguards | More validation logic |
| Supabase PostgreSQL | Persistent transactional storage | Database dependency |
| Render free tier | Free deployment | Cold starts |
| Simulated orders | Reproducible evaluation | No real delivery |

