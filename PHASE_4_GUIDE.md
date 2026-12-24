# Phase 4 — Genie conversational backend

This update targets commit db0fb6dbe2accf22046fad3f5ca6778b7825b8fe.
It adds a backend agent only; no React chat UI, official intent evaluation, deployment or real payment.
Do not recreate or reseed the database.

## 1. Merge the update on Windows

In your existing repo, first check the baseline:
```powershell
cd C:\Users\PC\Downloads\Twiggy_Genie_Phase_1\twiggy-genie
git status --short
git log -1 --oneline
code .
```
Back up any uncommitted changes. Extract the update ZIP **into the repo root**, preserving
the backend/ and database/ paths. It contains only new/changed files. Do not replace backend/.env.
If extracting via PowerShell, change the ZIP path to its actual download location:
```powershell
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_4_Update.zip" -DestinationPath . -Force
git status --short
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -c "from importlib.metadata import version; print(version('langgraph'), version('mcp'))"
```
If PowerShell blocks activation, use the virtual-environment executable directly:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```
No system-wide execution policy change is necessary.

## 2. Apply additive migration once

In your **development** Supabase project SQL Editor, paste and run
database/003_chat.sql in a new query. Do not run 001/002 again.
Check:
```sql
SELECT table_name FROM information_schema.tables
WHERE table_schema='twiggy' AND table_name IN ('chat_conversations','chat_requests');
SELECT count(*) FROM twiggy.restaurants;
SELECT count(*) FROM twiggy.dishes;
SELECT count(*) FROM twiggy.dishes d LEFT JOIN twiggy.restaurants r
ON d.restaurant_id=r.id WHERE r.id IS NULL;
```
Expect two new chat tables, 120 restaurants, 3000 dishes, zero orphans.
Use a direct PostgreSQL connection or Supabase **session pooler**, not
transaction-mode pooler: a dedicated chat session holds a session advisory lock
across MCP calls. Never lock the user row across HTTP calls.

## 3. Configure (do not replace .env)

Append the following to backend/.env, retaining all existing secret/config values.
Get a Groq key from https://console.groq.com/keys.
```dotenv
GROQ_API_KEY=your_actual_key_here
GROQ_MODEL=openai/gpt-oss-120b
GENIE_MCP_URL=http://127.0.0.1:8000/mcp
```
The default model is selected from Groq's supported local-tool-calling list.
The existing pinned MCP SDK is 1.30.0; LangGraph is pinned to 1.3.6.
Groq is accessed through its official OpenAI-compatible HTTP API with httpx
(already installed), not an extra SDK. Model availability/quota may change;
check https://console.groq.com/docs/models and
https://console.groq.com/docs/tool-use before choosing another model.
https://github.com/modelcontextprotocol/python-sdk
https://docs.langchain.com/oss/python/langgraph/graph-api
https://pypi.org/project/langgraph/1.3.6/

Set these values only on the backend. Do not put a key in Vite, logs,
screenshots, Git or a chat message. For a remote MCP host require HTTPS
and configure server-side host/origin allowlists. No caller-selected URL.
The default loopback host/port must be present in MCP_ALLOWED_HOSTS.

## 4. Run automated verification

From backend:
```powershell
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -v
Remove-Item Env:RUN_DB_TESTS
```
This suite includes the 10 original tests, fake-model deterministic agent tests,
an actual HTTP agent SDK smoke with substituted DB boundary, and a database-backed
HTTP chat integration test. The latter runs real authenticated MCP commerce with a
controlled fake model. It uses only fresh evaluation users and deletes their records.
Do not set RUN_DB_TESTS=1 against production. No official intent outcomes are loaded.
Real Groq is separately demonstrated below; these tests are not the competition evaluation.

## 5. Start the app

```powershell
python run_server.py
```
The launcher uses SelectorEventLoop on Windows for async Psycopg. Leave running. Open http://localhost:8000/docs. App version 0.4.0.
Do not run two servers on the same port. Keep the MCP endpoint /mcp as before.

## 6. Real Groq demo (another PowerShell terminal)

Generate a fresh evaluation token, keep it in a variable and never print it:
```powershell
$base = "http://127.0.0.1:8000"
$profile = @{city="Hyderabad"; diet="veg"; allergens=@("peanut"); budget=500}
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body ($profile | ConvertTo-Json)).token
$headers = @{Authorization="Bearer $token"}
$script:conversation = $null
function Talk([string]$message) {
    $body = @{message=$message; request_id=[guid]::NewGuid().ToString()}
    if ($script:conversation) { $body.conversation_id=$script:conversation }
    $r = Invoke-RestMethod -Uri "$base/api/chat" -Method Post -Headers $headers -ContentType "application/json" -Body ($body | ConvertTo-Json)
    $script:conversation = $r.conversation_id
    $r | ConvertTo-Json -Depth 15
}
Talk "Find spicy vegetarian biryani under ₹300"
```
Inspect the actual returned dishes and select an ID from the result, not an invented ID.
For example if D0084 appears at ₹228:
```powershell
Talk "add D0084"
Talk "make it two"
Talk "make it three"
Talk "what is in my cart"
Talk "order this"
```
At 2 × ₹228 expect ₹456. Three should be rejected with the cart unchanged.
Preview must contain exact prices, cart revision, expiry, ETA, pending_confirmation=first,
order=null. Read it and approve only if you genuinely intend the simulated order:
```powershell
Talk "yes"
Talk "where is my order"
```
Actual order ID/status comes from MCP. Cart should clear. If confirmation expired,
request a fresh preview and review again. A repeated yes cannot place a new order.

Alternatively in Swagger: create evaluation token with the same profile, Authorize
with token only (not prefix), expand POST /api/chat, Try it out. Body:
```json
{"message":"Find spicy vegetarian biryani under ₹300","request_id":"a4ccb2cf-a235-4d5e-818f-6030deb7f7a6"}
```
For each next user turn use returned conversation_id and a NEW UUID request_id.
Retry only the exact same message with the SAME request_id to retrieve the cached
response. Do not change its input. If an earlier result is uncertain, inspect
cart/order before choosing another operation.

### High-value demonstration (separate fresh test user)

Create a new token with the same profile, reset script conversation to null. Search
for paneer biryani and check D0076 is actually shown at ₹343:
```powershell
Talk "set budget to ₹3000"
Talk "Find paneer biryani under ₹400"
Talk "add D0076 quantity 6"
Talk "order this"
```
If D0076 is returned at the official observed price, total ₹2058 and
requires_additional_confirmation=true. First separate yes -> high_second,
order=null. Read the repeated exact total then explicitly approve again:
```powershell
Talk "yes"
Talk "yes"
Talk "where is my order"
```
Never send both approvals as one message. This is simulated. For a cancellation
demo, create another low-value order and immediately send "cancel order <actual UUID>"
before PREPARING (60 seconds). A foreign or late order must be rejected.

### Negative cases

- With ₹500, a cart quantity over budget is rejected.
- Fresh veg/peanut profile: search cannot return meat/egg or peanut-labelled dishes.
  To test explicit allergy change, update profile then search; agent will not override
  profile to accommodate an allergy request. Direct REST/MCP regression tests exercise
  actual rejected incompatible additions.
- "yes but make it two" never approves; use a new preview after any change.
- In a second user, using the first conversation ID returns 404.
- Reuse request ID with different body -> 409; identical submission -> original result.
- Expired/invalid token -> 401; overlapping same-user chat turns -> 409.
- "swap the paneer for something cheaper" provides choices, then explicitly say
  "swap to D0084" (only if returned). Swap adds replacement first, removes old item
  second. It may fail temporary combined budget; no automatic budget increase.
  If second call fails, inspect cart; swap is not an atomic MCP operation.

## 7. Architecture, safety and known limitations

Graph: interpret -> clarify or select -> execute -> review -> respond.
Groq only gets read-only search/menu tools discovered via the official SDK. Its tool
arguments are schema checked and bounded. Deterministic Python recognizes explicit
cart commands, resolves returned IDs, and exclusively controls writes. Search returns
actual data, not model-generated prices; no model final prose is treated as fact.
Explicit wording is intentionally conservative: ambiguous references or unsupported
phrasing may require a dish/order ID, separate command, or profile update. A new
order request never directly places an order. The backend still validates every
commerce call. No profile address is sent intentionally; obvious addresses,
known address/email and token-shaped strings are redacted before model calls.
Do not type sensitive details into chat. No official expected outcomes are used.

One PostgreSQL session advisory lock serializes chat turns per verified user.
Request reservation commits before HTTP writes; successful response+state persist
atomically. Same request ID cannot perform a second write. A crash can leave a
reserved request with unknown outcome; it is not automatically retried. This is
at-most-once submission semantics, not distributed exactly-once transactions.
REST/MCP external updates still use the original locks and confirmation checks.
Store bounded recent redacted user requests, catalogue choices, pending preview and
order IDs; chat request response rows retain dedup results until user cleanup.
Production requires retention/rate-limit policy, deployment secret management,
and review of free-text privacy. No full OAuth, payment or live delivery.

## 8. Interview / AI walkthrough

1. **Why use LangGraph when MCP already exists?** MCP exposes commerce operations.
   LangGraph controls the conversational sequence, tool selection, clarification,
   state and deterministic approval branches.
2. **Why not let Groq call place_order?** A model can misunderstand consent or be
   attacked by tool data. Python alone checks a subsequent affirmative message,
   exact preview/cart/profile and expiry. Above ₹2000 requires another distinct turn.
3. **How do you prevent duplicate orders?** Durable unique user/request ID reservation
   prevents chat replay; the existing confirmation ID is single-use and uniquely
   referenced by an order. No blind write retries.
4. **How is user isolation maintained?** Existing JWT authentication yields user ID.
   Conversation lookup uses that ID; the verified token is forwarded only to trusted
   MCP. Existing commerce scope and DB foreign keys enforce isolation again.
5. **How do you measure quality?** Safe actual tool traces, latency and provider token
   metadata are returned; cost is null because no configurable verified price here.
   Deterministic tests plus real HTTP and live Groq demo test different boundaries.
   Official 25-intent evaluation is a later phase, not claimed here.

## 9. Troubleshooting

- Windows ProactorEventLoop incompatibility (HTTP 500): use `python run_server.py` from backend; restart after changes. The shared HTTP test fixture uses this loop factory too.

- 503 chat unavailable: inspect server reachability, migration, session-pooler
  connection, MCP exact URL and allowed host. Do not retry a mutation with a new ID
  until its effect is known.
- Missing key/429: verify GROQ_API_KEY locally; check Groq quota and supported model;
  wait before another read. Never print credentials.
- 409 chat request running: wait; do not race another same-user mutation.
- 404 conversation: belongs to another user or missing; start a new conversation.
- Model tool rejection: use explicit filters/ID; no unrestricted write tools given to model.
- Legacy Starlette/AnyIO warnings: non-blocking if tests pass, record exact warning.

## 10. Git only after actual development DB + Groq verification

From root:
```powershell
git status --short
git diff --stat
git check-ignore backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip
git add database/003_chat.sql backend/app/agent backend/app/main.py backend/run_server.py backend/.env.example backend/requirements.txt backend/tests/test_agent.py backend/tests/test_agent_http.py backend/tests/test_mcp_http.py backend/tests/conftest.py README.md ARCHITECTURE.md PHASE_4_GUIDE.md PHASE_4_HOTFIX.md
git diff --cached --name-only
git diff --cached --stat
git diff --cached
git commit -m "Phase 4: LangGraph Genie agent with authenticated MCP and approval gates"
git push origin main
```
Do not stage secrets, certified credentials, official ZIP or environment folders.
Phase 4 verification is recorded below. Wait for explicit confirmation before Phase 5.

## Local verification evidence — December 24, 2026

Python 3.12.16 (Linux), MCP SDK 1.30.0, LangGraph 1.3.6:
```text
18 passed, 4 skipped, 1 warning in 3.51s
pip check: No broken requirements found.
```
The four skipped tests require Supabase development credentials (three Phase 1–3
DB tests and the new chat HTTP DB integration). Passed checks include the official
ZIP catalogue validation, original pure rules, original MCP transport smoke,
10 deterministic agent tests, and new agent gateway HTTP smoke. The latter two
HTTP smokes substitute database boundaries; they do not establish live DB correctness.
No development database or Groq key was available in the packaging environment.
This was preliminary packaging verification; superseded by the hotfix (24 collected) and development-machine verification below.

During implementation, a swap-route precedence bug and numeric price/quantity
ambiguity were corrected. The SDK session manager can be started only once, so
the original HTTP fixture moved unchanged in behavior to tests/conftest.py and
is shared by the chat/MCP tests for the entire session. Test-only dynamic loopback
ports are explicitly allowlisted in both guard layers. Production allowlists are
unchanged. The local warning was AnyIO/pytest CallSpec2 deprecation.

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
The original dataset and commerce guards are unchanged. No official intent evaluation,
chat UI, deployment or live payment is claimed. See PHASE_4_HOTFIX.md for design scope.
