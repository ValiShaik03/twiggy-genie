# India AI Open — submission and AI walkthrough

## Three-line description (copy into the form)

Twiggy Genie is an AI food-ordering assistant that uses LangGraph, Groq and authenticated MCP tools to find compatible dishes from the official catalogue.
It enforces dietary, allergy and budget constraints, requires explicit checkout approval, and supports simulated order tracking and saved order history.
Built with React, FastAPI and Supabase PostgreSQL; measured 34/40 official intents on the earlier V2 revision and passed 102 automated regression tests on the final feature revision.

## Submission values

- Public repository: https://github.com/ValiShaik03/twiggy-genie
- Live link: https://twiggy-genie-0jkf.onrender.com
- Public backend (if requested): https://twiggy-genie-backend-ee2n.onrender.com
- MCP endpoint (if requested): https://twiggy-genie-backend-ee2n.onrender.com/mcp
- Track: AI Engineer, Build; individual submission.
- Actual feature-code revision: 7cba86f.
- Evaluation: 34 passed, 2 failed, 4 unevaluable out of 40; measured on earlier V2, not latest revision; no detected audited guardrail violations.

## Submission checklist

- [x] Repository public (verified Dec 26).
- [x] Frontend login and backend health reachable (independently verified Dec 26).
- [x] All 40 official intents attempted and completed in final earlier V2 run.
- [x] 84 backend tests (DB/ZIP enabled), 18 frontend tests, build passed.
- [x] Earlier public MCP smoke passed; owner confirmed latest UI improvements.
- [ ] Run expanded public smoke against final deployment; record actual result.
- [ ] Check cold-start behavior following genuine idle; monitor quotas.
- [ ] Review final README, evaluation report, architecture and challenge log; push documentation-only commit before submission.
- [ ] Confirm no secrets, private dataset, private reports, cert or build output in Git.
- [ ] Sign in to the India AI Open portal; compare actual form fields and deadline to official communications. Submit manually when ready.
- [ ] Save confirmation/receipt privately. Do not edit after submission unless rules allow it.
- [ ] Complete the AI walkthrough; monitor email for the invitation and take within its actual allowed time.
- [ ] Keep public live link working through January 31, 2027.

Deadline discrepancy (Dec 26): official public rules page still shows
December 26, 11:59 PM IST, while the latest organizer email dated Dec 26
says Sunday, December 27, 11:59 PM IST. Submit before the earlier deadline
to avoid risk; signed-in portal is authoritative for actual submission
status. Public rules: https://acciojob.com/aiopen/rules.
Organizer email indicates a walkthrough link arrives 1–24 hours after
submission, with 48 hours to complete it; actual invitation controls.
The submission email link redirects to the public landing page requiring
login. Exact authenticated form fields were not inspected; no submission made.

## Apply and publish these final documentation files (PowerShell)

From any directory, extract to the repository root only. This ZIP contains
documentation only, not source code changes or private data. Do not rerun
migrations or seed. Finish prior expanded smoke and idle-check evidence first;
send the measured result for an accurate README update if needed.

```powershell
Set-Location "$HOME\Downloads\Twiggy_Genie_Phase_1\twiggy-genie"
Expand-Archive -Path "$HOME\Downloads\Twiggy_Genie_Final_Submission_Docs.zip" -DestinationPath . -Force
git status --short
git add README.md ARCHITECTURE.md EVALUATION_REPORT.md DEPLOYMENT.md ENGINEERING_CHALLENGES.md SUBMISSION_GUIDE.md
git --no-pager diff --cached --name-only
git --no-pager diff --cached --check
git grep --cached -l -I -E 'gsk_[A-Za-z0-9]{20,}|postgres(ql)?://[^[:space:]]+:[^[:space:]]+@|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.'
git ls-files -- backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip evals/private frontend/node_modules frontend/dist
git check-ignore -v --no-index backend/.env frontend/.env backend/supabase.cer data/official/twiggy_genie_v1.zip evals/private/hotfix-v2-final/REPORT.md frontend/node_modules frontend/dist
```

