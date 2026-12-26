# Changelog

All notable project changes are documented here. This file tracks product/repository releases; experiment-specific history remains in `experiments/CHANGELOG.md`.

## [Unreleased]

### Added — Stage 2.2.1 authentication foundation (2026-12-26)
- Verified by GitHub Actions run #239 for code commit `faa9c4cbd919589abb892bc304912ade9a7d6741`: Python 182 passed/11 skipped; PostgreSQL integration 11 passed; frontend production build and repository secret scan passed.
- Added operator-only initial workspace/Owner provisioning and single-use, hash-only setup proofs; no public self-signup or workspace-creation endpoint.
- Added email identity activation, Argon2id password setup with a minimal local common-password denylist hook, generic login failures, HMAC-keyed identifier/source rate limiting and hash-only opaque server-side sessions.
- Added idle/absolute session expiry, explicit session rotation, CSRF bootstrap/enforcement, workspace discovery and Membership-ID selection. Owner/Admin selection remains blocked until TOTP MFA is implemented.
- Added operator-issued password-reset proofs, credential-version increment and session revocation.
- Added PostgreSQL integration coverage for authentication, CSRF, workspace context, session rotation/logout, password reset, generic login errors and rate limiting.
- Added production validation for SUPPORTIQ_RATE_LIMIT_PEPPER and expanded CI to run the full PostgreSQL integration suite.
- Operator tokens require secure out-of-band delivery; email delivery, ordinary invitations, MFA, full RBAC and ticket workflows remain unimplemented. This checkpoint is not production-ready.

### Approved
- Owner approved SIQ-PHYS-001 v0.1.3 as the current physical PostgreSQL schema specification baseline, superseding v0.1.2 (2026-12-25); this approval is design-only.
- Owner approved SIQ-DP-001 v0.1.0 MVP recommendations (“All Approved”). OD-001/002/004/005/006/007/008/012 are resolved; OD-009 catalogue values and OD-010 retention periods remain sub-gates.

### Added
- Added SIQ-DP-001 owner decision proposal package and recorded approval in SIQ-DEC-001 v0.2.0 and SIQ-PRD-001 v0.2.0.
- Added SIQ-RBAC-001 v0.1.0 role-permission matrix, SIQ-TICKET-001 v0.1.0 ticket lifecycle/assignment model and SIQ-TEST-001 v0.1.0 PostgreSQL security integration-test plan; all three were approved by the owner on 2026-12-26.
- Added physical-design proposals for approval-gated workspace registration, password reset, TOTP factors and recovery codes, verified-email invitations and MFA session assurance in SIQ-PHYS-001 v0.1.3.

### Updated
- Updated SIQ-DOM-001 and SIQ-DB-001 to v0.2.0 for the approved MVP onboarding, workspace-selection, role, invitation, intake, routing, taxonomy and retention policies.
- Updated SIQ-API-001 to v0.2.0 with logical routes for global authentication/workspace selection, setup links, MFA, workspace registration, membership roles and explicit ticket assignment. Final Pydantic/OpenAPI schemas remain gated.
- Updated SIQ-ARCH-001 and ADR-0005/ADR-0007 to reflect approved authentication and MFA decisions.
- Owner approved SIQ-PHYS-001 v0.1.3 on 2026-12-25 as the current physical schema specification baseline, superseding v0.1.2. Approval is design-only; DDL/migrations remain gated.

### Gates
- Actual taxonomy catalogue/department mappings (OD-009) and concrete retention/deletion periods plus privacy/legal review (OD-010) remain open. No production customer data until OD-010 is approved.
- No DDL, Alembic migrations, ORM models, API endpoints, frontend features or database changes are authorized by these design decisions.

## [0.1.0] - 2026-12-24

### Added
- Completed the repository, Git history, environment, data-governance and prototype-preservation audit.
- Added the project-state checkpoint and detailed Stage 0 audit record.
- Added pinned development tooling, pre-commit hooks and a reviewed `.secrets.baseline`.
- Added GitHub Actions repository-security checks for secret scanning.
- Enabled branch protection on `main`, with required pull-request and CI settings confirmed by the owner.

