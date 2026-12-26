# SupportIQ — Stage 2 Implementation Plan

**Document ID:** SIQ-IMPL-PLAN-001  
**Version:** 0.1.2  
**Status:** Active implementation plan — Stage 2.2.1 code checkpoint CI-verified  
**Authorization:** SIQ-IMPL-001 v0.1.0, owner-approved 2026-12-26  
**Branch:** stage2/implementation-2026-12-26  
**Base:** Stage 1.3 closed branch; main remains unchanged

## 1. Implementation rules

- Build the SaaS product under src/supportiq. The existing src/api/app.py is an experimental classifier-serving path and must remain isolated from the product API.
- Treat PostgreSQL, SQLAlchemy and Alembic as the application persistence baseline. SQLite is not accepted for RLS or tenant-isolation integration coverage.
- Use a separate migration principal and a non-owner app_runtime role with NOSUPERUSER, NOBYPASSRLS, no DDL, no TRUNCATE and no DELETE on operational tables.
- Set app.user_id and app.tenant_id transaction-locally for each request. Clear context automatically through commit/rollback; test connection-pool reuse. This GUC is defense in depth and does not protect against arbitrary SQL under a compromised app_runtime.
- Never trust browser-supplied tenant, user, membership, role, status, assignment or model-review fields as authority.
- Ship coherent, tested vertical slices. Keep the deployed experimental demo and model artifacts untouched until rights and production model-release gates pass.
- Do not use real customer tickets in development/CI. Fixtures must be synthetic.

## 2. Slice status

### Stage 2.1 — Runtime and persistence foundation
- [x] Separate FastAPI SaaS app entrypoint under src/supportiq/api/app.py.
- [x] Environment-backed configuration with production checks.
- [x] Argon2id password hashing, opaque-token generation/digest helpers and email normalization.
- [x] PostgreSQL-only engine factory and transaction-local tenant/user context helper.
- [x] Initial SQLAlchemy models for global Users, identities, credentials, Tenants, Memberships and browser Sessions.
- [x] Initial Alembic migration with membership/tenant RLS policies and same-User/session composite foreign keys.
- [x] Non-login app_runtime role definition and explicit minimal privilege script.
- [x] Unit, API metadata and PostgreSQL RLS integration tests added.
- [x] CI run #221 passed all four jobs on commit 60f3603106978c5be0484f267ba0e60e605a4687 (Python 176 passed/4 expected skips; frontend build; secret scan; PostgreSQL 16 migration/RLS).
- [x] Added docker-compose.yml, .env.example and docs/development/local-saas-setup.md; documented the separate migration principal and NOLOGIN app_runtime capability role.

### Stage 2.2 — Global authentication and workspace context

#### Stage 2.2.1 — Identity setup and base session flows (implemented; CI verification pending)
- [x] Approval-gated initial workspace/Owner provisioning through a migration-principal operator CLI; no public self-signup or tenant-creation endpoint.
- [x] Single-use, hash-only, 24-hour setup proof; activation verifies the email identity and sets an Argon2id password (12–128 characters).
- [x] Login/logout with generic credential failures, hash-only 256-bit opaque sessions, 30-minute idle and 12-hour absolute expiry, revocation and explicit token rotation.
- [x] CSRF token bootstrap and enforcement on cookie-authenticated workspace selection, session rotation and logout.
- [x] Global-auth workspace discovery and Membership-ID selection; Owner/Admin selection fails closed until MFA verification.
- [x] Operator-issued, single-use, hash-only 30-minute password-reset proof; reset increments credential_version and revokes all active sessions.
- [x] Persistent HMAC-keyed login failure counters by normalized identifier and source address; five identifier failures or thirty source failures trigger a 15-minute lock.
- [ ] Existing-member invitation workflow, approval-request queue/console and automated email delivery.
- [ ] Owner/Admin TOTP enrollment/challenge, encrypted factor secret, replay prevention and one-time recovery codes.

#### Stage 2.2 remaining acceptance
- [ ] Complete MFA before activating Owner/Admin workspace context.
- [ ] Add security review for reverse-proxy source-IP trust, proof delivery, operator auditability and rate-limit record expiry.
- [ ] Verify all expiry/race/concurrency paths and complete full Stage 2.2 PostgreSQL coverage.

### Stage 2.3 — Authorization and audit
- [ ] Seed the fixed five roles and approved permissions.
- [ ] Implement default-deny permission checks and Agent assigned-ticket scope.
- [ ] Implement row-locked last-Owner invariant and successor-first transfer.
- [ ] Add tenant-scoped business audit events and restricted platform security events.
- [ ] Test every role/permission pair and concurrent Owner mutations against PostgreSQL.

