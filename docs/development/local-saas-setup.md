# Local development — SupportIQ SaaS foundation and authentication slice

This repository contains two separate backend paths:

- **SupportIQ SaaS API:** src.supportiq.api.app:app on port 8001.
- **Experimental classifier API:** src.api.app:app on port 8000. It is not the SupportIQ SaaS API and must not receive real customer data.

The current SaaS implementation includes the PostgreSQL foundation and an initial authentication/workspace-context slice: operator-issued Owner setup proofs, email identity activation, Argon2id credentials, login/logout, opaque server-side sessions, CSRF, session rotation, workspace discovery/selection for non-privileged roles, password reset, and persistent login rate limits. TOTP MFA, ordinary member invitations, automated email delivery, full RBAC enforcement, tickets, review, assignment, and frontend product screens remain incomplete.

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

Copy .env.example to .env once and keep the local-only values:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d postgres
docker compose ps
```

The Compose configuration uses PostgreSQL 16, loopback-only port binding and trust authentication for local development only. It is not a production security configuration. Never expose this port publicly or reuse trust authentication in a deployed environment.

## 4. Apply migrations and database privileges

Use the migration/schema-owner principal for Alembic and role setup. In the local trust-authenticated Compose environment, libpq gets the username from PGUSER:

```powershell
$env:PGUSER = "postgres"
python -m alembic upgrade head
python -m alembic current

Get-Content database/roles/app_runtime.sql |
    docker compose exec -T postgres psql -U postgres -d supportiq

Get-Content database/roles/development_app_login.sql |
    docker compose exec -T postgres psql -U postgres -d supportiq
```

The role-grant script is idempotent and must be re-applied after migrations that add new runtime tables. development_app_login.sql creates a local-only, no-password supportiq_app login. Never use this script in production. A deployed environment must provision a password-protected login using a secret manager, grant it membership in app_runtime, and keep the migration principal separate.

## 5. Start the SaaS API

Run in a dedicated PowerShell terminal:

```powershell
$env:PGUSER = "supportiq_app"
python -m uvicorn src.supportiq.api.app:app --host 127.0.0.1 --port 8001 --reload
```

Verify:
- http://127.0.0.1:8001/health/live
- http://127.0.0.1:8001/health/ready
- http://127.0.0.1:8001/api/v1/metadata
- http://127.0.0.1:8001/api/v1/docs

Readiness returns 503 until the database is configured and reachable. The production model remains disabled.

## 6. Provision the first workspace Owner (operator-only)

There is no public self-signup or public tenant-creation endpoint. An authorized platform operator must first approve the workspace and execute the operator CLI using the migration/schema-owner connection. In a second terminal:

```powershell
$env:PGUSER = "postgres"
python -m src.supportiq.admin provision-workspace-owner --email "owner@example.com" --workspace-name "Example Workspace"
```

The command creates a pending workspace, pending global User, unverified email identity, invited Owner Membership and a single-use setup proof that expires after 24 hours. PostgreSQL stores only the SHA-256 digest of the proof. The CLI prints the raw proof once so an authorized operator can deliver it to the verified contact through an approved secure out-of-band channel.

**Important:** automated email delivery and an approval-request queue are not implemented. Do not paste setup tokens, passwords, session cookies or CSRF tokens into Git, tickets, chat or shared logs. Replace the example email/workspace values with approved test values.

## 7. Activate the Owner identity

In a separate PowerShell terminal, enter the one-time setup proof. The password prompt is masked:

```powershell
$setupToken = Read-Host "One-time setup token"
$securePassword = Read-Host "Create a password (12–128 characters)" -AsSecureString
$plainPassword = [System.Net.NetworkCredential]::new("", $securePassword).Password
$payload = @{ token = $setupToken; password = $plainPassword } | ConvertTo-Json
$activation = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8001/api/v1/auth/activate" -ContentType "application/json" -Body $payload -SessionVariable supportIqSession
Remove-Variable plainPassword, payload, securePassword, setupToken
$activation | Select-Object user_id, expires_at, must_change_password
```

The setup proof is single-use. Redeeming it verifies the email identity, activates the User and Membership, creates the Argon2id credential, and starts a global-auth session. The browser session cookie is HTTP-only and is held by the PowerShell web session variable.

List available workspaces:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/v1/auth/workspaces" -WebSession $supportIqSession | ConvertTo-Json -Depth 5
```

Owner/Admin workspace selection intentionally returns 403 mfa_verification_required until TOTP enrollment and verification are implemented in the next authentication slice. Do not weaken this guard. Non-privileged membership selection requires the session's CSRF token in X-CSRF-Token.

## 8. Login, CSRF, workspace and password-reset API

Available routes in the current slice:

