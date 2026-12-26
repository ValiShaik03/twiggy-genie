# Deployed demo: configuration and verification

## Public URLs (December 26, 2026)

- Web: https://twiggy-genie-0jkf.onrender.com
- Backend: https://twiggy-genie-backend-ee2n.onrender.com
- Health: https://twiggy-genie-backend-ee2n.onrender.com/api/health
- MCP: https://twiggy-genie-backend-ee2n.onrender.com/mcp
- Repository: https://github.com/ValiShaik03/twiggy-genie (public, main)

The frontend login screen and backend health JSON (status ok, database
connected) were independently opened on December 26. The owner reported live
history/tracking working after the update. The expanded owner-run public smoke
passed on retry on December 26, including all 12 MCP tools, actual Groq chat,
history, shorthand tracking and cross-user isolation. The controlled
after-idle check remains pending.
Backend smoke revision: 7cba86f. Documentation commit: cf8fc6b. The later frontend-only readiness patch is described in PHASE_6_COLD_START.md.

## Existing Render services (no new migration or reseed)

Backend web service, root `backend`, Python 3.12.10, free instance.
Build command:
```bash
pip install -r requirements.txt
```
Start command used for hosted Linux, not build:
```bash
export MCP_ALLOWED_HOSTS="$RENDER_EXTERNAL_HOSTNAME" && export GENIE_MCP_URL="$RENDER_EXTERNAL_URL/mcp" && uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
```
Health check path: /api/health. Windows local uses backend/run_server.py,
not the Linux start command.

Backend environment names (secret values configured only in Render):
| Name | Setting |
|---|---|
| PYTHON_VERSION | 3.12.10 |
| TWIGGY_ENV | production |
| DATABASE_URL | private restricted Supabase session-capable DSN, port 5432 |
| DB_SSL_ROOT_CERT | /etc/secrets/supabase.cer |
| JWT_SECRET | stable high-entropy backend-only value |
| GROQ_API_KEY | private backend-only value |
| GROQ_MODEL | configured provider model; evaluation used openai/gpt-oss-120b |
| FRONTEND_ORIGINS | https://twiggy-genie-0jkf.onrender.com |
| MCP_ALLOWED_ORIGINS | https://twiggy-genie-0jkf.onrender.com |
| MCP_ALLOWED_HOSTS | twiggy-genie-backend-ee2n.onrender.com (start command derives it) |
| GENIE_MCP_URL | https://twiggy-genie-backend-ee2n.onrender.com/mcp (start command derives it) |

Existing downloaded Supabase certificate is stored as Render Secret File
supabase.cer, never committed. Psycopg verifies TLS in verify-full mode.
Use a session-capable PostgreSQL direct or session-pooler connection, never
transaction mode, because the chat request lock depends on session affinity.
The owner configured a separate twiggy_runtime login instead of deploying
the catalogue owner: SELECT on catalogue; narrow UPDATE(id) privilege needed
for FOR SHARE locks with a statement trigger rejecting runtime catalogue
UPDATE; required CRUD user/cart/order/confirmation/chat tables; runtime RLS
chat policies needed for SELECT/INSERT/UPDATE. Actual read/lock/protection
verification and subsequent successful public smoke were reported by owner.
Do not rerun role creation, alter the already configured grants or policies,
reseed, or rotate secrets for a documentation-only update. If this
environment is rebuilt, review grants and RLS against actual schema and
database policies rather than blindly copying admin SQL. An empty separate DB
requires 001, 002, 003 migration and a single original authorized seed (Phase 1–4
guides). No dataset or credentials uploaded to Git.

Frontend static site, root `frontend`, Node 24.16.0 as previously used in
Render, build `npm ci && npm run build`, publish `dist`.
`VITE_API_BASE_URL=https://twiggy-genie-backend-ee2n.onrender.com`.
No private value in VITE_* or frontend bundles. Exact origin, no trailing
slash, /api or /mcp suffix. Existing app is already live, so do not rebuild
or change settings unnecessarily before submission. If a documentation-only
push triggers auto-deploy, wait for services to be Live again before submitting.

## Final public verification (Windows)

From backend with existing virtual environment. Explicit command opt-in
creates only fresh simulated eval users and simulated test orders, never
real payments or delivery. Run once; share only the result lines (no tokens
or credentials).

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
.\.venv\Scripts\python.exe -m scripts.verify_deployment --base-url https://twiggy-genie-backend-ee2n.onrender.com --approve-simulated-test-orders
```

Actual owner-provided result on December 26, 2026 (code revision 7cba86f):

```text
Health passed (1.50s)
All 12 MCP tools discovered
Mandatory MCP operations, replay rejection and cancellation passed
Saved history and shorthand tracking with cross-user isolation passed
Real Groq chat, decline, separate high-value approval and checkout passed
```

The first attempt stopped with "Smoke incomplete/failed: AssertionError".
The exact cause is unconfirmed. The subsequent identical command completed
successfully; this is not evidence of a controlled cold start. No new
official 40-intent evaluation is implied. If future failures occur, retain
the actual result and inspect logs privately.

Public UI: hard refresh; log in to the existing test account, confirm saved
orders appear without message; type Track followed by full UUID; try a short
ID; verify another test account cannot view the first account's orders.
Perform a constrained search, budget rejection, preview and decline before
explicit approval. No actual credentials or order IDs in public docs.

After the backend genuinely idles at least 15 minutes (no traffic), run a
single health call and record measured latency and status:
```powershell
Measure-Command { $health = Invoke-RestMethod -Uri "https://twiggy-genie-backend-ee2n.onrender.com/api/health" -TimeoutSec 125 }
$health
```
Then open the live app and verify login/search normally. Do not label as a
cold-start test if the service did not actually sleep. Do not add artificial
keep-alive traffic to evade provider limits. Keep the app available through
January 31, 2027 (competition requirement), monitor legitimate use, restore
paused service if needed, and avoid unapproved paid subscriptions.

The readiness improvement uses a limited series of anonymous health GETs
while a user is actively opening the login screen or submitting a stale form.
No background keep-alive runs after readiness or failure. If the backend is
unreachable after 90 seconds, the user can explicitly retry the connection.
It does not retry authenticated or commerce writes. The controlled public
idle test is still required; local browser tests simulate startup responses.

## Known free-tier constraints

Render official docs (checked December 26): free services may spin down after
15 minutes idle and need about a minute to start again; static sites and web
services have usage limits. Supabase free-tier pausing and Groq provider
quotas can affect availability. No guaranteed uptime, real commerce SLA or
capacity claim. Current provider terms can change.
- https://render.com/docs/free
- https://render.com/docs/deploy-fastapi
- https://render.com/docs/configure-environment-variables
- https://supabase.com/docs/guides/platform/free-project-pausing
- https://supabase.com/docs/guides/database/psql
