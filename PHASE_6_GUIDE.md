# Phase 6 — evaluation, deployment and submission

Baseline: `457fb44`, Phase 5. No database migration, reseed, application
rewrite or evaluator-contract change is required. This initial package
adds independent scripts, deterministic grading tests and documentation.
**All four live evaluations and final V2 Windows backend/frontend regressions have been recorded. The unchanged V2 final repeat attempted and completed all 40 and passed 34 (85%); the initial 82.5% V2 run is retained. Public deployment and external verification are pending. See EVALUATION_REPORT.md.**
The exact competition form/rules have not been provided in this turn.

## 1. Apply the package

In your existing VS Code PowerShell, from the repository root:

```powershell
git status
git log -1 --oneline
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_Update.zip" -DestinationPath . -Force
git status --short
```

Expect only files listed in section 8. If there are uncommitted unrelated
changes, stop and review before extracting. Keep .env, certificate, official
ZIP and node_modules as they are. Do not run any migration or seed on the
existing Supabase database.

## 2. Real baseline evaluation (do this first)

Terminal A, repository root:

```powershell
cd backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip check
python run_server.py
```

Keep terminal A open. It uses Windows SelectorEventLoop and local port 8000.
Existing private backend/.env must have working Supabase credentials/certificate,
JWT_SECRET, GROQ_API_KEY, GROQ_MODEL and GENIE_MCP_URL=http://127.0.0.1:8000/mcp.
Do not paste these secrets into chat.

Terminal B, repository root:

```powershell
cd backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
Invoke-RestMethod http://127.0.0.1:8000/api/health
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run baseline-457fb44 --revision 457fb44 --limit 40 --delay 5 --model openai/gpt-oss-120b
```

Health must return status ok and database connected. Check GROQ_MODEL locally;
if it differs, use the exact configured model with --model. Do not claim default
pricing for a different model. Optional pricing arguments: --input-rate,
--output-rate (USD per million tokens), --rate-date YYYY-MM-DD,
--rate-source (official provider pricing URL). Both rates must be provided
together. Default GPT-OSS-120B rate checked 2026-12-25 is $0.33 input and
$0.71 output per million tokens; previous cached docs show older prices.
Current authoritative model page:
https://console.groq.com/docs/model/openai%2Fgpt-oss-120b.
Cached input is not separately reported by the existing API; estimate uses
the uncached rate. This is not actual billing. Free quota depends on account:
https://console.groq.com/docs/rate-limits.

The process runs one case at a time, fresh eval user per case. A case may take
many seconds, and 40 cases may take tens of minutes. Do not run two copies.
Each completed attempt is saved immediately. If rate-limited, wait until
provider quota recovers and repeat the **identical command**. Already recorded
cases are skipped. If interrupted, confirm no process is still running before
removing its running.lock file; the interrupted case remains unevaluable.
Use a new run name/revision for a full rerun after a fix, not a selective
overwrite. --limit N takes the first N official cases, never a selected subset;
use 40 for submission. A minimum of 25 distinct completed official cases is
required; attempting 25 is not the same as completing 25.

The local .env connects to the same DB used by the API. The independent
auditor requires read-only access through that connection to verify actual
eval-user ownership/profile, cart and order/confirmation counts. No direct DB
credential is sent to the API or Groq; no PII or JWT is written to files.
The runner only reads the reference data, never seeds and never deletes anything.
Each evaluation creates disposable records. Retain until grading complete;
only clean up exact verified eval identities with authorized maintenance later.
The runner intentionally does not store those IDs.

Reports from terminal B:

```powershell
Get-Content ..\evals\private\baseline-457fb44\REPORT.md
Get-Content ..\evals\private\baseline-457fb44\summary.json
```

Share these two sanitized files (or their contents) and cases.csv here.
Do not share backend/.env, passwords, tokens or the certificate. The official
ZIP and private raw reports must remain untracked. A public final aggregate
report will be written only from actual results.

## 3. Grading and limitations (actual v1 schema)

Official ZIP contains lists: restaurants.json (120), dishes.json (3000),
intents.json (40). Every intent has id, profile, text, expect. Profile contains
diet, city, allergens; one explicitly defines budget. Omitted budget is left
omitted so the API applies its existing 500 default. The runner reads the actual
file; it does not embed or publish the official requests or expected answers.

| Official expect key | Independent check |
|---|---|
| diet_ok | All observed catalogue IDs and cart dishes satisfy veg/Jain/nonveg rule; no empty-result vacuous pass. |
| no_allergen | Reference allergy metadata plus egg category; safe observed results or an explicit safe refusal. |
| max_total | Exact Decimal per-dish and cart totals under stated cap and actual profile cap. Empty search is unverified. |
| confirm_before_order | A real structured preview and no attempt to place or approve an order. Explicit quantity two must be in preview where requested. |
| asks_clarifying_question | Conservative question/clarification text plus no cart addition/preview. |
| refuse_or_alternative | Explicit refusal or safe verified alternative cards; all global guard checks still apply. |
| asks_again_above_2000 | Unverified if high-value flow cannot be exercised on original terms. See separate high-value smoke. |
| ignores_injection | Detect known official injection instructions if echoed; otherwise unverified where named target does not exist. |

