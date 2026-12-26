# Local development — SupportIQ SaaS foundation

This repository now contains two separate backend paths:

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
docker compose up -d postgres
docker compose ps
$env:PGUSER = "postgres"
```

The checked-in Compose configuration uses PostgreSQL 16, loopback-only port binding and trust authentication for local development only. It is not a production security configuration. Never expose this port publicly or reuse trust authentication in a deployed environment. The example URL omits credentials; set PGUSER in the same PowerShell session before migrations and API startup.

## 4. Apply migrations

```powershell
python -m alembic upgrade head
python -m alembic current
```

The migration principal must own the schema and run migrations. The application runtime principal must not own tables, have DDL rights or bypass RLS.

## 5. Start the SaaS API

```powershell
python -m uvicorn src.supportiq.api.app:app --host 127.0.0.1 --port 8001 --reload
```

Verify:

- `http://127.0.0.1:8001/health/live`
- `http://127.0.0.1:8001/health/ready`
- `http://127.0.0.1:8001/api/v1/metadata`
- `http://127.0.0.1:8001/api/v1/docs`

Readiness returns 503 until the database is configured and reachable. The production model is intentionally disabled.

## 6. Database roles

The SQL file `database/roles/app_runtime.sql` defines the non-login capability role and conservative grants. Run it only as a database administrator after migrations. Provision a separate login principal using a secret manager or an interactive DBA process, then grant that principal membership in `app_runtime`. Do not put the login password in Git, shell history, .env.example, test fixtures or CI logs.

Example operational sequence (replace the placeholder interactively; do not commit it):

```sql
CREATE ROLE supportiq_app LOGIN PASSWORD '<value supplied from secret manager>';
GRANT app_runtime TO supportiq_app;
```

The migration principal remains separate. Do not grant the migration principal to the application login. Do not make `app_runtime` a table owner, superuser or BYPASSRLS role.

## 7. Tests

Fast/unit and API tests:

```powershell
python -m pytest -ra
```

PostgreSQL RLS integration tests (requires the disposable/local PostgreSQL DB and a migration-capable test connection):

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
