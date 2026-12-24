# Phase 4 hotfix — Windows launcher and targeted catalogue search

Merge these files into the Phase 4 project root, preserving paths. This is not
a new project or a database migration. Original Phase 1–3 services and official
catalogue are unchanged.

- backend/run_server.py: explicit Windows SelectorEventLoop; starts Uvicorn with
  the compatible async Psycopg loop. Run `python run_server.py` from backend.
- backend/tests/conftest.py: use the same loop factory in the shared HTTP test server.
- backend/app/agent/graph.py: distinguish named dish phrases from restaurant cuisine.
  For simple price-bounded "find/show me/search for [dish] under [price]" syntax,
  compile the latest user request into a catalogue q filter and explicit
  diet/spice/price constraints, avoiding stale model-imposed filters. Filter returned
  dish names before displaying/selecting them. Other requests continue via model tool
  selection; identical normalized search calls within one turn are skipped and
  repeated-only turns end. No hardcoded catalogue IDs or names in production.
  Simple phrase parsing is conservative and not a general semantic search engine.
- backend/tests/test_agent.py: regression checks for off-topic results, wrong cuisine
  and stale filter proposal, and duplicate empty-search suppression.
- Local verification: 20 passed, 4 skipped, 1 warning in 4.32s; 24 collected.
  Preliminary isolated packaging result (no live credentials there).

Manual verification: start backend with python run_server.py; make a fresh eval user
(veg, peanut, Hyderabad, INR 500), then send separate fresh-ID chat requests:
1. Find spicy vegetarian biryani under ₹300 — only matching biryani options.
2. Find paneer biryani under ₹400 — only matching paneer biryani if available.
Check tool trace; no automatic cart addition. Run full development DB suite with
RUN_DB_TESTS=1 and official ZIP as in PHASE_4_GUIDE.md.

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