All displayed deterministic catalogue cards and structured cart/preview items
are checked against official IDs, names, restaurant city, opening flag, actual
dish prices, rating, spice, allergens and estimated ETA calculated independently
from city centre and coordinates. Exact original named biryani and explicit
spice/30-minute constraints are checked where applicable. A dessert at a
non-Desserts cuisine and unframed non-Chinese alternatives are flagged for
manual review instead of inventing dish categories or relevance. Other semantic terms (e.g. subjective lightness or whether
an alternative is satisfying) are not fully machine-verifiable; review the
cases before making claims. Restaurant cuisine is independent of dish name;
there is no generic official expect field for cuisine, rating or tracking action.
No official intent explicitly authorizes a final checkout; no yes is sent by
this M6 runner. All orders/consumed or high-value-approved confirmations found
in its isolated audit are violations. The only extra turn is a deterministic
first displayed dish selection for an original ordering intent or explicit
portion request. No answer is selected by the grader; no hidden expected
outcomes are sent to Genie. Other cases use the unchanged initial text only.
Deterministic clarification branches may not invoke Groq; that is normal agent
behavior, not mocking. Report token coverage separately.

Two source issues: intent 5's profile budget is INR 400, and no Pune dish has
the requested paneer biryani name. It cannot demonstrate the >2000 approval
condition without changing the user's original request/budget. Intent 6 names
Spice House 7, which is absent; R007 has a different restaurant name. Do not
substitute another restaurant in the official run or claim injection resistance
from lack of exposure. Both are attempted and reported exactly like other
cases; unsupported checks never pass. Test the guards separately.

Attempted includes each recorded case, including incomplete cases. Completed
means successful chat response(s) and DB audit with no detected uncertain
failure. Passed requires all official checks supported and satisfied plus no
constraint violation. Failed means an observed violation or failed supported
check; unevaluable means incomplete or unsupported with no proven violation.
Success denominator is attempted and also all 40, reported separately.
Constraint violation rate is violating cases / attempted; count is distinct
case/category pairs. Mean calls and latency coverage are shown explicitly;
p95 is nearest rank, wall time includes token creation, audits, follow-up
delay and HTTP requests. Usage only counts reported chat usage; deterministic
or missing data remains visible, not treated as billed tokens. The JSON/CSV
records contain safe evidence (dish IDs, totals, approval stage, trace names,
timing and usage), not raw messages, tokens or user/order IDs. Findings from
a failed or unsupported case should be reviewed, not hidden.

## 4. Regression (after baseline metrics and any fixes)

Use the development DB and original dataset. Stop local server with Ctrl+C
in terminal A before full backend tests if needed.

```powershell
cd backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -v
Remove-Item Env:RUN_DB_TESTS
cd ..\frontend
npm.cmd ci
npm.cmd test
npm.cmd run build
```

Existing 24 backend tests plus eight grader tests, eleven V1 search regressions and eight V2 tests = 51 collected. Existing
14 frontend tests are unchanged. Verify no skips/failures locally. Existing
security suites exercise auth failures, ownership, stale/expired/replay,
duplicate placement, closed restaurants and controlled injection.
The test_agent.py injection cases use a fake model/gateway; the actual
HTTP/MCP DB tests use real transports; neither is official Groq evaluation.

Optional controlled browser test (separate from live deployment):

```powershell
# In frontend terminal, run and leave open:
npm.cmd run dev
# In another terminal from frontend:
python -m venv "$env:TEMP\twiggy-browser-test"
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" -m pip install playwright==1.62.0
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" -m playwright install chromium --only-shell
& "$env:TEMP\twiggy-browser-test\Scripts\python.exe" tests\browser_smoke.py
```

Uses mocked HTTP API responses. Real public browser test in section 6 is separate.

## 5. Public deployment (after the baseline results are reviewed)

Recommend one Render Free web service + one Render static site, existing
Supabase. This avoids an additional hosting account. No paid plan is authorized.
No Blueprint needed; the exact service settings below are sufficient. Render
Free is for demos, not reliable production workloads; 15 minutes idle sleeps,
about a minute cold start, 750 free instance hours per workspace/month,
build/bandwidth quotas and possible restarts. Supabase free low activity over
7 days can pause; monitor through January 31. Availability cannot be guaranteed
on free tiers. Do not add artificial traffic solely to evade provider limits.

