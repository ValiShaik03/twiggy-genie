# Phase 6 — Explicit non-vegetarian search relevance fix

Target code: commit 96365e3 (Phase 6 hotfix v2). This update changes only the agent search/selection logic and adds deterministic synthetic regressions. It does not modify the dataset, commerce services, profile semantics, MCP contract, credentials, RLS, confirmation gates or frontend. An explicit positive meat-only request maps to the catalogue's `veg_type=nonveg` (excludes both veg and egg). The broader `diet=nonveg` profile still allows all three dish types; profile restrictions and allergens remain enforced by MCP. The filter is applied after compiler rewrites and validated again on returned cards; explicit mismatched selections are rejected. Mixed or negated requests are not forced into a meat-only filter by this rule. The narrow parser supports common spellings, not all natural-language phrasings.

## Observed local regression results (2026-12-26)

- Six spelling regressions failed against the original Phase 6 graph, before the fix.
- After the change: 61 passed, 5 skipped in 3.12 seconds (`python -m pytest -q`, Linux scratch environment without the official dataset/DB integration credentials). 15 new synthetic test cases included. No new live evaluation or browser results claimed. The previous 85% official evaluation is for hotfix v2 prior to this patch, not the new revision.

## Apply and test on Windows

From PowerShell, close any local backend process first. Extract from the repository root, not from backend.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Phase_6_Search_Fix.zip" -DestinationPath . -Force
git status --short
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q tests/test_agent_nonveg.py tests/test_agent.py tests/test_agent_search_constraints.py tests/test_agent_v2.py
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -v
Remove-Item Env:RUN_DB_TESTS -ErrorAction SilentlyContinue
```

Do not proceed unless the tests pass. No database migrations, seed operations, provider rotations, frontend rebuild or changes to Render settings are required for this patch.

## Commit and deploy only after checks pass

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
git add backend/app/agent/graph.py backend/tests/test_agent_nonveg.py PHASE_6_SEARCH_FIX.md
git --no-pager diff --cached --name-only
git --no-pager diff --cached --check
git grep --cached -l -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
git status --short
```

Expected staged list: exactly three paths above. The credential pattern search should return no filenames (exit 1 means no match). If no other issues:

```powershell
git commit -m "Fix explicit non-vegetarian catalogue search filtering"
git push origin main
git status
git log -1 --oneline
```

Wait for the Render backend deploy to become Live on the new commit. If automatic deploy is disabled, manually deploy the latest commit. Do not change existing environment variables. Verify the actual health and run the already existing public integration smoke (fresh evaluation users and explicitly approved simulated orders only):

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie\backend"
$api = "https://twiggy-genie-backend-ee2n.onrender.com"
Invoke-RestMethod "$api/api/health"
.\.venv\Scripts\python.exe -m scripts.verify_deployment --base-url $api --approve-simulated-test-orders
```

Use a fresh browser conversation with a test non-vegetarian profile and budget 500 on https://twiggy-genie-0jkf.onrender.com. Search for `Find non-vegetarian biryani under 250` and `Find non-vegetarian dishes under 250`. Check each returned card is `nonveg`, price <=250, and no listed saved allergen; no compatible results is acceptable when the actual catalogue has no match. Search for `Find chicken biryani under 250` and then `Find biryani under 250`; generic search should not be forced to nonveg-only. Ensure cart writes still require selection and checkout requires approval. No real payments or deliveries. Record observed outputs, not hypothetical successes. Complete remaining live browser checks; update the final README and report after verifying the new deployment. The earlier official score must retain its original revision unless the full official runner is rerun against the new version.
