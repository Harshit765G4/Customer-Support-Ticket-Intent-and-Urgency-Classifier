# Changelog

All notable project changes are documented here. This file tracks product/repository releases; experiment-specific history remains in `experiments/CHANGELOG.md`.

## [Unreleased]

### Approved
- Owner approved SIQ-PHYS-001 version 0.1.2 on 2026-12-25 as the physical PostgreSQL schema specification baseline. Decision-dependent details remain conditional; approval does not authorize DDL, migrations, ORM models or database changes.
- Owner approved SIQ-DP-001 MVP decision recommendations on 2026-12-25. OD-001/002/004/005/006/007/008/012 are resolved; OD-009 taxonomy values and OD-010 concrete retention periods remain separate gates.

### Added
- Added SIQ-DP-001 with owner-review recommendations for the ten remaining deferred PRD decisions. The document records proposals only; no deferred decision is treated as resolved.

### Updated
- Revised SIQ-PHYS-001 to version 0.1.2 after a second integrity pass: added an explicit Tenant-root FK invariant for all tenant-owned tables, a TaxonomyLabel-to-TaxonomyVersion FK, one-snapshot-per-classification-attempt uniqueness, required intent/urgency output semantics and a serialized Tenant-root lock for last-Owner protection.
- The version 0.1.1 review fixes remain: HumanReview taxonomy-version continuity and composite candidate-key ordering, same-User session rotation, restrictive platform-security references and SELECT-only own-Membership discovery before tenant selection. SIQ-PHYS-001 remains a draft pending owner approval.

### Added
- Recorded the Stage 0 repository, Git, environment and data audit.
- Added the root project-state checkpoint for safe hand-offs between sessions.
- Added pinned development tooling for formatting, linting, pre-commit validation and secret detection.

### Added
- Owner-approved SupportIQ Product Requirements Document (SIQ-PRD-001).
- Owner-approved system architecture and eight accepted Architecture Decision Records for Stage 1.2.
- Added the Stage 1.2 product-decision disposition and Stage 1.3 database/API design plan.

### Notes
- Stage 1.1 PRD and Stage 1.2 architecture/ADR package are approved.
- Remaining PRD product decisions are explicitly resolved or deferred in docs/architecture/decision-log.md.
- Stage 1.3 design is in progress; feature implementation has not started.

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