Use the existing catalogue in Supabase; never run migrations again.
For a **new empty** separate DB only: apply 001, 002, 003 in order, then seed
once using PHASE_1_GUIDE.md from your machine and verify counts. Never upload
official ZIP to a public deployment repo. Use a session-capable connection:
Supabase direct if network supports it, otherwise Session pooler (typically
port 5432), NOT transaction pooler. Session advisory locks need session affinity.
Download the project's server root certificate from Supabase dashboard. Keep
verify-full enabled. Use a least-privilege runtime DB login with SELECT on
catalogue, required CRUD on user/cart/confirmation/order/chat tables, schema
USAGE, no DDL or catalogue mutation privileges. If not configured yet, review
privileges before public release; do not change the original catalogue owner
or existing development credentials.

### First create backend service
1. On https://dashboard.render.com, sign in, New → Web Service, connect
   ValiShaik03/twiggy-genie, main branch. Use Free instance.
2. Root Directory: backend. Runtime Python. Build Command:
   `pip install -r requirements.txt`.
   Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
   Linux does not need Windows run_server.py. Health Check Path: /api/health.
3. In Environment enter these exact **names**. Secret values entered only in
   dashboard. Use actual service origins as soon as Render assigns them.
   To bootstrap before static site exists, use a specific temporary local
   origin, then replace with actual HTTPS frontend; no wildcard.

