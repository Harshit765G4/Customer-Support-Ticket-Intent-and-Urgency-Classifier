# Local development — SupportIQ SaaS foundation

This repository contains two separate backend paths:

- **SaaS API foundation:** `src.supportiq.api.app:app` on port 8001. This is the new multi-tenant product foundation.
- **Experimental classifier API:** `src.api.app:app` on port 8000. This is the legacy ML demo path. It is not the SupportIQ SaaS API and must not receive real customer data.

The initial Stage 2 slice provides health/metadata endpoints, security primitives, PostgreSQL/SQLAlchemy/Alembic setup, initial identity/workspace/session tables, and PostgreSQL RLS tests. It does **not** yet provide user-facing registration, login, MFA, RBAC, ticket, review, assignment or frontend product flows.

## 1. Requirements

- Python 3.11
- Docker Desktop with Docker Compose
- Node.js 22.12+ only when developing the frontend

## 2. Python environment

PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-api.txt
```

## 3. Local PostgreSQL

Copy `.env.example` to `.env` and retain the local-only development values unless you intentionally change the loopback database configuration.

```powershell
Copy-Item .env.example .env
docker compose up -d postgres
docker compose ps
```

The checked-in Compose configuration uses PostgreSQL 16, loopback-only port binding and trust authentication for local development only. It is not a production security configuration. Never expose this port publicly or reuse trust authentication in a deployed environment.

## 4. Apply migrations and create the restricted app role

The example `.env` defines two separate URLs. `SUPPORTIQ_MIGRATION_DATABASE_URL` is for Alembic and must authenticate as the schema-owner/migration principal. `SUPPORTIQ_DATABASE_URL` is for the API and must authenticate as a login role that inherits only `app_runtime`.

For the local trust-authenticated Compose database, set `PGUSER` to the admin role while applying the migration and granting runtime privileges:

```powershell
$env:PGUSER = "postgres"
python -m alembic upgrade head
python -m alembic current
Get-Content database/roles/app_runtime.sql | docker compose exec -T postgres psql -U postgres -d supportiq
Get-Content database/roles/development_app_login.sql | docker compose exec -T postgres psql -U postgres -d supportiq
```

The `development_app_login.sql` script creates a local-only, no-password `supportiq_app` login for the trust-authenticated loopback Compose database. Never use this script in production. In production, provision a password-protected login through a secret manager, grant it membership in `app_runtime`, and keep the migration principal separate.

## 5. Start the SaaS API

Switch libpq to the restricted application login before starting the API. The runtime URL in `.env` omits credentials; libpq obtains the role from `PGUSER`.

```powershell
$env:PGUSER = "supportiq_app"
python -m uvicorn src.supportiq.api.app:app --host 127.0.0.1 --port 8001 --reload
```

Verify:

- `http://127.0.0.1:8001/health/live`
- `http://127.0.0.1:8001/health/ready`
- `http://127.0.0.1:8001/api/v1/metadata`
- `http://127.0.0.1:8001/api/v1/docs`

Readiness returns 503 until the database is configured and reachable. The production model is intentionally disabled.

## 6. Database role boundary

- `app_runtime` is a NOLOGIN capability role. It is not a table owner, superuser or BYPASSRLS role and does not have DDL, TRUNCATE or operational DELETE privileges.
- `supportiq_app` is the local-only login role that inherits the `app_runtime` grants. It is not a migration principal.
- The schema-owner/migration principal is used only for Alembic migrations and administrative grants. Never use it as the deployed API connection.
- Do not put a production login password in Git, shell history, `.env.example`, test fixtures or CI logs.
- RLS is defense in depth. App-supplied transaction-local tenant context does not protect against arbitrary SQL executed by a compromised runtime login.

## 7. Tests

Fast/unit and API tests:

```powershell
python -m pytest -ra
```

PostgreSQL RLS integration tests require a disposable/local PostgreSQL database and a migration-capable test connection. These tests create/check the runtime role and therefore run with the local development admin role:

```powershell
$env:PGUSER = "postgres"
$env:SUPPORTIQ_DATABASE_URL = "postgresql+psycopg://localhost:5432/supportiq"
python -m alembic upgrade head
python -m pytest -ra tests/integration/test_postgres_security.py
Remove-Item Env:SUPPORTIQ_DATABASE_URL
```

Use synthetic fixtures only. Never connect the test suite to customer or production data.

## 8. Stop local database

```powershell
docker compose down
```

Add `-v` only when you intentionally want to delete the local development database volume and all local test data.

## 9. Current limitations

- Login, CSRF enforcement, membership selection, MFA, RBAC, workspace registration, invitations and password reset are not implemented yet.
- Ticket CRUD, classification persistence, manual triage, HumanReview, assignment and ticket timeline are not implemented yet.
- The current legacy classifier endpoint remains experimental and must not be connected to production tenant tickets.
- Before production data: obtain privacy/legal review and customer DPA, approve data locations/retention operations, complete security review and confirm applicable sector obligations.
- Before model activation: validate dataset/model rights, independent gold data including critical urgency, calibration, thresholds, fairness/robustness and release/monitoring controls.