### Validation
- Local Python suite: 154 tests passed.
- Local frontend dependency installation and production build passed.
- GitHub Actions runs #51, #52 and #54 passed the Python tests, frontend production build and repository security checks.
- Three detect-secrets findings were reviewed and classified as false positives; the reviewed baseline passed the repository-wide scan.

### Release
- Published annotated Git tag `v0.1.0` at commit `063f283fcef5601577bd5129ec23c27085add6ba`.
- Preserved the existing `prototype-final` tag and left `main` unchanged.
- Published a Git tag only; no GitHub Release page was created.


## Stage 1.2 architecture approval — 2026-12-25

### Approved
- Approved SIQ-ARCH-001 as the architecture baseline.
- Accepted ADR-0001 through ADR-0008.
- Added an architecture-level threat baseline and security test strategy.
- Recorded product decision resolutions/deferrals in docs/architecture/decision-log.md.

### Stage 1.3
- Began design-only work for the database model, PostgreSQL tenant isolation/RLS and API contracts.
- No production schema, migrations, API implementation or frontend feature implementation has been created or approved.


## Stage 1.3.1 conceptual domain model — 2026-12-25

- Added draft SIQ-DOM-001 defining conceptual entities, relationships and global/tenant/platform ownership.
- Added conceptual invariants for identity, membership, tenant isolation, prediction immutability, human review, assignment and audit.
- Kept unresolved PRD policy choices explicit; physical schema and API contracts remain unapproved.


## Stage 1.3.2 PostgreSQL logical design — 2026-12-25

- Added draft SIQ-DB-001 with a logical table catalogue and data ownership classifications.
- Defined tenant-aware composite key/FK conventions, RLS and transaction-pool lifecycle proposal, database role separation and PostgreSQL security test matrix.
- Documented the residual limitation of application-supplied transaction-local tenant context.
- No executable schema, migrations, ORM models or endpoints added.


### Stage 1.3.3 — API route inventory draft
- Added SIQ-API-001 with public route families, internal inference contract, tenant and permission enforcement rules, error semantics, pagination, idempotency and concurrency considerations.
- The API document remains a review draft. Deferred PRD decisions continue to block finalization of affected routes and schemas.
- No API implementation or generated OpenAPI contract has been created.


### Stage 1.3.1–1.3.3 design review — 2026-12-25
- Owner approved SIQ-DOM-001 conceptual domain baseline.
- Owner approved SIQ-DB-001 logical PostgreSQL baseline, including the MVP one-active-preset-role-per-membership simplification.
- Owner approved SIQ-API-001 logical route inventory and contract conventions.
- Outstanding PRD decisions remain explicitly deferred; decision-dependent physical schema and API behavior remain provisional.

### Stage 1.3.4 — Physical schema specification draft
- Added SIQ-PHYS-001 covering proposed PostgreSQL column types, table fields, keys, composite foreign keys, indexes, RLS scope, database roles, immutable evidence privileges and concurrency invariants.
- SIQ-PHYS-001 is design-only. No executable DDL, Alembic migration, SQLAlchemy model or database mutation was created.

### Physical schema approval
- Owner approved SIQ-PHYS-001 v0.1.3 on 2026-12-25. The document is now the approved physical schema specification baseline; OD-009 and OD-010 sub-gates remain.
- Corrected a Markdown line-break rendering defect in the initial-owner verified-identity field row while recording approval; no schema semantics changed.
### Stage 1.3 design approvals — 2026-12-26
- Owner approved SIQ-RBAC-001 v0.1.0, SIQ-TICKET-001 v0.1.0 and SIQ-TEST-001 v0.1.0 as design baselines.
- Clarified Viewer read-only access: `tickets.create` is denied to Viewer.
- Default assignment pool is active Supervisor and Agent Memberships; Owner/Admin are not default assignees.
- Platform-level Owner recovery authority and exact manual-triage/ticket-history persistence details remain separate design items.
- Latest CI run #51771039027 passed all three checks on commit `9447d359c67b7b6d23bd242539b38c3649744581`.