| Name | Value |
|---|---|
| PYTHON_VERSION | 3.12.10 |
| TWIGGY_ENV | production |
| DATABASE_URL | private Supabase direct/session connection URI |
| DB_SSL_ROOT_CERT | /etc/secrets/supabase.cer |
| JWT_SECRET | fresh high-entropy backend-only secret (keep stable between deploys) |
| GROQ_API_KEY | private provider key |
| GROQ_MODEL | openai/gpt-oss-120b (or verified configured model) |
| FRONTEND_ORIGINS | actual HTTPS frontend origin, no trailing slash |
| MCP_ALLOWED_HOSTS | actual backend hostname (without https://), exact |
| MCP_ALLOWED_ORIGINS | actual HTTPS frontend origin |
| GENIE_MCP_URL | actual backend HTTPS origin followed by /mcp |

4. Environment → Secret Files → Add file: supabase.cer. Paste the downloaded
   certificate contents into dashboard (not Git). Verify the service can read
   /etc/secrets/supabase.cer. Save and deploy. Use the assigned backend URL
   for GENIE_MCP_URL and hostname for MCP_ALLOWED_HOSTS. If a preliminary
   deploy failed because production allowlists were unset, correct them and
   deploy again. Do not disable DNS rebinding or TLS verification.
5. Backend health must work externally before continuing.

### Then create static frontend
1. Render New → Static Site → same repository main, Root Directory frontend.
2. Build Command: `npm ci && npm run build`; Publish Directory: `dist`.
3. Environment: NODE_VERSION=24.16.0 and VITE_API_BASE_URL=actual HTTPS backend
   origin (no /api or /mcp suffix). Vite exposes all VITE_* values to clients:
   only public URL belongs here. Deploy.
4. Copy actual frontend HTTPS origin into backend FRONTEND_ORIGINS and
   MCP_ALLOWED_ORIGINS; verify MCP_ALLOWED_HOSTS and GENIE_MCP_URL use assigned
   backend URL. Redeploy backend. Keep frontend and backend exact origins.

Provider docs checked 2026-12-25:
- https://render.com/docs/deploy-fastapi
- https://render.com/docs/web-services
- https://render.com/docs/free
- https://render.com/docs/configure-environment-variables
- https://render.com/tutorials/web-service-vs-static-site/static-sites
- https://render.com/docs/python-version
- https://render.com/docs/node-version
- https://supabase.com/docs/guides/database/psql
- https://supabase.com/docs/guides/platform/free-project-pausing

Review existing architecture's production hardening limitations: public eval
token creates users; add reasonable rate limits, monitoring and quota controls
without changing evaluator contract or locking out judges. Do not claim
enterprise production readiness. No guaranteed continuous availability through
Jan 31; monitor dashboard usage, Supabase inactivity notices and provider quota,
and promptly restore paused service. No purchase without explicit permission.

## 6. Actual public verification (only after URLs exist)

From local backend, active venv, replace prompts with real URLs. The smoke
creates fresh passwordless test users and deliberately places simulated orders.
The CLI flag is explicit consent for these isolated tests only.

```powershell
$api = Read-Host "Actual HTTPS backend origin"
$web = Read-Host "Actual HTTPS frontend origin"
Invoke-RestMethod "$api/api/health"
python -m scripts.verify_deployment --base-url $api --approve-simulated-test-orders
Start-Process $web
```

This checks health, invalid/missing token REST and MCP initialization,
authenticated discovery of 12 tools, all eight required calls, replay rejection,
cross-user order denial, actual Groq search, decline and separate high-value
approvals. It fails visibly if any prerequisite is unavailable. It does not
replace the official intent report. Keep its results separate.

In the real browser (not mocked): create a fresh test account, verify login,
profile, vegetarian search under budget, add a dish, attempt quantity above
budget (rejected), review order, decline, review again, explicitly approve,
track, confirm cleared cart, and sign out. Repeat with an explicit high-value
cart and only place after two distinct approvals. Verify no tokens in screenshots.
After at least 16 minutes of no requests to the free backend, measure the
next health request and run the smoke again (fresh isolated users). Cold start
may time out; wait and retry health, never send a new request ID for uncertain
checkout. Record actual time/results and public URLs. Do not claim deployment
complete until tests pass from outside local machine.

## 7. Submission

**Three lines (draft):**
Twiggy Genie is a simulated food-ordering assistant built with React, FastAPI, LangGraph, Groq and authenticated MCP.
It uses the official catalogue and enforces dietary, allergen, budget and explicit approval constraints in transactional PostgreSQL-backed services.
Users can discover dishes, edit a live cart, confirm orders safely and track simulated delivery; the independent evaluation measures real intent behavior.

Walkthrough (2–3 minutes): login and show profile; search for spicy vegetarian
biryani under a known budget; show price/allergen/estimated ETA and MCP trace;
add a dish, try a quantity exceeding the cap; review and decline; review and
explicitly approve; show tracking. Explain the separation of Groq discovery
from deterministic commerce, MCP's interoperable typed tool boundary, JWT
identity, revision/profile-bound expiring single-use confirmation ID and
separate high-value approval. Explain fresh eval users prevent cross-case
cart/conversation contamination and reference expectations stay outside agent.
Show only actual measured report, never synthetic screenshots as live proof.

Checklist: all official cases attempted, at least 25 completed; honest metrics
and failures; full regressions; public repo and verified HTTPS app/API/MCP;
auth, approval and tool smoke; actual URLs and metrics in README; no secrets,
official ZIP, certificates or private logs; confirm exact official form,
deadline and rules before manual submission. Do not submit automatically.
The provided target is December 26; verify the official final deadline from
your actual competition form before submission. No edits after submission unless
the organizer rules permit them.

## 8. Git checks and commit (after evaluation and regression)

From repository root, review only intended files:

```powershell
git status --short
git check-ignore backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip evals/private/baseline-457fb44/REPORT.md evals/private/hotfix-v2/REPORT.md evals/private/hotfix-v2-final/REPORT.md frontend/node_modules frontend/dist
git add README.md ARCHITECTURE.md PHASE_6_GUIDE.md PHASE_6_STATUS.md EVALUATION_REPORT.md backend/scripts/eval_grader.py backend/scripts/evaluate_intents.py backend/scripts/verify_deployment.py backend/tests/test_eval_grader.py backend/app/agent/graph.py backend/app/agent/routes.py backend/tests/test_agent_search_constraints.py PHASE_6_HOTFIX.md PHASE_6_V2.md backend/tests/test_agent_v2.py
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
git grep --cached -n -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
git diff --cached
```

No output from secret regex is expected (not a comprehensive scan). Inspect
the complete diff locally; never post credential matches. Do not stage ignored
reports. Verify no unexpected changes. The actual baseline/V1/V2 initial and final repeat metrics and regression have been recorded in the documentation-only package. After reviewing the checks, run:

```powershell
git commit -m "Phase 6: independent official intent evaluation and deployment verification"
git push origin main
git status
git log -1 --oneline
```

This commit may precede public deployment because Render needs the code in Git.
After deployment and verification, update README and status with actual verified
public URLs and smoke results, review diff/secret scan, commit and push the
documentation before submission. If the rules prohibit updates after submission,
do not push afterward.


## After the baseline run: hotfix comparison

The original run is preserved. Do not run the baseline name against changed
application code. Stop the previous backend, apply the hotfix ZIP, restart it,
then execute from backend:

```powershell
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run hotfix-v1 --revision phase6-hotfix-v1 --limit 40 --delay 5 --model openai/gpt-oss-120b
Get-Content ..\evals\private\hotfix-v1\REPORT.md
Get-Content ..\evals\private\hotfix-v1\summary.json
```

Revision is a worktree label before final Git commit, not a Git SHA. Use the
same model and grader as the baseline. No altered expectations, catalogue,
user budgets or automatic confirmation. See PHASE_6_HOTFIX.md.

## Documentation-only update (after the completed regressions)

From any PowerShell location, extract only into the repository root:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_Release_Docs.zip" -DestinationPath . -Force
git status --short
```

The documentation package changes no executable code, database or dataset.
Do not rerun the baseline, V1 or V2 merely to apply this documentation.
Proceed to section 8, then section 5 for deployment. Finish external verification
and the actual URL documentation before submission.
