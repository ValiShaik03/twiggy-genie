# Twiggy Genie

India AI Open Round 2 — simulated food ordering through AI assistants.

## Phase 1
FastAPI, React + Vite, Supabase PostgreSQL, Argon2 password hashing and JWT.
See PHASE_1_GUIDE.md for Windows commands, seed and integration tests.
The original catalogue is imported locally by ID; the ZIP is not committed.
No real payments or food deliveries.

## Evaluation token
POST /api/eval/token with Content-Type: application/json:
```json
{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}
```
Response: {"token":"..."} — creates a fresh isolated user.
Use Authorization: Bearer TOKEN for protected requests.
The same validated JWT will authenticate /mcp in a later phase.

## Status
Phase 1 foundation only. Commerce, MCP, LangGraph, Groq, deployment,
and official agent evaluations are not implemented yet.
No evaluation metrics are claimed.