The staged list should show just these six documentation files; whitespace,
secret-pattern scan and tracked private-file check should be empty, with
ignore rules for private paths. A regex scan is not exhaustive. Resolve
unexpected files before committing. No change is needed to the evaluator or DB.

```powershell
git commit -m "Finalize Twiggy Genie deployment and evaluation documentation"
git push origin main
git status
git log -1 --oneline
```

If Render auto-redeploys for a docs-only commit, wait for both services to
be Live; verify public health and frontend again. Confirm public GitHub README
shows correct URLs and results. Don't claim any unrecorded smoke succeeded.
Do not submit automatically.

## 3–5 minute demo

1. Open app, log in with a dedicated test account. State the project is
   simulation only. Show profile Hyderabad, dietary preference, allergen and
   ₹500 budget. Never reveal password/token.
2. Ask "Find non-vegetarian biryani under 250" on a nonveg profile. Inspect
   actual matching cards, prices, category and tool trace. Explain explicit
   meat/fish filter, while profile compatibility alone is broader.
3. Select an actual returned dish priced ₹228 if available. Ask to set quantity
   three: expected ₹684 > ₹500 rejection; if price differs pick quantity that
   exceeds budget. Show unchanged cart, then choose an affordable quantity.
4. Ask "order this". Show exact preview and expiry; decline ("no") and show no
   order placed. Request a fresh preview and explicitly approve ("yes").
5. Track using full ID copied from actual receipt, wording "Track <UUID>"
   (without order keyword). Show status, total and ETA. Log out and log in
   to show saved order history automatically. If useful, separately demonstrate
   a high-value simulated order under an explicitly changed budget and two
   confirmations, never using an actual payment.
6. Open README/EVALUATION_REPORT.md. Explain 60% baseline → 85% earlier V2
   repeat, 2 failures and 4 unevaluable, zero observed audited violations,
   102 latest regressions and honest limitations.

## Walkthrough questions — explain in your own words

**Why MCP?** Standard typed tool interface for independent assistants; same
commerce service and JWT checks as REST, rather than duplicate logic.
Streamable HTTP endpoint supports remote evaluator. 12 tools, 8 mandatory.

**Why LangGraph?** Explicit dialogue state and control flow (interpret,
discovery, safe mutation/approval) rather than letting an unconstrained LLM
choose checkout. Read-only search schemas are passed to Groq. The deterministic
graph controls previews, exact user acceptance, high-value additional approval
and recovery.

**Why confirmation IDs?** A single-use expiring UUID binds an immutable cart
snapshot and profile/cart revision. Server checks ownership, validity, expiry,
additional approval if needed, constraints, and consumes and places atomically.
Replay and stale confirmations fail.

**How does user isolation work?** JWT subject is verified; commerce queries
derive identity from token, not client-provided user ID. REST order history
only retrieves that user's latest 50. Fresh eval users isolate carts and orders,
and no judge expectations enter inference.

**What broke?** Explain one example in detail: before, explicit nonveg results
included veg/egg because profile compatibility was broader. Added separate
exact veg_type constraint and result/selection recheck; verified eight genuine
nonveg options and regression tests. Or explain Render CORS and runtime RLS.

**How did you use AI?** Discuss the actual use of AI assistance for design,
code suggestions, documentation and tests. Explain what you personally ran,
inspected and fixed. Do not claim you wrote everything manually or use
assistance during the official walkthrough contrary to rules.

**What did evaluation measure?** The independent runner used the actual
original user prompt, fresh eval JWT, real chat/MCP/DB and independently
graded evidence. Four unevaluable and two failed cases stay in denominator,
and the score is from earlier V2. Explain approximate costs from reported
token coverage, not billing; no hidden evaluator results yet.

**What would you improve?** Broader independently graded cases, tracking of
token coverage and outage-aware evaluation, production controls/quotas,
observability, deployment reliability, load testing and safe profile
clarification. Do not weaken safety or modify original dataset for a score.
