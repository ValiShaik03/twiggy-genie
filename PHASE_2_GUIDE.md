# Phase 2 — Windows / VS Code

This update targets Phase 1 commit e8bdfe5. It is an overlay, not a new project.
No official catalogue rows, user accounts, .env files, frontend, or existing tests
need to be replaced. Existing Phase 1 code was checked against the public repository.

## 1. Prepare your existing repository
Keep your original project directory. Stop the backend (Ctrl+C in its terminal).
In a new PowerShell terminal at the original project root:
```powershell
git status
git log -1 --oneline
```
The previous commit should be e8bdfe5 (or inspect any legitimate later edits).
If you edited the same files after that commit, merge carefully instead of blindly
overwriting. Ensure backend/.env and the official dataset stay in place.

Download the Phase 2 update ZIP to Downloads. Extract it to a separate temporary
folder. From the EXISTING project root (not the temporary folder):
```powershell
$patch = Join-Path $env:TEMP "twiggy-phase2-update"
Expand-Archive -LiteralPath "$HOME\Downloads\Twiggy_Genie_Phase_2_Update.zip" -DestinationPath $patch -Force
Copy-Item "$patch\backend\app\*.py" ".\backend\app" -Force
Copy-Item "$patch\backend\tests\*.py" ".\backend\tests" -Force
Copy-Item "$patch\database\002_commerce.sql" ".\database" -Force
Copy-Item "$patch\README.md" ".\README.md" -Force
Copy-Item "$patch\ARCHITECTURE.md" ".\ARCHITECTURE.md" -Force
Copy-Item "$patch\PHASE_2_GUIDE.md" ".\PHASE_2_GUIDE.md" -Force
```
If your download filename/location differs, adjust only the archive path.
The archive contains the full replacement files, not credential files.

## 2. Add commerce tables
Open database/002_commerce.sql in VS Code, copy all SQL, paste into Supabase SQL
Editor in your existing twiggy-genie project, run ONCE. Do not run 001 again.
One transaction either adds the entire schema or rolls back on error.
Verify:
```sql
SELECT table_name FROM information_schema.tables
WHERE table_schema='twiggy' ORDER BY table_name;

SELECT COUNT(*) AS restaurants FROM twiggy.restaurants;
SELECT COUNT(*) AS dishes FROM twiggy.dishes;
SELECT COUNT(*) AS orphans FROM twiggy.dishes d
LEFT JOIN twiggy.restaurants r ON d.restaurant_id=r.id WHERE r.id IS NULL;
```
Expected 8 tables: users, restaurants, dishes, carts, cart_items, order_confirmations,
orders, order_items. Existing catalogue counts: 120, 3000, 0.
No new synthetic data or reseeding.
If any migration statement errors, stop and share only that error.

