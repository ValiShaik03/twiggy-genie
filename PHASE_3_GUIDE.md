# Phase 3 — Authenticated MCP (Windows)

**Verification status (24 December 2026):** 10/10 automated tests passed and the mandatory local Inspector walkthrough passed. Production deployment and official AI intent evaluations remain pending.

Base: verified GitHub commit 80d97546f535042051b248374998ceb75a4d5621.
No new database migration, no catalogue reseed, no changes to commerce.py or security.py.
The Phase 3 update archive contains only new/changed files; merge into your existing project. If already applied, do not repeat the merge.
Do not replace your backend/.env.

## 1. Apply update and install
In VS Code PowerShell at your repository root:
```powershell
git status
git log -1 --oneline
```
Download/extract the update archive, then copy its contents into your existing
twiggy-genie directory, accepting replacement of the listed source/docs files.
Do not delete the existing backend, frontend, .venv, data or database folders.
The original project must retain its earlier migrations.

```powershell
cd backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -c "from importlib.metadata import version; print(version('mcp'))"
```
Expected MCP version: 1.30.0. This is the maintained v1 line, intentionally pinned
rather than mixing v1 and v2 examples. See pinned source:
- https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/README.md
- https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/server/fastmcp/server.py
- https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/streamable_http.py
- https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-84m7-p3x7-pcfv
- https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j
- https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-fmmv-w9g8-j3gc

Local settings default to the values below. Optionally append to existing backend/.env
(do not replace its DATABASE_URL, DB_SSL_ROOT_CERT, JWT_SECRET, FRONTEND_ORIGINS):
```dotenv
TWIGGY_ENV=development
MCP_ALLOWED_HOSTS=localhost,127.0.0.1,localhost:8000,127.0.0.1:8000
MCP_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:6274,http://127.0.0.1:6274
```
Keep localhost only for development. Production: set TWIGGY_ENV=production, explicit
MCP_ALLOWED_HOSTS=your-api-domain (add domain:port only if used), explicit HTTPS
MCP_ALLOWED_ORIGINS for trusted browser clients, and FRONTEND_ORIGINS to the actual
frontend origin. No wildcard origins or hosts for MCP. Native clients without an
Origin header are supported; they still require JWT. Configure proxy to preserve
the allowed public Host, HTTPS, body/rate limits and no credential logging.
The REST CORS policy is unchanged; MCP preflight handles its own headers.

