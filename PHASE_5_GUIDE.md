# Phase 5 — React Genie chat and live cart

Baseline: `7d76e41c46e7bf38af73c0f7a307a2f7542a1b24`.
This is a frontend-only update against the existing Phase 4 backend.
No database migration, reseed, MCP changes, agent changes, payment or deployment.

## 1. Merge on Windows

Open PowerShell in the existing repo. Your Phase 4 work should already be committed.
Download the ZIP to Downloads (verify the actual filename first).

```powershell
cd C:\Users\PC\Downloads\Twiggy_Genie_Phase_1\twiggy-genie
git status
git log -1 --oneline
Get-ChildItem "$HOME\Downloads" -Filter "*Phase_5*"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_5_Update.zip" -DestinationPath . -Force
git status --short
code .
```

The archive contains only changed/new files. Keep backend/.env,
frontend/.env, certificates, existing PostgreSQL schema and the original official
catalogue untouched. No new backend or npm dependencies. The existing
package-lock.json remains unchanged.

## 2. Start two VS Code terminals

Backend terminal (repo root):

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python run_server.py
```

If activation is blocked, use `.\.venv\Scripts\python.exe run_server.py`
instead. The launcher selects a Windows-compatible event
loop for asynchronous Psycopg. Keep this terminal running. Verify
http://localhost:8000/docs and http://localhost:8000/api/health.
Phase 4's existing Groq key, model, MCP URL, JWT and database connection must
already be configured in backend/.env.

Frontend terminal (repo root):

```powershell
cd frontend
node -v
npm.cmd -v
npm.cmd ci
```

Open frontend/.env (create it if absent). Set the following public URL; retain
other legitimate settings if present:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

The frontend does not require an API key. Do not put JWTs, Groq keys or DB
credentials in Vite variables. The backend must explicitly permit the frontend
origin using its existing FRONTEND_ORIGINS environment setting, e.g.
`FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`. Preserve any
other intentionally allowed origins; do not use wildcards. Restart backend
after changing its environment. Vite uses strict port 5173.

```powershell
npm.cmd run dev
```

Open the printed URL, normally http://localhost:5173. Localhost is a secure
context for crypto.randomUUID(); remote deployments require HTTPS. Do not
open index.html as a local file. A browser reload requires login again because
JWTs and displayed conversation state live only in memory.

## 3. What to test in the live browser

Use the development database and genuine Groq settings. This section is a reproducible
manual acceptance checklist; recorded results and remaining edge-case checks are
listed in section 4. All order records are simulations.

### A. Signup and authenticated profile

1. Create an account with a fresh test email and password of 10–128 characters.
2. Enter a test delivery address, Hyderabad, vegetarian diet, allergen `peanut`,
   default budget ₹500. Never use a real payment or address in demo screenshots.
3. Verify city, diet, allergen and default budget; login again if needed.
4. On login, cart should be loaded from GET /api/cart. If unavailable, it must show
   an explicit stale/unavailable state, not an invented empty cart.

### B. Discovery and cart

1. Click “Find spicy vegetarian biryani under ₹300”. It should populate the text
   box without sending. Click send or press Enter.
2. Wait for the actual API response. Check price, cuisine-compatible name,
   diet, spice, rating, allergens, and estimated ETA. Compare IDs with the
   browse/menu API if desired. Expand Tool activity; it shows actual trace and
   token usage when provided, not generated metrics.
3. Click Add on a returned, current-conversation dish or type `add DISH_ID`
   using the exact ID shown. The cart should update to the server response.
4. Increase/decrease quantities using cart controls; remove if desired.
   Buttons map to `set quantity to N DISH_ID` and `remove DISH_ID`.
5. Select a quantity exceeding ₹500. Expect a rejection and unchanged cart
   (refresh cart if necessary). Attempt an incompatible dish using Genie:
   existing restrictions stay enforced, and the agent may refuse because that
   dish was not returned as a compatible choice.
6. Browse restaurant/menu pages. “Ask Genie” inserts a restaurant-ID menu
   prompt, not an automatic add; only current Genie results can be selected
   by Add. The backend retains the authoritative compatibility check.
   Browse uses current profile and effective cart budget.

### C. Normal review, decline and order

1. With a valid nonempty cart, click Review order. Verify the exact items,
   quantities, budget, estimated ETA, total and expiry displayed.
2. Click Not now. Check the preview disappears and no new order appears.
3. Click Review order again. Then deliberately click Confirm simulated order.
   Review alone must not create an order.
4. Verify receipt with actual order ID and server-reported cart state.
5. Refresh order status or wait for server tracking polling. It uses the actual
   server status, not an animation pretending to be delivery.

### D. High-value workflow

Use a separate test user. Choose compatible dish(es) from live search.
Explicitly type `set budget to 3000` (or another legitimate test limit).
Add a quantity totaling **above** ₹2000 but within the explicit cap.
Review and click Confirm simulated order once. Expect high_second and no
new order. A separate high-value button must appear with the same total.
Click it deliberately. Expect an order only after the second approval and
the server's cleared cart/reset budget. At exactly ₹2000 the extra confirmation
is not required under the backend rule.

### E. Cancellation, expiry, profile and isolation

- Place a fresh eligible simulated order and promptly click Cancel this order.
  Backend eligibility is under 60 seconds from placement; the chat request
  itself takes time, so a late request may legitimately be rejected. Check
  terminal CANCELLED or a real rejection, not optimistic success.
- Try cancellation after the backend has reached PREPARING or later; verify
  it cannot cancel. An explicitly typed foreign order ID must not return
  another user's order. Never try another real person's account.
- Let a preview expire (five minutes) or change cart/profile before approval.
  Confirm controls must be hidden or replaced by fresh-preview controls.
  Typed affirmative messages are blocked without a current valid preview.
- Save an altered profile. The frontend refreshes the actual cart and
  starts a fresh backend conversation without old pending approvals.
- Test duplicate clicks; only one active chat request is allowed. If testing
  a lost response, do not purposely interrupt an actual checkout unless you
  can inspect the development DB. Retry same request is explicit and retains
  the original UUID/body; reconcile and inspect known order status first.
- Logout then login as a second fresh test user. Previous chat, cart and orders
  must not appear. Use browser responsive mode around 390px width to verify
  accessible Discover/Genie/Cart tabs and no horizontal overflow.
- A 401 clears the session and returns to login. The optional mocked browser
  test covers this without changing the live JWT secret.

Record screenshots of your actual browser at search/cart, review, and high-value
approval. Exclude email, address, passwords, tokens, console/network auth headers
and any sensitive details. Screenshots supplied separately from the mock test
use synthetic fixture data and are not live Groq/DB evidence.

## 4. Automated verification

Frontend terminal (with frontend as current directory):

```powershell
npm.cmd ci
npm.cmd test
npm.cmd run build
```

Expected 14 controller tests pass and Vite builds. Tests use native Node test
runner with injected API fixtures. No new npm dependency or lockfile churn.

Optional browser smoke test using a **mocked HTTP API**, not actual commerce.
Run Vite in a separate terminal as above, then in a separate PowerShell:

```powershell
cd C:\Users\PC\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\frontend
py -3.12 -m venv "$env:TEMP\twiggy-browser-test"
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" -m pip install playwright==1.62.0
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" -m playwright install chromium --only-shell
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" tests\browser_smoke.py
```

The browser smoke uses synthetic responses and an isolated browser context.
The optional environment lives outside the repo. Set TWIGGY_BROWSER_URL if needed; default
http://127.0.0.1:5173. For screenshots set TWIGGY_SCREENSHOTS to a directory
outside the repository. Browser tests assume default API URL
http://localhost:8000 (or 127.0.0.1:8000). They intercept those API requests
before reaching a live backend. No test credentials are used in production.

Backend regression: In backend with existing Python environment, development
Supabase and dataset only, stop any running server if necessary:

```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -v
Remove-Item Env:RUN_DB_TESTS
```

Expected all 24 pass if Phase 4 behaves as previously verified. Do not rerun
against production DB or modify catalogue. Record the exact result before push.

### Results obtained during packaging (December 25, 2026)

| Check | Result |
|---|---|
| npm ci (existing lockfile) | Passed |
| Node controller tests (mock API boundary) | 14 passed, 0 failed |
| Vite production build | Passed |
| Chromium browser smoke (mock HTTP API, 1440×900 and 390×844) | Passed |
| Unchanged backend suite (without development DB or official ZIP) | 19 passed, 5 skipped |
| Full live DB regression / real Groq browser demonstration | Not run in packaging environment; completed on Windows as recorded below |

The browser run exercised the actual React UI, not a separate HTML prototype.
It caught a restaurant-to-menu transition rendering bug which was corrected
before the successful rerun. Fixture screenshots are deliberately labelled as
mock evidence; they cannot establish genuine catalogue, Groq or database behaviour.
No official intent evaluation has run in Phase 5.

### Windows acceptance results (December 25, 2026)

The project owner ran the following on the local development installation.

| Check | Actual result |
|---|---|
| npm.cmd test | 14 passed, 0 failed, 0 skipped |
| npm.cmd run build | Vite 7.3.8, 31 modules, built in 2.16 seconds |
| python -m pytest -v (Python 3.12.10, pytest 9.2.0) | 24 passed, 0 failed, 0 skipped in 532.35 seconds (8:52) |

The backend run used the official catalogue ZIP and RUN_DB_TESTS=1.
No new database migration or seed was required. The initial system-Python
invocation failed with "No module named pytest"; activating the existing
backend virtual environment resolved it. Direct invocation also works:
`.\.venv\Scripts\python.exe -m pytest -v`.

#### Live browser acceptance evidence (project-owner screenshots)

| Test | Observed result |
|---|---|
| 1. Authentication | Hyderabad vegetarian profile, ₹500 budget and empty cart loaded |
| 2. Search | Spicy vegetarian biryani under ₹300; visible matching cards with actual IDs, metadata and tool trace |
| 3. Add to cart | D2498, ₹228, ETA 38 min, remaining ₹272 |
| 4. Quantity and budget | Two portions ₹456; third rejected; cart stayed ₹456 |
| 5. Preview and decline | Exact ₹456 preview and expiry countdown; explicit Not now returned no order placed |
| 6. Normal order | ₹456 simulated order PLACED after explicit approval |
| 7. Tracking | Actual PREPARING status, correct receipt, empty cart and disabled late-cancel control |
| 8. Cancellation | Separate ₹286 order CANCELLED after 29 seconds |
| 9. High-value flow | ₹2,288 total under explicit ₹3,000 cap; separate high-value prompt; PLACED only after second approval |
| 10. Budget reset / session isolation | ₹0 cart, default ₹500 restored; different non-vegetarian profile with no orders displayed in session |

All ten guided scenarios were successful based on screenshots and reported local
execution. Search latency was 14.64 s with 1,122 reported tokens for that one
request; ordinary checkout 18.20 s and high-value placement 20.41 s. These are
individual development observations and not official evaluation statistics.
The live test screenshots are separate from the synthetic fixture screenshots.
Additional optional checklist paths (including live incompatible choice,
menu browsing, expiry, profile edit, network failure, narrow mobile,
and explicit foreign-order rejection) were not all demonstrated in the supplied
live screenshots; relevant guardrails and mobile smoke are covered by automated
tests. Do not claim those as individually verified live. Official intent
evaluation and deployment remain pending.

## 5. Troubleshooting and limitations

- **Blank UI / no API:** run npm ci and npm run build, check dev server URL,
  browser console, backend health, frontend/.env, backend FRONTEND_ORIGINS.
  Restart Vite after public env changes.
- **Error 401:** login again. A browser without token cannot load protected
  APIs, as designed.
- **409 / 429 / network or 5xx:** the original chat request may have completed.
  An explicit Retry same request uses byte-equivalent JSON values, including the
  original conversation ID (or absence). No new UUID or automatic resend.
  Use Inspect cart / Refresh status for known orders. If you cannot retrieve
  the result, only continue after inspecting state and acknowledging possible
  effects. A new conversation clears old local approval. The backend has no
  order-list or lookup-by-request recovery route: an unknown order ID after
  lost response may require development-DB/support inspection. Do not replay
  checkout as a new request to guess its outcome.
- **Cart unavailable:** last known cart is labelled stale; checkout and cart
  controls are disabled until refreshed. Do not treat missing state as empty.
- **Preview expired:** request a fresh preview; the backend checks its own clock.
- **No compatible results:** broaden price/cuisine/ETA terms while keeping
  allergies and diet intact. Browse is not a reservation.
- **Tracking:** polling runs for known selected nonterminal orders while logged
  in and idle. Cancellation through chat is only an attempt; server decides.
- **History:** message history and known order list are in-memory for the
  current browser login. There is no existing conversation-history list API;
  refresh/logout starts a new conversation, not a fabricated history. An order
  can be tracked by its known ID through chat.
- **Privacy:** renderer uses text nodes, no raw HTML, no password or JWT in
  local storage. Free text can contain personal data; avoid entering secrets.
- **No streaming:** API returns a complete reply; the loading indicator is
  truthful. No fake delivery progress, images, costs or token statistics.
- The layout uses an original warm-orange brand and original CSS/SVG
  illustrations; no real or fake restaurant photography is presented.

## 6. Walkthrough questions and answers

**Q1. How does a browser message reach the existing agent?**
The frontend creates an immutable request with a fresh UUID and the latest
server conversation ID, sends POST /api/chat with the in-memory JWT, and renders
the structured response. LangGraph/Groq discovers catalogue choices via MCP;
deterministic agent nodes perform commerce. React never calls place_order.

**Q2. How do you avoid duplicate checkout?**
The session controller locks synchronously before submitting and retains the
exact body for explicit retry. Backend durable request reservation/caching and
single-use confirmation enforce idempotency. The UI does not auto-retry a
possibly completed mutation; it offers cart/order reconciliation.

**Q3. Why show a second button for high-value orders?**
The actual pending_confirmation and preview determine the controls. The first
affirmative turn can transition to high_second without an order; a distinct
new affirmative turn is required for totals above ₹2000. The frontend checks
expiry/snapshot and the backend independently revalidates all guardrails.

**Q4. How is money and cart consistency handled?**
Server Decimal strings are rendered via integer paise (BigInt), not floating
point checkout math. Every successful chat adopts its cart; a null cart is
stale until the GET refresh works. Cart changes use explicit chat commands;
profile saves clear pending state and reload actual cart.

**Q5. How is session isolation maintained?**
JWTs are held only in the session controller, attached as bearer credentials
to the configured backend. Logout/401 disposes the controller and invalidates
old async results, clears messages/cart/order IDs and unmounts polling.
Database ownership and verified JWT checks remain in the backend.

## 7. Git verification after live acceptance

From the repo root:

```powershell
git status --short
git check-ignore backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip
git add README.md ARCHITECTURE.md PHASE_5_GUIDE.md frontend/package.json frontend/src/App.jsx frontend/src/api.js frontend/src/index.css frontend/src/session.js frontend/tests/session.test.js frontend/tests/browser_smoke.py
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
git grep --cached -n -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
```

Inspect the full staged diff locally. Only commit intended changed files;
never commit .env, credentials, the optional test venv, official dataset,
node_modules or dist. A no-match grep is useful but not a complete secret scan.

After all live checks pass and actual results are recorded:
```powershell
git commit -m "Phase 5: React Genie chat, live cart and safe order UI"
git push origin main
git status
git log -1 --oneline
```

Do not start Phase 6 until Phase 5 is verified and pushed. Official intent
evaluation and final deployment are outside this update.