| Method | Route | Purpose |
|---|---|---|
| POST | /api/v1/auth/activate | Redeem one-time setup proof and set password |
| POST | /api/v1/auth/login | Email/password login; generic credential errors |
| POST | /api/v1/auth/password/reset | Redeem single-use password-reset proof |
| GET | /api/v1/auth/csrf | Bootstrap CSRF token for the current session |
| GET | /api/v1/auth/me | Read current global identity and selected workspace |
| GET | /api/v1/auth/workspaces | Discover the authenticated User's active workspaces |
| POST | /api/v1/workspaces/select | Select Membership ID; CSRF required |
| POST | /api/v1/auth/session/rotate | Rotate opaque session token; CSRF required |
| POST | /api/v1/auth/logout | Revoke session; CSRF required |

To issue a password-reset proof, an authorized operator runs:

```powershell
$env:PGUSER = "postgres"
python -m src.supportiq.admin issue-password-reset --email "owner@example.com"
```

The operator must deliver the one-time 30-minute proof securely out of band. Redeeming it increments the credential version and revokes all active sessions. This operator workflow is not a public password-reset request endpoint.

Login rate limiting persists HMAC digests (not raw email addresses or source IPs), returns generic invalid-credential errors and applies a 15-minute lock after five identifier failures or thirty source failures within the configured window.

## 9. Database role boundary and production secrets

- app_runtime is a NOLOGIN capability role, not a table owner, superuser or BYPASSRLS role; it has no DDL, TRUNCATE or operational DELETE privileges.
- supportiq_app is the local-only login role inheriting app_runtime grants. It is not a migration principal.
- The schema-owner/migration principal is used only for Alembic and administrative provisioning/reset operations. Never use it for the deployed API.
- A small local common-password denylist is included as a policy hook; production must add an approved, maintained breached/common-password corpus. Production must set SUPPORTIQ_RATE_LIMIT_PEPPER to a unique random secret of at least 32 characters through a secret manager. It is intentionally blank in .env.example; development falls back to a local-only fixed value.
- Production cookies use __Host-supportiq_session, Secure, HttpOnly and SameSite=Lax. Local HTTP uses the separate supportiq_session cookie because browsers require Secure for the __Host- prefix.
- Do not put production passwords, peppers, session tokens, setup/reset proofs, TOTP material or other secrets in Git, shell history, fixtures or CI logs.
- RLS is defense in depth. App-supplied transaction-local tenant context does not protect against arbitrary SQL executed by a compromised runtime login.

## 10. Tests

Fast/unit and API tests (clear any stale database-test variables first; the app's local .env remains untouched):

```powershell
Remove-Item Env:SUPPORTIQ_DATABASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:SUPPORTIQ_MIGRATION_DATABASE_URL -ErrorAction SilentlyContinue
python -m pytest -ra
```

The unit/API tests explicitly ignore the developer .env file. PostgreSQL integration tests refuse to run unless SUPPORTIQ_DATABASE_URL points to the disposable `supportiq_test` database. Never point them at the everyday `supportiq` database.

PostgreSQL integration tests should use a separate disposable database. The tests create and alter the test-only role `supportiq_test_app`; they do not modify the local API login `supportiq_app`. Create the database once:

```powershell
docker compose exec postgres createdb -U postgres supportiq_test
```

Then run migrations and the integration tests against that database:

```powershell
$env:PGUSER = "postgres"
$env:SUPPORTIQ_DATABASE_URL = "postgresql+psycopg://postgres@localhost:5432/supportiq_test"
$env:SUPPORTIQ_MIGRATION_DATABASE_URL = "postgresql+psycopg://postgres@localhost:5432/supportiq_test"
python -m alembic upgrade head
python -m pytest -ra tests/integration
Remove-Item Env:SUPPORTIQ_DATABASE_URL
Remove-Item Env:SUPPORTIQ_MIGRATION_DATABASE_URL
```

The test role is a separate PostgreSQL cluster role. Do not use this disposable database for manual app development; test rows persist between runs. The regular local SaaS API continues to use the `supportiq` database and the `supportiq_app` login.

Use synthetic fixtures only. Never connect the test suite to customer or production data.

## 11. Stop local database

```powershell
docker compose down
```

Add -v only when you intentionally want to delete the local development database volume and all local test data.

## 12. Current limitations and production gates

- TOTP enrollment/challenge/replay protection/recovery codes remain unimplemented. Owner/Admin Memberships cannot select a workspace until MFA is completed.
- Ordinary member invitations, automated email delivery, approval queue/console, complete default-deny RBAC middleware and UI are not implemented.
- Operator CLI setup/reset proofs require secure out-of-band delivery; no email provider is configured.
- Ticket CRUD, classification persistence, manual triage, HumanReview, assignment and ticket timeline are not implemented.
- The legacy classifier endpoint remains experimental and must not be connected to production tenant tickets.
- Before production data: obtain privacy/legal review and customer DPA, validate data locations/retention and sector obligations, complete security review, rate-limit/proxy review, incident response, backup/restore and operational recovery.
- Before model activation: validate dataset/model rights, independent gold data including critical urgency, calibration, thresholds, fairness/robustness and release/monitoring controls.
