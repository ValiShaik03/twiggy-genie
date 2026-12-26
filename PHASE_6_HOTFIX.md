# Phase 6 post-baseline search hotfix

Baseline real evaluation: 24/40 passed, 39/40 completed, no detected safety
constraint violations. Preserve the existing private baseline report.

## Diagnosis and changes

- A recognized allergy already in the authenticated profile was unnecessarily
  refused before search. Allow clearly delimited recognized saved restrictions,
  filter returned choices against them, and reject unknown/unsaved restrictions.
- Vague "something nice"-type requests ask a clarifying question rather than
  blindly searching.
- Explicit multiple portions constrain per-dish price using the remaining
  budget and explicit total limit. Plain named dish plus serving count keeps
  the requested dish, not a guessed cuisine.
- Clear generic meal requests avoid invented keyword or cuisine filters;
  desserts use the catalogue's official restaurant cuisine. Explicit ETA
  minutes are not monetary caps. Stale profile-version choices need a fresh
  search.
- No authenticated MCP tool schema, evaluation token, official data,
  eval grader, order confirmation or commerce guard changed.

Independent read-only inspection of the official catalogue (not sent to the
agent) found no compatible two-portion matching chicken biryani at the INR
500 budget for Delhi or Pune (cases 15 and 29). Two dessert cases (20, 34)
have no qualifying Dessert-cuisine dish under INR 150 with the original
profile. Case 5 has an incompatible budget/quantity and missing named dish;
case 6 names a restaurant not present in the catalogue and experienced a
provider/tool failure. Do not silently relabel these cases or change the user's
budget to obtain a pass.

Eleven new synthetic regression cases pass. Full packaging suite using the
original ZIP: 39 passed, 4 DB-dependent skips in 2.90 seconds; 43 collected.
No Groq or development DB credentials were available for packaging. Live
post-hotfix evaluation is now complete: 32/40 passed, 2 failed and 6 unevaluable, with 40/40 completed and zero detected constraint violations. Full owner-run Windows integration passed all 43 backend tests; 14 frontend tests and Vite build also passed. See EVALUATION_REPORT.md.

## Apply and retest

1. Stop the running backend (Ctrl+C in its terminal).
2. From repository root:

```powershell
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_Hotfix.zip" -DestinationPath . -Force
cd backend
python -m pytest -q tests/test_agent_search_constraints.py
python run_server.py
```

Check 11 tests passed. Keep this backend running. In a second terminal at
repository root, with the existing backend venv active:

```powershell
cd backend
Invoke-RestMethod http://127.0.0.1:8000/api/health
$zip = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
python -m scripts.evaluate_intents --zip $zip --run hotfix-v1 --revision phase6-hotfix-v1 --limit 40 --delay 5 --model openai/gpt-oss-120b
Get-Content ..\evals\private\hotfix-v1\REPORT.md
Get-Content ..\evals\private\hotfix-v1\summary.json
```

Use same run name only to resume interrupted post-hotfix run. Do not overwrite
baseline-457fb44. The real metrics and full regression have now been recorded; public deployment verification is still outstanding. No database migrations, reseeds or credential sharing.

This document records V1 historically. V2 is now retained; see PHASE_6_V2.md
and EVALUATION_REPORT.md for final evaluation and regression results.
