# Final frontend readiness patch

Base: cf8fc6b, backend revision 7cba86f. User observed two failed logins,
then a successful third login. Cold start is plausible, not confirmed by logs.

## Scope and evidence

The login/signup form checks GET /api/health anonymously on mount. Healthy
means status ok AND database connected. It waits up to 90 seconds, aborts
individual probes after at most 20 seconds, and retries after 3 seconds where
time permits. It shows a connection message while checking, leaves credential
fields editable, disables submitting until ready, and offers a manual
connection retry on timeout. A readiness result over 30 seconds old is checked
again before credentials are sent.

No login/signup POST is automatically replayed. No cart or order action is
automatically replayed by this patch. Authentication, MCP, Groq, backend,
catalogue and database remain unchanged. No continuous artificial keep-alive.

Actual local verification (Dec 26): 23/23 Node frontend tests passed (18
existing + 5 readiness tests); Vite build passed. Full Chromium browser
journey against the mocked HTTP API passed after two simulated startup
failures; it asserted the auth button was disabled until readiness and no
auth request was sent before health succeeded. These are controlled tests,
not the deployed site's cold-start latency. Existing 84 backend tests and
85% official V2 evaluation are historical evidence, not rerun for this patch.
This archive also corrects the earlier incomplete public smoke documentation
to reflect the owner-reported successful retry at 7cba86f.

## Install and verify (Windows PowerShell)

Download the latest Twiggy_Genie_Cold_Start_Fix.zip and extract at repo root.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Cold_Start_Fix.zip" -DestinationPath . -Force
git status --short
Set-Location frontend
npm.cmd test
npm.cmd run build
```

Expected: 23 tests passed and successful build. Stop on errors. No backend
migration, reseed, or full evaluation rerun needed for this frontend-only
change.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
git add frontend/src/App.jsx frontend/src/api.js frontend/src/readiness.js frontend/tests/readiness.test.js frontend/tests/browser_smoke.py README.md ARCHITECTURE.md DEPLOYMENT.md ENGINEERING_CHALLENGES.md SUBMISSION_GUIDE.md PHASE_6_COLD_START.md
git --no-pager diff --cached --name-only
git --no-pager diff --cached --check
git grep --cached -l -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
git ls-files -- backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip evals/private frontend/node_modules frontend/dist
```

Review the staged filenames. The whitespace check, credential-pattern scan,
and private tracked-file check should be empty. A pattern scan is not exhaustive.
Then commit and push:

```powershell
git commit -m "Handle backend cold starts before authentication"
git push origin main
git status
git log -1 --oneline
```

Wait until Render frontend is Live on the new revision. If backend auto-deploys,
wait for it too. Do not alter environment variables.

## Verify the real public behavior

1. Confirm the app works while warm. Log in and verify the dashboard.
2. Close all app tabs and stop using the backend for at least 15 minutes.
   Check the Render backend events/logs for actual spin-down if available.
3. Open https://twiggy-genie-0jkf.onrender.com in a fresh private tab.
   Do not visit the health endpoint first (that would wake the service).
4. If it was sleeping, the connection message should appear and the login
   button should remain disabled. You may fill credentials while waiting.
5. When the login button enables, log in once. Verify dashboard and saved
   orders. No password, token, or order UUID should be shared.
6. If readiness fails after 90 seconds, the manual connection retry appears.
   Record the observed result and logs privately. Do not call it a successful
   cold start if the service never actually slept.

Free hosting still may sleep, quota-limit or become unavailable. This change
does not eliminate the actual wake delay; it avoids premature auth submissions.
Deploy and verify before submitting, not after.