### Stage 2.4 — Ticket, triage and assignment workflow
- [ ] Ticket create/list/read with tenant-scoped queries and RLS.
- [ ] Append-only ticket_events and Ticket version/ETag concurrency.
- [ ] Distinct ticket_triage_cases and manual resolution before assignment where required.
- [ ] ClassificationAttempt and immutable PredictionSnapshot persistence.
- [ ] HumanReview append-only workflow, one review per submission and same-Ticket/taxonomy integrity.
- [ ] Explicit assignment/reassignment with one-current-assignment uniqueness and row locking.
- [ ] Keep production model disabled; implement a stub/failure-safe inference adapter until release gates pass.

### Stage 2.5 — Frontend product shell
- [ ] Replace the demo navigation only after auth API is ready; keep the existing demo accessible separately.
- [ ] Login, workspace selection and MFA screens.
- [ ] Ticket queue, ticket details, history, review, triage and assignment screens.
- [ ] Generate/validate TypeScript contract types from the running FastAPI OpenAPI schema.
- [ ] UI controls reflect permissions, but server authorization remains authoritative.

### Stage 2.6 — Data governance and production readiness
- [ ] Implement approved retention clocks and deletion/tombstone orchestration with a separate privileged worker.
- [ ] Implement export expiry, backup expiry and restore tombstone replay.
- [ ] Validate DPA, Indian privacy-law applicability, sector-specific retention and data locations with qualified counsel.
- [ ] Resolve dataset/model commercial rights and approve an independently adjudicated gold set including critical urgency before any production model release.
- [ ] Complete threat model, security review, incident response, backup/restore, rate limits, abuse protection and deployment review.

## 3. Acceptance criteria for each slice

A slice is complete only when:
1. Its API schemas and authorization rules are explicit.
2. Unit tests cover validation and failure paths.
3. PostgreSQL integration tests cover tenant isolation and database integrity where relevant.
4. Logs/errors contain no passwords, opaque tokens, MFA material or full ticket bodies.
5. Migration/runtime DB privileges remain separated.
6. CI passes on the slice's exact commit.
7. Documentation and PROJECT_STATE reflect what is actually implemented and what remains open.

## 4. Current implementation boundary

Stage 2.1 creates a foundation, not a usable multi-tenant SaaS product. Login, workspace provisioning, RBAC, MFA flows, tickets, human review, assignments and frontend product workflows are not yet implemented. Production data, production model activation and deployment remain prohibited until their gates are satisfied.


## 5. Verified Stage 2.1 checkpoint — 2026-12-26

- CI run #221: all four jobs successful on implementation commit `60f3603106978c5be0484f267ba0e60e605a4687`.
- Python tests: 176 passed, 4 skipped in the main job; PostgreSQL integration is run separately against the disposable PostgreSQL 16 service and passed.
- PostgreSQL migration and tenant-isolation tests passed; the app_runtime role is non-login, non-superuser, non-BYPASSRLS and non-owner.
- Stage 2.1 foundation is complete for this checkpoint. Stage 2.2 authentication/user-facing flows, Stage 2.3 RBAC, Stage 2.4 ticket workflows, Stage 2.5 frontend product shell and Stage 2.6 governance remain unimplemented.


## 6. Stage 2.2.1 implementation checkpoint — 2026-12-26

- Added request-scoped database session dependency and authentication routes under src/supportiq/api.
- Added membership role_code constraint for the five approved presets, plus auth_proofs and auth_rate_limits persistence.
- Added operator-only workspace/initial Owner provisioning and password-reset issuance CLI using the separate migration connection. Public self-signup, public workspace creation and platform support bypass routes are not present.
- Implemented setup-proof activation, email verification on proof redemption, Argon2id credential creation, login, logout, hash-only opaque session issuance, idle/absolute expiry checks, explicit session rotation, CSRF bootstrap/enforcement, current identity, workspace discovery and Membership-ID selection.
- Owner/Admin workspace selection fails closed until TOTP MFA is implemented; this is intentional and must not be bypassed.
- Implemented operator-issued single-use password-reset proofs, credential-version increment and revocation of existing sessions.
- Added a minimal common-password denylist hook, HMAC-keyed identifier/source login rate limits and generic invalid-credential failures; production configuration requires a secret pepper of at least 32 characters and a maintained breached-password corpus remains a production integration requirement.
- Added PostgreSQL integration tests for activation, CSRF, workspace discovery/selection, session rotation/logout, MFA gate, password reset/session revocation, generic login failures and identifier rate limiting. CI now runs all tests under tests/integration.
- Operator setup/reset proofs are printed once for secure out-of-band delivery; automated email delivery and operator approval queue/audit integration remain open.
- Exact code-commit verification: GitHub Actions run #239 passed for `faa9c4cbd919589abb892bc304912ade9a7d6741` (182 Python tests passed, 11 skipped in non-PostgreSQL job; 11 PostgreSQL integration tests passed; frontend production build passed; repository secret scan passed). The documentation-only checkpoint update is not represented by that code-commit SHA. TOTP, ordinary member invitations, complete RBAC, ticket workflows, frontend product shell and production governance remain incomplete.