### Stage 1.3.8 — OD-009 taxonomy proposal
- Added SIQ-TAX-001 v0.1.0 for owner review, reconciling current PRD labels, existing configuration differences, candidate department mappings and dataset/source-label limitations.
- OD-009 remains partially resolved until explicit owner approval of actual canonical labels, department catalogue/mappings, unmapped behavior and effective catalogue version.
- No existing taxonomy config, source-label mapping, dataset annotation, model artifact, API contract or database schema was activated or modified.


### Stage 1.3.8 — OD-009 taxonomy approval
- Owner approved SIQ-TAX-001 v0.1.0 on 2026-12-26; SIQ-TAX-001 v0.1.1 records the approval. OD-009 is resolved at product-policy/catalogue level with initial version `supportiq-core-1.0.0`.
- Updated SIQ-DEC-001 to v0.4.0, SIQ-PRD-001 to v0.3.0, SIQ-API-001 to v0.3.0 and SIQ-PLAN-001 to v0.7.0.
- Updated SIQ-PHYS-001 v0.1.3 taxonomy notes; no physical table/key structure changed. The physical persistence representation of the versioned department mapping remains a pre-DDL design item.
- Dataset source mappings, data quality/licensing, gold evaluation and model release readiness remain separate ML/data gates. No config activation, model training, API code, DDL or migration was created.


### Stage 1.3.9 — OD-010 retention/privacy proposal
- Added SIQ-RET-001 v0.1.0 for owner/legal review, including a data-class retention schedule, deletion/erasure flow, legal holds, subprocessor and backup/restore controls, and an India-first statutory baseline checked 2026-12-26.
- Clarified that CERT-In's 180-day ICT log window is distinct from the forthcoming DPDP Rule 6(1)(e) one-year requirement for relevant personal-data security logs; DPDP core provisions/Rules are scheduled to commence 2027-05-13 under the 2025 notifications.
- Proposed product defaults (24-month closed-ticket/business-audit, 30-day account closure, 35-day backup, seven-day export and termination windows) are not statutory durations and remain owner/legal/customer-review items.
- OD-010 remains partially resolved; no real customer data, retention worker, deletion schema, DDL or migration is authorized.


### Stage 1.3.9 — OD-010 retention/privacy schedule approval
- Owner approved SIQ-RET-001 v0.1.1 as the SupportIQ product retention schedule, including data-class clocks, deletion/erasure, legal holds, subprocessor and backup/restore controls, exports and tenant termination.
- OD-010 is owner-approved at product-policy level; applicable privacy/legal validation remains a production gate. No real customer data, retention worker, deletion schema, DDL or migration is authorized.
\n\n### Stage 1.3 closure and Stage 2 authorization — 2026-12-26\n- Added SIQ-IMPL-001 v0.1.0 final auth/MFA/session, platform Owner recovery, Ticket event/manual-triage, department mapping, API schema and implementation boundary decisions.\n- Updated SIQ-PHYS-001 to v0.1.4 and SIQ-API-001 to v0.4.0.\n- Closed Stage 1.3 and recorded explicit owner authorization to begin Stage 2 on a separate feature branch. main remains unchanged.\n- Production customer data, production model activation and deployment remain gated by legal/privacy, dataset rights, gold evaluation and operational security review.\n

### Stage 2.1 — SaaS foundation implementation checkpoint — 2026-12-26
- Added a separate SaaS FastAPI entrypoint and runtime configuration under `src/supportiq`, keeping the experimental classifier API isolated.
- Added Argon2id password hashing, opaque token digests, email normalization, PostgreSQL engine/session helpers and transaction-local security context.
- Added SQLAlchemy global identity/workspace/session models and the first Alembic migration with Tenant/Membership RLS policies.
- Added a non-login/non-BYPASSRLS `app_runtime` capability role, disposable PostgreSQL 16 CI service, tenant-isolation integration tests and local Compose setup documentation.
- CI run #221 passed all four jobs on commit `60f3603106978c5be0484f267ba0e60e605a4687`; Python 176 passed/4 expected skips, PostgreSQL migration/RLS integration, frontend build and secret scanning passed.
- Authentication workflows, RBAC, tickets/reviews/assignment, the SaaS frontend and production governance automation remain upcoming slices. No real customer data or production ML activation.
