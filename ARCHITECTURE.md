# Architecture

React -> FastAPI -> private PostgreSQL schema (twiggy).
Frontend never gets a database credential. The API alone accesses the DB.

## Data
users (UUID) stores authentication and one profile per user.
restaurants (original R IDs) -> dishes (original D IDs), one-to-many.
Database constraints enforce legal catalogue values and foreign keys.
The importer runs transactionally with upserts, so reruns do not duplicate rows.
Restaurant descriptions are untrusted catalogue text.
The evaluator's expected results are not loaded by the application.

## Identity
Argon2 one-way salted password hashes; HS256 signed, expiring JWTs.
Identity is derived from the verified sub claim, not supplied user IDs.
Evaluation tokens create fresh passwordless test users.
Profile isolation is enforced in the API. Commerce tables do not exist yet.

## Next phases
Commerce services will own carts, cart items, orders and expiring confirmation IDs
with user_id foreign keys; enforce ownership on every operation. ETA will use
restaurant coordinates and delivery-location coordinates, with an explicitly
documented policy for city-only evaluation profiles.
MCP and Genie will invoke the same deterministic commerce code.
Guardrails will run on mutations, not only in prompts.

## Security before deployment
Use a least-privilege runtime database role, HTTPS, narrow production CORS,
rate limits for signup/login/eval-token, connection pooling, monitoring and
test-user cleanup. Keep evaluator endpoint compatible with the required contract.
Review token expiry, revocation/session handling, and dependencies.
