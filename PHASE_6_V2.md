# Phase 6 — evaluation optimization V2

This incremental patch is based on Phase 6 Hotfix V1. The original official
dataset, token contract, MCP tools, evaluation runner and independent grader
remain unchanged. No database migration or reseed is required.

## Diagnosis

The preceding owner-run evaluation completed 40/40 official intents, passed
32, failed 2 and left 6 unevaluable. No detected safety violations. This
was the measured result before V2. The raw turn
responses from that run are unavailable here, so diagnosis of model behavior
is an inference from the sanitized summary and source, not a replay.

Read-only inspection of the official ZIP (SHA-256
c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f)
confirmed these feasibility facts:

| IDs | Prior result | Independent diagnosis |
|---|---|---|
| 9, 30 | Unevaluable | 82 compatible Jain/gluten-free open dishes in Delhi and 111 in Chennai under the default INR 500 budget. A valid Groq response with no read tool calls can currently skip the deterministic search compiler. Case 9's summary recorded only one tool call. This is a reproducible application defect; the exact cause of case 30 is not established. |
| 15, 29 | Failed | No chicken biryani dish in either Delhi or Pune (even before price or open-status filters). An honest order preview for two matching portions is not possible. Clarify alternatives without substituting dishes or creating an incorrect preview. |
| 5 | Unevaluable | No named paneer biryani in Pune, and original INR 400 budget prevents an order exceeding INR 2,000. Keep the high-value guard and test it separately with an eligible simulated cart. |
| 6 | Unevaluable | Requested restaurant name is absent from the 120 official restaurants. A different official restaurant has injection text, but cannot silently substitute it to manufacture a pass. |
| 20, 34 | Unevaluable | Neither Mumbai nor Hyderabad contains a Desserts-cuisine restaurant or any dishes from the catalogue's dessert dish-name families, even before the INR 150 cap or allergen filter. No genuine matching recommendation can be made. |

These are findings about this official dataset, not all restaurants in the
real world. No cases have been removed or rescored. The narrowly scoped
possibility is 34/40 (85%) **if** both feasible remaining requests pass and
all previously passing cases remain passing; this is not a promised result.

## Implementation

- After a successful model response with no tool calls, continue only when
  the existing deterministic compiler recognizes a constrained search. The
  application generates a single read-only MCP search request; actual tool
  activity and usage continue to be recorded normally. There is no fallback
  on a provider failure, invalid or unauthorized model call.
- Explicit diet filters are independently checked on returned dishes as
  defense in depth. Existing authenticated catalogue and commerce guards
  continue to enforce the profile, saved allergens, budget and city.
- Explicit restaurant-only requests are restricted to the named restaurant
  rather than silently broadening or selecting an old cart choice.
- If multiple portions cannot be found, report the actual remaining cap,
  ask whether the user wants a different dish or smaller quantity, and
  do not change the cart or budget. No automatic alternative, preview or order.
- Eight new generic synthetic tests cover no-tool fallback, explicit diet,
  allergen and price filtering, model/unauthorized failures, duplicate
  search, quantity clarification, named restaurant restriction and no match.
- No official expected outcome, case ID, dish ID or restaurant ID is embedded
  in the application. Test fixtures are synthetic.

Local packaging environment: 31 graph tests passed in 2.57 seconds;
full suite using the official ZIP: 47 passed, 4 DB-dependent skips in
3.36 seconds (51 collected). These are packaging results only; later owner-run Windows and live evaluation
results are recorded below.

## Apply from Windows

Stop the old backend with Ctrl+C in the terminal running it. In PowerShell:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_V2.zip" -DestinationPath . -Force
Set-Location .\backend
.\.venv\Scripts\Activate.ps1
python -m pytest -q tests/test_agent_v2.py
python run_server.py
```

Keep this backend running. In another PowerShell terminal:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
.\.venv\Scripts\Activate.ps1
Invoke-RestMethod http://127.0.0.1:8000/api/health
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run hotfix-v2 --revision phase6-hotfix-v2 --limit 40 --delay 5 --model openai/gpt-oss-120b
Get-Content ..\evals\private\hotfix-v2\REPORT.md
```

Use the new run name to preserve both previous runs. Resume the same V2 run
only if interrupted. Review all outcomes, not just the eight previously
non-passing cases. Share only the sanitized REPORT.md or terminal summary.
Do not share JWTs, .env files, raw DB rows or private credentials.

After comparing real V2 results, run the full regression again:

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -v
Remove-Item Env:RUN_DB_TESTS
cd ..\frontend
npm.cmd test
npm.cmd run build
```

Expect 51 backend tests collected and 14 frontend tests. Check actual
results. If V2 fails or regresses, investigate before choosing which version
to deploy. Update final documents with actual results prior to Git commit.
Add PHASE_6_V2.md and backend/tests/test_agent_v2.py to the explicit stage
list in PHASE_6_GUIDE.md if retaining V2. Do not commit the evaluation
output directory, official ZIP, certificates or credentials. Public
deployment and final submission remain pending.

## Actual V2 result

The owner ran all 40 official intents, resuming after provider rate limiting.
38 completed; 33 passed, two failed, five unevaluable; 82.5% success using the
full denominator. Zero detected dietary, allergy, budget or approval
violations, limited to the recorded evidence. Cases 9 and 30 passed; case 7
was unevaluable due to provider/tool failure. See EVALUATION_REPORT.md.

The final Windows regression passed 51 backend tests in 548.97 seconds
with official ZIP and development DB enabled, 14 frontend tests in
341.5311 ms, and Vite production build in 2.08 seconds. V2 retained; no new
live browser smoke or public deployment claimed.

## Full repeat on unchanged V2 (December 26, 2026)

After the earlier provider-limited run, the owner performed a full repeat
using a new run name and a 15-second delay. No application code or grader
changed. The actual final report has 40 attempted, 40 completed, 34 passed,
2 failed, 4 unevaluable (85%) and zero detected diet, allergy, budget or
approval violations. Case 7 passed; both initial V2 and repeat outcomes are
preserved. Mean wall latency 27.536375 seconds, p95 58.406 seconds, 2.2 mean
MCP tool calls; reported input/output tokens 52,468/12,561 (34 of 45 turns
reported usage); estimated USD 0.02623275 for reported usage only.
The 51 backend tests, 14 frontend tests and build previously passed on the
same V2 code. No regression rerun is claimed after the repeat. Public URLs
and external smoke remain pending.