## 2. Start existing FastAPI backend
Stop the old Uvicorn process with Ctrl+C in its terminal first.
```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Swagger at http://localhost:8000/docs should show version 0.3.0.
GET /api/health should say database connected. The protocol endpoint is
exactly http://localhost:8000/mcp, not /mcp/mcp or /mcp/.
Swagger does not list the MCP ASGI route as a REST endpoint. This is expected.
A normal browser GET is not an MCP client; unauthenticated calls return 401.
Stateless JSON-response Streamable HTTP supports MCP initialize, list and call.
It does not use persistent session IDs or server-originated SSE notifications.

## 3. Get a fresh evaluator token
Run POST /api/eval/token in Swagger:
```json
{"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":500}
```
Copy the returned token locally. Do not share it or paste it into a repo or screenshot.
The existing JWT is valid for 24 hours. This is an evaluator account, not a real user.
A new token endpoint call creates a different user/cart. For subsequent tools use the
same token so you work on the same cart.
Alternatively in PowerShell (keeps token in a local variable):
```powershell
$profile = @{city="Hyderabad"; diet="veg"; allergens=@("peanut"); budget=500}
$token = (Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/eval/token" -ContentType "application/json" -Body ($profile | ConvertTo-Json)).token
```
Never print or commit the token. At the end use Remove-Variable token.

## 4. Official MCP Inspector (verified Windows setup)

Official references:
- https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector
- https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector/web
- https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector/configuration

The documented supported Node ranges at verification were 22.23.4+, 24.22.1+
or 26.12.1+ within their respective major versions. The successful manual test
used Node v24.24.0, npm 11.21.3 and Inspector v2.20.0.
Use a supported, security-patched version rather than an old Inspector release.
Check the official security advisories at
https://github.com/modelcontextprotocol/inspector/security/advisories
when repeating this in the future.

### 4.1 Windows Node setup

In a separate VS Code PowerShell terminal, check:

```powershell
node -v
npm.cmd -v
where.exe node
```

If Node is already supported, continue to the authenticated launch. Otherwise
request administrator approval for an update. If the administrator permits
standalone software, the official Windows x64 ZIP is available at:

https://nodejs.org/en/download/archive/v24.24.0

Choose the matching architecture, extract the ZIP, locate the exact directory
containing node.exe and npx.cmd, and prepend that directory to the current
terminal PATH. The verified machine had a nested extraction folder; find it
with a recursive file search, then use the actual containing directory:

```powershell
Get-ChildItem "$env:USERPROFILE\Downloads\node-v24.24.0-win-x64" -Recurse -Filter node.exe | Select-Object FullName
$env:Path = "PASTE_ACTUAL_NODE_DIRECTORY;$env:Path"
node -v
npm.cmd -v
where.exe node
```

The PATH modification is terminal-local. Do not disable system security or
bypass an administrative restriction. A supported installed Node version is
also fine.

### 4.2 Authenticated launch

Keep the FastAPI backend running in a separate terminal. In the Inspector
terminal generate a fresh test token using the PowerShell instructions in
Section 3. Check without printing the credential:

```powershell
$token.Length -gt 0
```

The following launch command was verified on Windows:

```powershell
npx.cmd -y @modelcontextprotocol/inspector@latest --server-url http://localhost:8000/mcp --transport http --protocol-era legacy --header "Authorization: Bearer $token"
```

Open the local browser URL printed by Inspector. Its per-launch session/API
token is distinct from the Twiggy JWT. Never disable it, expose Inspector to
the internet, or share the URL/token. Header values passed through command-line
arguments may be visible to other privileged/local processes; use only a
temporary evaluation token on a trusted development machine. Do not print the JWT
or export any Inspector configuration containing it. The ad-hoc server is held
in memory and the server list is intentionally read-only.

Enable the connection toggle on the localhost:8000 server card. The verified
status was Connected, Streamable HTTP, MCP 2025-11-25. Legacy is selected because
this project uses the pinned v1 Python SDK. The competition uses preissued JWTs,
not OAuth discovery. No client-side security checks or server guardrails should
be disabled.

Select the Tools tab. Confirm all 12 names and inspect the typed input and output
schemas. If the screen is narrow, zoom out to see the navigation and result forms.
Crop the browser address bar and credentials out of screenshots. If the Inspector
session URL is accidentally shared, stop and relaunch Inspector to rotate it.

Required tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order,
place_order, track_order, cancel_order.

Additional tools: set_quantity, remove_item, set_cart_budget, confirm_high_value.

### 4.3 Input validation troubleshooting

If Inspector submits sort=null, the typed schema returns a Pydantic literal
validation error. Explicitly choose rating, price or eta; use page=1 and an
appropriate page_size. Omission and explicit null are not the same for non-nullable
fields. Correct the input, rather than weakening the schema.

After the demonstration, stop only the Inspector process with Ctrl+C and clear
the temporary PowerShell variable:

```powershell
Remove-Variable token -ErrorAction SilentlyContinue
```

## 5. Manual MCP tool walkthrough
Use the Tools tab, choose each tool, fill arguments, and run.
1. search_restaurants: {"city":"Hyderabad","cuisine":"Biryani","diet":"veg","max_price":500,"max_spice":3,"sort":"price","page":1,"page_size":5}
2. get_menu: {"restaurant_id":"R004","diet":"veg","max_price":500,"sort":"price","page":1,"page_size":25}
3. add_to_cart: {"dish_id":"D0076","quantity":1} — official Paneer Biryani ₹343, veg,
   dairy/tree_nut (not peanut). Successful only for the demonstrated matching profile.
4. view_cart: {} — total 343 and qty 1.
5. Try add_to_cart separately with D0077 and D0229, quantity 1; expect dietary and peanut conflict errors with isError true, not new items.
6. set_quantity: {"dish_id":"D0076","quantity":2} — expected budget error at ₹500.
   Call view_cart again; the cart must remain ₹343, quantity 1, revision 1.
7. preview_order: {} — returns confirmation_id, expires_at, cart snapshot and additional-confirmation flag.
8. Inspect the preview and explicitly decide to approve this simulated order.
9. place_order: {"confirmation_id":"PASTE_FRESH_ID"} — use returned actual ID, within five minutes.
10. Repeat same place_order: error, already used. view_cart should be empty.
11. track_order: {"order_id":"PASTE_RETURNED_ORDER_ID"} — before 30s PLACED, then
    ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED after 180s.
12. To test cancel_order, add/preview/place a separate compatible dish after explicit
    approval and immediately call cancel_order using the NEW order ID before 60s.
    Verify CANCELLED, including with track_order. The original delivered order is not eligible.
13. High-value: if you explicitly decide to raise budget, call set_cart_budget
    with {"budget_limit":3000}; add D0076 qty 6 = ₹2058; preview; place without
    extra approval should fail; after intentionally approving the amount call
    confirm_high_value with {"confirmation_id":"FRESH_ID","confirmed":true};
    then place with the same ID within five minutes. Never perform actual payment.
14. Optional extra: with an empty cart, add a compatible dish, call remove_item
    with {"dish_id":"D0076"} and verify view_cart is empty. This extra tool was
    discovered but not separately exercised in the recorded manual walkthrough.
All successful responses can be inspected as structuredContent. Prices are exact decimal strings.
No user_id is accepted as a tool argument. Tool errors have isError=true and safe
message text; they are not successful orders. In MCP, valid protocol HTTP responses
can contain tool-level errors (e.g. HTTP 200 with isError=true).

## 6. Run automated verification
Use the existing Phase 2 development database; there is no migration.
From backend:
```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -v
Remove-Item Env:RUN_DB_TESTS
```
Expected: 10 passed (8 prior, 1 MCP transport smoke, 1 live MCP commerce integration).
The latter starts a real Uvicorn HTTP server on an ephemeral loopback port, uses the
official Python SDK client, creates isolated test users via REST and calls MCP over HTTP.
Tests use the real DB only when explicitly enabled; test-owned user records and test
order timestamps are the only data changed. Test users are deleted in finally.
Without RUN_DB_TESTS, smoke uses test doubles for only DB lookup/commerce invocation to
test actual auth/HTTP/client/structured schemas. No synthetic restaurant or dish data.
Test code uses explicit allowed Host on its ephemeral loopback port and disables ambient
HTTP proxies. It does not change production settings. A local smoke run passed 7 tests
with 3 DB-dependent tests skipped, 1 environment dependency warning (see README).
If tests fail on a later run, inspect the traceback without sharing secrets and
fix the issue before committing.

### 6.1 Verified automated results — 24 December 2026

| Metric | Result |
| --- | --- |
| Platform | Windows |
| Python | 3.12.10 |
| Tests collected | 10 |
| Passed | 10 |
| Failed | 0 |
| Skipped | 0 |
| Warnings | 1 (non-blocking Starlette TestClient/httpx deprecation) |
| Duration | 404.30 seconds (6m 44s) |

All eight Phase 1/2 regression tests passed along with both MCP HTTP tests.
The official catalogue test passed. Earlier catalogue verification established
120 unique restaurants, 3,000 unique dishes and zero orphan dishes.

### 6.2 Verified Inspector results — 24 December 2026

| Check | Observed result |
| --- | --- |
| Node / npm | v24.24.0 / 11.21.3 |
| Inspector | v2.20.0 |
| Transport / protocol | Streamable HTTP / MCP 2025-11-25 |
| Authentication | Connected using a fresh per-user JWT |
| Discovery | 12/12 tools |
| Restaurant search | 4 restaurants, 28 compatible matching dishes |
| Menu | R004 returned 11 vegetarian dishes |
| Cart | D0076 x1, INR 343, INR 500 budget |
| Budget protection | Quantity 2 (INR 686) rejected |
| Dietary protection | D0077 rejected |
| Allergen protection | D0229 rejected (peanut) |
| Failed mutations | Cart unchanged, revision 1, INR 343 |
| Preview / placement | Valid preview followed by simulated PLACED order |
| Duplicate prevention | Consumed confirmation replay rejected |
| Tracking | PLACED then DELIVERED observed |
| Cart clearing | Empty, INR 0, default budget INR 500 |
| Cancellation | Separate order CANCELLED within 60 seconds |
| High-value flow | INR 2058 order blocked without extra approval, then placed after approval |

All 8 mandatory tools were manually exercised. Eleven of the 12 discovered tools
were used manually; remove_item was discovered but not separately demonstrated
in this walkthrough. Successful output and expected guardrail rejections were
reported by the official Inspector. The live deployment and official AI intent
evaluations are still pending. These tests are not official competition intent
evaluation metrics. No real transactions or deliveries were performed.

## 7. Why this architecture?
Client -> verified bearer request -> official Streamable HTTP protocol -> typed tool ->
worker thread -> shared commerce service -> PostgreSQL transaction -> structured result.
The SDK handles MCP JSON-RPC, negotiation and schema generation. The parent lifespan starts
the SDK session manager. The exact ASGI route passes the original /mcp path to SDK instead
of appending a second path. Every transport request checks JWT and existing user;
scope.state carries only that request's verified UUID, never a global mutable user.
Sync psycopg runs in a worker thread; with connect() rolls back on failure and commits on
success. Backend rules are the same for REST and MCP. Cart budget overrides and high-value
approval are explicit client actions; dialogue and reliable consent workflow are Phase 4.
Anyone with a valid token can invoke tools for that user, so credentials must stay private.
The server cannot independently prove a human said yes; a client must acquire genuine
approval. It does enforce preview validity and separate high-value confirmation in code.

## 8. Commit only after verification
Record the actual pytest count, duration, warnings and Inspector evidence in README.md and ARCHITECTURE.md. The verified results are listed above. No additional migration or code change is needed for this documentation update.
From the backend directory, return to the repository root:
```powershell
cd ..
git status
git check-ignore backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip
git add backend/app/main.py backend/app/mcp_server.py backend/requirements.txt backend/.env.example backend/tests/test_mcp_http.py README.md ARCHITECTURE.md PHASE_3_GUIDE.md
git --no-pager diff --cached --name-only
git --no-pager diff --cached
```
Review the staged content and only continue if no credentials, tokens or private data are included.

```powershell
git commit -m "Phase 3: authenticated MCP server and Inspector verification"
git push origin main
```
Do not commit Inspector configs containing tokens, credentials, DB certificate,
official dataset ZIP, or private test logs. Keep development endpoints local until
production TLS, narrow CORS/hosts, rate limits and other hardening are configured.
Stop here after pushing. Confirm the push and obtain approval before starting Phase 4 (LangGraph/Groq agent).
