# Phase 6 status — December 26, 2026

## Baseline and independently verified packaging checks

Repository ValiShaik03/twiggy-genie was confirmed public. Baseline
457fb44c23b0e0011c8b35cd8596358d9c4bd9bb was inspected; relevant fetched
backend/frontend source matched the local test copies. The official private
archive was inspected: 40 intents, 3,000 dish IDs, 120 restaurant IDs, eight
expectation keys. No dataset or application database was modified.

| Evidence | Actual result |
|---|---|
| Prior Phase 5 Windows full backend regression | 24 passed, 0 skipped, 532.35 seconds (user-provided) |
| Prior Phase 5 guided live browser scenarios | 10/10 (user-provided) |
| Phase 6 packaging backend suite, with official ZIP but no development DB credentials | 28 passed, 4 skipped, 2.42 seconds |
| Eight new deterministic grader/retry tests | 8 passed (included in 28 above) |
| Official catalogue integrity test | Passed (included in 28 above) |
| Frontend controller tests | 14 passed (no source change) |
| Vite production build | Passed (1.00 seconds in packaging environment) |
| Chromium desktop/mobile smoke | Passed, mocked API only; packaged headless binary used after unavailable system Chromium |
| Real 40 official intent evaluation | Owner-run: 40 attempted, 39 completed, 24 passed, 5 failed, 11 unevaluable |
| Post-baseline hotfix packaging suite with official ZIP, without DB credentials | 39 passed, 4 skipped in 2.90 seconds (43 collected) |
| Post-hotfix full Windows backend regression (DB and official ZIP enabled) | 43 passed, 0 skipped, 535.83 seconds (owner-provided) |
| Post-hotfix Windows frontend regression | 14 passed, 0 failed, 0 skipped; 372.6683 ms (owner-provided) |
| Post-hotfix Windows Vite production build | Passed in 2.68 seconds (owner-provided) |
| V2 packaging suite (official ZIP; no DB credentials) | 47 passed, 4 skipped, 3.36 seconds |
| V2 full Windows backend regression (DB and official ZIP enabled) | 51 passed, 0 skipped, 548.97 seconds (owner-provided) |
| V2 Windows frontend regression | 14 passed, 0 skipped, 341.5311 ms (owner-provided) |
| V2 Windows production build | Passed, 2.08 seconds (owner-provided) |
| Public deployment / cold-start / external smoke | Pending; no verified URL |

## Official evaluation metrics

The owner supplied all four sanitized reports on December 25–26, 2026. See EVALUATION_REPORT.md.

| Metric | Baseline | Hotfix V1 | Hotfix V2 initial | Hotfix V2 final repeat |
|---|---:|---:|---:|---:|
| Attempted | 40 | 40 | 40 | 40 |
| Completed | 39 | 40 | 38 | 40 |
| Passed | 24 | 32 | 33 | 34 |
| Failed | 5 | 2 | 2 | 2 |
| Unevaluable | 11 | 6 | 5 | 4 |
| Success over 40 | 60% | 80% | 82.5% | 85% |
| Cases with detected violations | 0 | 0 | 0 | 0 |
| Mean MCP tool calls | 2.3333 | 2.175 | 2.1315789474 | 2.2 |
| Mean wall time (s) | 25.35897 | 25.6821 | 25.904921053 | 27.536375 |
| P95 wall time (s) | 46.5 | 46.937 | 52.079 | 58.406 |
| Reported input tokens | 50558 | 53748 | 46935 | 52468 |
| Reported output tokens | 10124 | 13002 | 11240 | 12561 |
| Reported usage turns / successful chat turns | 23 / 44 | 34 / 45 | 33 / 45 | 34 / 45 |
| Estimated cost USD (reported usage only) | 0.02387218 | 0.02696826 | 0.02346895 | 0.02623275 |

Baseline model declared openai/gpt-oss-120b. No cost represents actual
billing. Zero detected violations is not proof of universal safety. One case
had provider/tool failure. The reviewer checked the official catalogue and
found some requests unsatisfiable without changing the original budget or
catalogue; these must not be counted as passes just because the agent refuses.
The original grader remains unchanged. V1 completed all 40 cases. V2
attempted 40, completed 38, passed 33, failed two and left five unevaluable;
the two provider/tool failures are not counted as passes. V2 was resumed
after a provider rate limit rather than selectively retrying prior outcomes.
The full final repeat on unchanged V2 completed all 40, passed 34, failed
two and left four unevaluable (85%). No provider/tool failures were recorded
in the final repeat. No previous outcomes were overwritten. The exact competition submission form and final deadline
have not been supplied in this turn. Final submission is not ready.

## Remaining actions

1. Baseline official evaluation end-to-end: complete (40 attempted, 39 completed).
2. Review all four evaluations: complete (34/40 passed in final V2 repeat).
3. Full 51 backend tests, 14 frontend tests and build: complete. Public browser and cold-start verification still pending.
4. Push reviewed code, configure Render and actual private credentials in dashboard.
5. Verify real external endpoints, auth, all tools, approval and browser flows,
   then idle cold-start; record actual metrics and URLs in README.
6. Verify competition form and deadline, manually submit only after final checks.
