# Phase 1 — Windows / VS Code

Complete these checkpoints in order. Do not continue to commerce until all pass.

## 1. Repo and folder
At https://github.com/new create a NEW public repository named twiggy-genie.
Leave README, license and gitignore unchecked because this starter contains them.
Extract the starter ZIP to your Desktop (or another folder). Open the extracted
twiggy-genie folder in VS Code. Open Terminal > New Terminal (PowerShell).

From the project root:
```powershell
git init -b main
git remote add origin https://github.com/ValiShaik03/twiggy-genie.git
git remote -v
python --version
node --version
npm --version
git --version
```
Use your own actual repository URL if it differs. Make sure this is the new repo
created after the competition unlocked. No push yet.

## 2. Backend environment
From the root:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```
The direct interpreter path avoids PowerShell activation-policy issues.
Paste the generated random secret into JWT_SECRET in backend/.env.
Never share credentials or commit the actual .env file.

## 3. Supabase
Create a new project at https://supabase.com/dashboard, e.g. twiggy-genie.
Save its database password safely. Click Connect and select Session pooler
(port 5432), copy the connection URI (replace any password placeholder; URL-encode
special characters in passwords). Download the SSL root certificate from
Database Settings. Save it locally as backend/supabase.cer.
In backend/.env, set DATABASE_URL to the URI, DB_SSL_ROOT_CERT to the certificate's
absolute Windows path (forward slashes work), JWT_SECRET to your generated secret.
For example DB_SSL_ROOT_CERT=C:/Users/yourname/Desktop/twiggy-genie/backend/supabase.cer
Do not put Supabase DB credentials in frontend environment variables.
Open SQL Editor > New query, paste database/001_initial_schema.sql and Run once.
Expected: three tables in schema twiggy.
Verify in SQL Editor:
```sql
SELECT table_name FROM information_schema.tables WHERE table_schema='twiggy' ORDER BY table_name;
```
Expected: dishes, restaurants, users. If the schema already exists, do not delete
anything; use a fresh project or inspect it first.

## 4. Official dataset
In File Explorer, create data/official inside the project. Copy the original
official ZIP there, renaming the copy to twiggy_genie_v1.zip. Do NOT extract
intents into the runtime app. The importer reads only two JSON files directly
from the original ZIP, even if the archive contains CSVs or README.
From backend:
```powershell
.\.venv\Scripts\python.exe -m scripts.seed_catalog --zip "..\data\official\twiggy_genie_v1.zip" --check-only
.\.venv\Scripts\python.exe -m scripts.seed_catalog --zip "..\data\official\twiggy_genie_v1.zip"
.\.venv\Scripts\python.exe -m scripts.seed_catalog --zip "..\data\official\twiggy_genie_v1.zip"
```
First command: Source verified: 120 unique restaurants, 3000 unique dishes, 0 orphans.
Second/third commands also print Database verified: 120 restaurants, 3000 dishes, 0 orphans.
The third command proves rerunnability.
Verify SQL:
```sql
SELECT COUNT(*) AS restaurants, COUNT(DISTINCT id) AS unique_restaurants FROM twiggy.restaurants;
SELECT COUNT(*) AS dishes, COUNT(DISTINCT id) AS unique_dishes FROM twiggy.dishes;
SELECT COUNT(*) AS orphans FROM twiggy.dishes d LEFT JOIN twiggy.restaurants r ON r.id=d.restaurant_id WHERE r.id IS NULL;
SELECT city, COUNT(*) FROM twiggy.restaurants GROUP BY city ORDER BY city;
```

## 5. Start API
From backend:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
Open http://localhost:8000/api/health -> {"status":"ok","database":"connected"}.
Swagger UI: http://localhost:8000/docs.
Try POST /api/auth/signup with:
```json
{"email":"vali-test@example.com","password":"DevTestPassword123!","city":"Hyderabad","address":"Development address","diet":"veg","allergens":["peanuts"],"budget":500}
```
Expected HTTP 201 + token. Use Authorize at top of Swagger, paste token (no Bearer prefix
in Swagger token box). GET /api/profile -> normalized peanut and the user's data, no hash.
PUT /api/profile: use city,address,diet,allergens,budget (omit email/password).
Change the budget. Log in with POST /api/auth/login, check the update persists.
POST /api/eval/token:
```json
{"diet":"jain","allergens":["peanut"],"city":"Hyderabad","budget":500}
```
Replace Swagger's authorized token with the eval token; GET /api/profile verifies
a different account, no delivery address for this test profile.

## 6. Frontend
Open another PowerShell terminal from the project root:
```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```
Open http://localhost:5173. Sign up with a new email, then edit profile, log out,
log in again, confirm values persist. Refresh requires login: token is only in memory.
Try one more account and verify its profile is independent.
For the production bundle check, stop the dev server (Ctrl+C) and run npm run build.
Expected: Vite creates dist/ without errors.

## 7. Automated integration verification
Open a third terminal, from the project root:
```powershell
cd backend
$env:TWIGGY_DATASET_ZIP = (Resolve-Path "..\data\official\twiggy_genie_v1.zip").Path
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:RUN_DB_TESTS
```
Expected: 2 passed (official catalogue validation + auth and profile isolation).
Tests create random test accounts in your development DB and clean up their known IDs.
They check wrong password, bad/absent token, duplicate email, normalized allergies,
validation, profile isolation, fresh eval identities, and Argon2 hashes.
Use this only against your development database.

## 8. Commit
From root:
```powershell
git check-ignore backend/.env backend/supabase.cer frontend/.env data/official/twiggy_genie_v1.zip
git add .
git diff --cached --name-only
git status
```
Verify all four private paths are ignored and none appear staged. Include .env.example,
README, ARCHITECTURE, SQL, Python and JSX, and npm's generated package-lock.json.
For reproducibility you can save installed Python versions:
```powershell
.\backend\.venv\Scripts\python.exe -m pip freeze | Set-Content -Encoding utf8 backend/requirements-lock.txt
git add backend/requirements-lock.txt
git diff --cached --name-only
git commit -m "Phase 1: official catalogue, authentication and profiles"
git push -u origin main
```
Verify GitHub visibility is public. Do not submit project links yet.

## Walkthrough map
database/001_initial_schema.sql: primary IDs, foreign keys, types, constraints.
backend/scripts/seed_catalog.py: verify ZIP source and transactionally UPSERT original IDs.
backend/app/config.py: local environment configuration.
backend/app/database.py: TLS verified PostgreSQL connection and request lifecycle.
backend/app/schemas.py: Pydantic validation, canonical cities and allergy labels.
backend/app/security.py: Argon2, JWT generation/validation, verified identity.
backend/app/main.py: route handlers, parameterized SQL, profile ownership, evaluation users.
frontend/src/api.js: consistent HTTP client and bearer header.
frontend/src/App.jsx: React state, account and profile forms.
backend/tests: validation and integration evidence.

## Stop after Phase 1
No MCP endpoint, agent, commerce, carts or orders yet. Token authentication is
ready to be reused by MCP. Before deployment, add a restricted DB role, request
rate limits, HTTPS, connection pooling and production CORS. Do not claim production
readiness or test results that have not been run on your DB. Submit only after all
mandatory phases are implemented, deployed and verified.
