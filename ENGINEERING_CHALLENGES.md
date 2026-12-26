# Engineering challenges and verified resolutions

This records issues that actually surfaced during development, with evidence
from the project owner's terminal transcripts and screenshots. It is not a
claim that every future failure is impossible.

| Issue | Diagnosis and change | Evidence |
|---|---|---|
| Dataset import CLI and relative paths | Supply the complete ZIP argument from backend; use absolute PowerShell Resolve-Path; extract changed-file ZIPs at repo root. | Official source and DB integrity checks: 120 restaurants, 3,000 dishes, zero orphans. |
| PostgreSQL connection URI | Reserved password characters can break URI parsing; percent-encode only the password component privately, verify correct session-capable endpoint and TLS. | Database connection and catalogue import succeeded. |
| PowerShell/pytest | Wrong interpreter or script execution policy prevented pytest/venv activation. Use backend .venv Scripts python.exe explicitly, or process-scoped activation if appropriate. | Full Windows regression eventually 84/84. |
| Windows asynchronous Psycopg | Windows default Proactor loop incompatible with Psycopg async connection. Platform-aware run_server.py selects SelectorEventLoop on Windows, test fixture too. | Live HTTP chat then succeeded; original 24 backend regressions passed. |
| MCP host/session fixture | Loopback test port rejected by transport hostname checks, SDK lifespan couldn't be restarted in multiple server fixtures. Explicit test-only host list and session-scoped server fixture. | Actual HTTP smoke and MCP integration passed; production allowlist retained. |
| Named-dish relevance | Model search sometimes used cuisine for dish text and returned unrelated items. Added bounded canonical named-dish q, deterministic postfilters, duplicate suppression. | Earlier live queries: spicy veg biryani relevant 8/10 → 9/9; paneer biryani 0 → 10/10. Example traces: 2246→1164 and 7351→1247 reported tokens; not an aggregate. |
| Ambiguity, allergens and budget | Require saved/known allergens, ask for clarification, adjust per-dish max_price to quantity and total cap without raising budget. Bounded read-only fallback only on valid no-tool model response. | Official live tests rose from baseline 24/40 to V1 32/40, V2 initial 33/40. Final repeat unchanged V2 34/40. |
| Groq rate limiting | One attempt halted with provider rate limit. Runner preserved recorded unevaluable cases; resumed same run rather than regenerate successes. Longer delay for fresh final repeat. | Initial V2 38 completed; final repeat 40 completed. Both scores disclosed. |
| Live backend build command | Uvicorn was invoked in the build command before dependencies were installed. Separate pip install build and Linux uvicorn start bound to host PORT. | Subsequent public health succeeded. |
| Runtime DB permissions | Restricted runtime role instead of catalogue owner; SELECT, narrow locking permission with write protection, commerce grants and chat RLS policies. Chat initially returned 500 until runtime chat policies added. | Public smoke then passed authenticated mandatory MCP operations and real chat checkout. |
| Frontend CORS | Signup preflight showed HTTP 400 Disallowed CORS origin. Use exact deployed frontend HTTPS origin in backend settings. | Signup/login and subsequent live chat worked. |
| Explicit non-vegetarian requests | Broader nonveg profile legitimately permits veg/egg; explicit meat-only query needed distinct exact veg_type filter and final result enforcement. | Live “Find non-vegetarian biryani under 250” after fix returned eight nonveg dishes, no vegetarian or egg; 66/66 backend tests passed then. |
| Budget and safe approvals | Do not let LLM decide if money should be spent; enforce total, snapshot, expiry and single-use preview in service. | Owner live chat rejected 3 × ₹228 under ₹500; 2 × ₹228 approved only after explicit yes, no declined preview placed order. |
| Order history after logout | Orders existed in DB, but old UI only remembered those seen in current chat session. Added authenticated GET /api/orders, bounded two-query history, error/empty states, session isolation. | Latest 84 backend and 18 frontend tests passed; owner confirmed live feature working. |
| Tracking without “order” keyword | Tracking router formerly required “order”; message fell through to search. Recognize tracking verb + full UUID, route through owned authenticated MCP tracking, malformed/multiple IDs clarify. Keep cancellation separate. | Dedicated 16 tracking tests passed within 84-test suite; owner confirmed live feature working. |

## What I learned

- Separate uncertain natural-language interpretation from deterministic
  authorization and money rules.
- Test constraints both at search and at mutation time; never confuse a broad
  preference with explicit requested category.
- Validate using real HTTP + database as well as controlled unit tests.
- A live API is not sufficient: browser CORS, role permissions and deployment
  command ordering matter.
- Evaluate independently using the original inputs; document failures, missing
  usage data and rate limiting rather than hide them.
- Keep the user in control of simulated checkout and keep data and credentials
  private.

## Final public smoke retry

The first expanded smoke on December 26 stopped with an AssertionError
before printing a passing health result. The owner reran the same command and
all expanded checks passed (health 1.50 s, 12 MCP tools, mandatory operations,
replay rejection, cancellation, history/tracking isolation, real Groq chat,
decline and high-value checkout). The initial cause is unconfirmed, and
this retry is not a controlled cold-start measurement.

## Login after an idle period

The owner reported two connection errors followed by successful login on the
third attempt. Render free-service cold start is a plausible explanation,
not a confirmed diagnosis. The frontend now waits for database-backed health
readiness, has a 90-second bounded attempt and a manual connection retry.
All 23 local frontend tests and the mocked Chromium journey passed. Genuine
public cold-start verification is pending; the backend and database are unchanged.

## Remaining limitations

85% is the earlier measured V2 result, not a rerun after the final two fixes.
The remaining cases reflect unmet/unsupported expectations and catalogue
availability; do not call all 40 passed. A truly production-ready service
requires further abuse controls, load testing, monitoring and reliable hosting.
No real-world allergy guarantee, payment or delivery exists.
