# Phase 6 — Automatic saved order history and shorthand tracking

## Scope and design

Previously, a successful checkout saved the simulated order in PostgreSQL, but the
browser only remembered orders from the current in-memory chat session. A user
could retrieve an old order by ID. Now the signed-in browser fetches the latest
50 saved receipts automatically when it refreshes the cart after login. The
newest receipt is selected by default; the user can select another receipt and
refresh history or the selected status. Empty, loading and error states are
distinct. Older orders remain accessible by ID.

- New authenticated REST endpoint: `GET /api/orders`. Returns an array of the
  existing public OrderView shape, newest first, with derived current simulated
  status. Two bounded, user-scoped SELECTs; no order writes or new LLM/MCP calls.
  Response is private/no-store. The server obtains user identity from the JWT,
  not query parameters or the browser. Existing order detail/cancellation and
  all 12 MCP tools remain unchanged.
- The selected non-terminal order continues its existing automatic status
  polling. History is not shared between accounts or saved in browser storage.
- Cart/recovery refresh also reloads history before allowing reconciliation;
  a failed history fetch does not claim there are no orders.
- No migrations, seeding, extra database permissions, credentials or catalogue
  changes. The existing orders(user_id, placed_at DESC) index is reused.

## Shorthand tracking

Genie formerly recognized tracking only if the wording also included "order".
The deterministic graph now recognizes `Track <full UUID>`, `Track order <full
UUID>`, and common variants such as "Please track" or "Can you track". These
use the existing authenticated MCP tracking tool, not an LLM food search. The
authoritative order status, total and estimated ETA are returned, plus the
existing structured receipt for the UI. Partial/invalid and multiple IDs ask
for a full ID; never guess a saved order if an explicit ID is malformed.
Cancellation is still a distinct explicit command; a shortened cancellation
ID cannot accidentally refer to a different saved order. Tracking cannot
implicitly cancel or approve an order. The MCP contract and DB rights are unchanged.

## Apply and test (Windows PowerShell)

Run from any terminal. Extract relative to the repository ROOT, not backend.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_Order_History_Tracking.zip" -DestinationPath . -Force
git status --short
```

Run isolated tests first, then the full suite with the official local ZIP and
existing development database. Do not use the production restricted role for
the entire integration test suite. It deliberately creates/deletes its own fresh
test users and advances their simulated order timestamps.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
.\.venv\Scripts\python.exe -m pytest -q tests/test_order_history.py tests/test_agent_tracking.py
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -v
Remove-Item Env:RUN_DB_TESTS -ErrorAction SilentlyContinue
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\frontend"
npm.cmd test
npm.cmd run build
```

The integration test now checks unauthenticated/invalid JWT access, empty
history, current status, receipts, sorting and cross-account isolation.
Expected test collection: 84 backend, 18 frontend with the previous search fix
installed. Do not treat expected counts as actual passes.

Optional Chromium UI smoke (mocked HTTP; no official data or provider used).
In a separate PowerShell terminal start Vite:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\frontend"
npm.cmd run dev -- --host 127.0.0.1
```

Then:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\frontend"
..\backend\.venv\Scripts\python.exe -m pip install playwright
..\backend\.venv\Scripts\python.exe -m playwright install chromium
..\backend\.venv\Scripts\python.exe tests/browser_smoke.py
```

## Commit and deploy

Only after regression tests pass, from repository root:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
git add PHASE_6_ORDER_HISTORY.md backend/app/commerce.py backend/app/commerce_routes.py backend/app/agent/graph.py backend/scripts/verify_deployment.py backend/tests/test_agent_http.py backend/tests/test_agent_tracking.py backend/tests/test_commerce_integration.py backend/tests/test_order_history.py frontend/src/App.jsx frontend/src/session.js frontend/tests/session.test.js frontend/tests/browser_smoke.py
git --no-pager diff --cached --name-only
git --no-pager diff --cached --check
git grep --cached -l -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
git ls-files -- backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip
```

If the last two commands list credentials, private files or suspected secrets,
stop. A secret regex is not a complete security scan. Review staged paths.

```powershell
git commit -m "Load saved order history and recognize shorthand tracking"
git push origin main
git status
```

In Render deploy backend first (wait for Live), then frontend (wait for Live).
Keep the current environment variables and service settings unchanged. If
automatic deploy is enabled, confirm both services use the new commit; if not,
choose Manual Deploy → Deploy latest commit. No DB migrations or seed commands.

```powershell
Invoke-RestMethod "https://twiggy-genie-backend-ee2n.onrender.com/api/health"
curl.exe -i "https://twiggy-genie-backend-ee2n.onrender.com/api/orders"
```

Expect health ok/connected and unauthenticated orders HTTP 401.
Production user acceptance:
1. Open https://twiggy-genie-0jkf.onrender.com and hard refresh (Ctrl+F5).
2. Log in with the same test account that placed previous simulated orders.
3. Without entering any message, scroll to Your orders. Previous receipts
   and current status should appear automatically.
4. Log out, check with a different fresh test account; history must be empty.
5. Log back in with the original test account; its history must return.
6. Place a new simulated order only with explicit approval, then verify it
   appears and persists after logout/login.
7. In the same account, type "Track " followed by the full order UUID shown
   in the receipt (omit "order"). Expect the same status, total and ETA as
   "Track order <UUID>", without catalogue matching. Try a shortened ID:
   expect a request for the full ID. A different account must not find the order.
   Do not share credentials or tokens.

Run the expanded public integration smoke after both deployments are healthy
(only creates fresh isolated simulated evaluator orders):

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
.\.venv\Scripts\python.exe -m scripts.verify_deployment --base-url https://twiggy-genie-backend-ee2n.onrender.com --approve-simulated-test-orders
```

The smoke includes unauthorized history checks, saved receipt retrieval,
fresh-conversation shorthand tracking, and cross-user denial.

The published 85% official intent result belongs to phase6-hotfix-v2, not to
this new revision. The history feature and targeted tracking routing fix preserve MCP
contracts, but no fresh official 40-intent run has been performed here.

## Local validation before delivery

- Backend: 79 passed, 5 skipped (database/official dataset integration not
  available in the packaging environment; must run on the owner's PC).
- Frontend: 18 passed, Vite production build succeeded.
- Real Chromium with mocked HTTP passed the expanded browser journey including
  logout/login history retrieval without a chat request and empty history for
  a different mock account. This is not evidence of live production isolation;
  the real database integration test and public smoke are still required.