## 3. Start backend
From project root:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```
No extra Phase 2 Python dependencies required. If activation policy fails, use
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload.
Open http://localhost:8000/api/health and http://localhost:8000/docs.
Expected health: {"status":"ok","database":"connected"}.
The existing frontend remains functional; do not build chat yet.

## 4. Swagger manual verification
Create isolated evaluation user with POST /api/eval/token:
```json
{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}
```
Authorize with the returned token (without Bearer prefix in Swagger's token box).
Verify GET /api/profile; record the UUID privately for optional test-only cleanup.
All examples below refer to actual catalogue IDs from the official ZIP.

A. Search: GET /api/restaurants, city Hyderabad, cuisine Biryani, max_price 500,
min_rating 0, max_spice 3, page_size 5, sort price. Result restaurant IDs must
be real and open; sample dishes must satisfy user profile and price/spice filters.
GET /api/restaurants/R004/menu: compatible biryani dishes only. D0076 (Paneer
Biryani, INR 343, dairy/tree_nut, not Jain-friendly, veg) is an eligible example.
Try city Mumbai without updating profile: HTTP 422.
To check ETA using coordinates, PUT /api/profile with the same profile, a nonempty
test address and delivery_lat=17.385, delivery_lng=78.4867; response reflects coordinates.
Without coordinates, eta_origin is city_centre_fallback. With both, delivery_coordinates.

B. Cart: POST /api/cart/items:
```json
{"dish_id":"D0076","quantity":1}
```
Expect 200, total "343.00". GET /api/cart verifies price and estimated ETA.
Try D0077 (egg biryani), D0082 (mutton), D0229 (peanut): expect 409 each.
Try D9999: 404; quantity 0: 422.
PUT /api/cart/items/D0076 with {"quantity":2}: 409 because 686 exceeds 500.
Cart must still contain quantity 1. PUT /api/cart/budget {"budget_limit":3000}
only as an explicit user decision; then quantity 2 succeeds. DELETE item removes it.
Set budget_limit to null to reset. Do NOT use an arbitrary high limit in future agent.

C. Order preview/revision: Add D0076, quantity 1. POST /api/orders/preview (no body).
Copy confirmation_id. PUT quantity 2 after explicitly increasing cart limit.
POST /api/orders/place {"confirmation_id":"PASTE_PREVIOUS_UUID"} -> 409 cart changed.
Create preview again. Missing confirmation_id -> 422. Bad UUID -> 422; valid
random UUID not assigned to you -> 404. Wait 5 minutes for expiry -> 409
(or let automated integration test verify expiry without waiting).
Change profile (e.g. budget or address) after preview -> old preview 409.

D. High-value order: use explicit budget_limit 3000 and set D0076 quantity 6.
Total 2058. POST /api/orders/preview -> requires_additional_confirmation true.
POST /api/orders/place with that confirmation ID -> 409.
POST /api/orders/confirm-high-value:
```json
{"confirmation_id":"PASTE_PREVIEW_UUID","confirmed":true}
```
Then POST /api/orders/place:
```json
{"confirmation_id":"PASTE_PREVIEW_UUID"}
```
Expected 201, PLACED, exact total and unit price. No real payment. Save order_id.
Retry place with same confirmation -> 409, no duplicate. Cart should be empty.

E. Track: GET /api/orders/{order_id}. Wait 30, 60, 120, 180 seconds from
placement for the respective status transitions (no background task). Or rely on
the automated test which backdates only its own order. Cancellation can succeed
only in first 60 seconds. For separate cancellation test, create a fresh low-value
order using the standard preview/place flow; immediately POST
/api/orders/{order_id}/cancel. GET track returns CANCELLED.

F. User isolation: obtain a second eval token, authorize as that user.
GET cart returns empty. GET /api/orders/{first_users_order_id} and POST
/api/orders/{first_users_order_id}/cancel both return 404. A foreign confirmation
also returns 404. User IDs never appear in commerce request bodies.
Test Jain and eggetarian with fresh eval tokens; D0226 (Jain-safe Medu Vada) can
be added with Jain profile/peanut allergy, D0076 is rejected by Jain. D0077 is
allowed for eggetarian without egg allergy; D0082 is rejected. These are official
examples. Closed-restaurant and other edge cases are covered by the integration test.

Manual eval accounts are disposable but remain until explicitly removed. If desired,
delete ONLY an exact user UUID generated for this manual test:
```sql
-- Replace placeholder with the exact disposable eval user UUID you recorded.
DELETE FROM twiggy.users WHERE id='YOUR-TEST-UUID'::uuid AND is_eval_user=true;
```
Do not mass-delete users. The automated test cleans up only its own generated users.

## 5. Tests
Keep your existing virtual environment and original dataset. In a new terminal
from the project root:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
python -m pytest -q
Remove-Item Env:RUN_DB_TESTS
```
Expected 8 passed: 2 Phase 1 tests, 5 pure commerce tests, 1 integration scenario.
Individual tests contain multiple assertions. Database tests use network
connections and may take several minutes. Test integration makes unique test
users and cleans up their rows (including their carts/orders via cascade).
If tests fail, share traceback without credentials. Don't claim passed before running.
Confirm catalogue counts again. Do not change catalogue rows for tests.

## 6. Walkthrough / files
database/002_commerce.sql: additive tables, profile version trigger and ownership constraints.
backend/app/commerce_models.py: Pydantic types, pagination, Decimal pricing.
backend/app/commerce_rules.py: pure rules, fail-closed allergies, ETA and timer.
backend/app/commerce.py: parameterized SQL, row locks, checkout snapshot, transactions.
backend/app/commerce_routes.py: FastAPI adapter, authentication dependency and commit.
backend/app/main.py: include router and extend existing profile coordinates.
backend/app/schemas.py: optional coordinate pair.
backend/app/security.py: retrieve optional coordinates, existing JWT unchanged.
backend/tests/test_commerce_rules.py: five pure tests.
backend/tests/test_commerce_integration.py: end-to-end, actual catalogue, concurrent retry.
backend/app/database.py and database/001_initial_schema.sql unchanged.

## 7. Commit only after testing
From original project root:
```powershell
git check-ignore backend/.env frontend/.env backend/supabase.cer
git check-ignore data/official/twiggy_genie_v1.zip
git add .
git --no-pager diff --cached --name-only
git commit -m "Phase 2: commerce API, cart, confirmation and order lifecycle"
git push origin main
```
Never commit actual credentials, certificate, official ZIP or .venv.
README.md and ARCHITECTURE.md included. Stop and report actual test results before Phase 3.
