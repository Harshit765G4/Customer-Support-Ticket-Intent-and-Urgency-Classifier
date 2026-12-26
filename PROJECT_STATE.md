# SupportIQ — Project State

**Current stage:** Stage 2.2.1 — Identity setup and base session flows (code checkpoint CI-verified)
**Status:** Stage 1.3 closed; Stage 2.1 foundation verified; Stage 2.2.1 authentication/workspace-context implementation code checkpoint verified by CI run #239. TOTP, full RBAC, ticket workflow, frontend and production readiness remain incomplete.
**Project owner:** Harshit Garg
**Canonical repository:** https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier

## Current baseline

- Default branch: `main`
- Audited `main` commit: `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`
- Prototype preservation tag: `prototype-final` (already exists locally and remotely; annotated tag resolves to the audited main commit)
- Rebuild branch: `rebuild/stage0-audit-2026-12-24`
- Stage 0 release tag: `v0.1.0` (annotated; tag object `07d93404c415c7974ad71469d8e1b43b8b4cb16e`; target commit `063f283fcef5601577bd5129ec23c27085add6ba`).
- Active development branch: `stage2/implementation-2026-12-26` (main remains unchanged).
- Previous local working branch at audit time: `stage1/label-guidelines-2026-12-24`
- Previous local working tree: clean
- Owner verified the local Stage 1.2 branch synchronized with origin/stage1/product-architecture-2026-12-24 at 6d17e9c with a clean working tree before the architecture-approval commits.

## Verified environment

- Windows 10
- Python 3.11.9 in the active virtual environment; repository/CI baseline is Python 3.11.11
- PyTorch 2.14.1+cu126
- CUDA available; CUDA runtime reported by PyTorch: 12.6
- NVIDIA GeForce GTX 1650, 4 GB VRAM
- Node.js 22.17.1; npm 10.9.2
- Docker 29.8.2; Docker Compose 5.6.0
- C: drive free space: approximately 101.5 GB

## Repository audit findings

- Existing repository is a public, non-empty prototype with Python data/ML/serving code, a React + Vite frontend, tests, documentation and GitHub Actions CI.
- Latest observed remote CI run on audited `main`: 154 Python tests passed; frontend production build passed.
- These are GitHub Actions results, not a local Windows test run.
- Existing CI reported a Starlette/httpx deprecation warning and GitHub's Node.js 20 action-runtime deprecation warning.
- The deployed frontend currently uses a public Hugging Face Gradio Space. It is not an authenticated multi-tenant application; use synthetic/non-sensitive tickets only.
- FastAPI exists as a separate local-serving path.
- Current frontend is JSX/CSS, not the requested TypeScript/Tailwind application.
- PostgreSQL, SQLAlchemy/Alembic migrations, SaaS authentication, tenant isolation, RBAC and Docker Compose are not yet present in the audited main tree.
- Main branch protection was not enabled at the time of the remote audit.
- Root `PROJECT_STATE.md`, root `CHANGELOG.md`, pre-commit configuration, Dockerfile, Compose file and Alembic configuration were absent from audited main.

## Data and artifact findings

- Local `artifacts/` contains TWCS data, annotation/adjudication workbooks, Banking77 mapping review exports, audit files and a TF-IDF joblib artifact.
- `git ls-files artifacts` returned no tracked paths in the local checkout.
- `artifacts/twcs.csv` is ignored by the repository's `.gitignore`.
- Keep all source datasets, annotation records, local model weights, generated predictions and credentials out of Git.
- TWCS is recorded by the project as CC BY-NC-SA 4.0; no commercial reuse clearance has been established.
- Banking77 is recorded as CC BY 4.0, but its mapping to the SupportIQ taxonomy remains provisional and it has no urgency labels.
- Existing TWCS annotations and model validation examples are not a frozen, independently adjudicated gold test set.
- Critical urgency has no training examples in the documented V3 experiment.

## Decisions recorded

1. Preserve the existing prototype and all history; do not reset or rewrite shared history.
2. Keep `prototype-final`; do not recreate or overwrite the already existing tag.
3. Base the rebuild branch on audited remote `main`, not the stale local Stage 1 checkout.
4. Treat all existing data/model artifacts as reference material until their provenance, licence and quality are re-approved.
5. Do not use the public prototype deployment for real customer data.
6. Stage 0 is approved and closed as `v0.1.0`; begin Stage 1 as a separate, gated milestone.

## Stage 0 acceptance checklist

- [x] Repository, Git history and prototype preservation audit completed.
- [x] Local Python test suite: 154 passed.
- [x] Local frontend dependency install and production build passed.
- [x] Pre-commit configuration and applicable hooks passed.
- [x] Three detect-secrets findings reviewed and recorded in `.secrets.baseline`.
- [x] Repository-wide secret-scanning CI job added and passed.
- [x] All three GitHub Actions jobs passed on the Stage 0 release target.
- [x] `main` branch protection enabled; owner confirmed required pull-request and CI settings and restrictions on force pushes/deletion.
- [x] Existing `prototype-final` annotated tag preserved and verified.
- [x] Stage 0 explicitly approved by the owner.
- [x] Annotated `v0.1.0` created and pushed.

## Current Stage 1 status

- [x] Stage 1.1 PRD reviewed and approved by the owner on 2026-12-25.
- [x] Stage 1.2 system architecture and ADR-0001 through ADR-0008 approved by the owner on 2026-12-25.
- [ ] Stage 1.3 database model, tenant isolation design, and API contracts reviewed and approved.
- [ ] Implementation plan and test strategy approved.

## Next action

Continue Stage 1.3 design using docs/architecture/stage-1.3-plan.md and docs/architecture/decision-log.md. Resolve the explicitly deferred PRD decisions before freezing the affected database/API contracts. Do not create production migrations, feature endpoints or frontend product behavior until the Stage 1.3 design package is approved.

## Stage 0 validation update — 2026-12-24

**Validation evidence commit:** `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982` (followed by a governance-closeout documentation update)

### Completed verification

- Local Python test suite: 154 passed in 18.53 seconds.
- Local frontend: `npm ci` and `npm run build` completed successfully.
- Pre-commit configuration validation passed.
- Repository-wide detect-secrets scan passed using `.secrets.baseline`.
- Three reviewed findings were classified as false positives:
  - `configs/banking77_mapping.json`
  - `docs/RENDER_DEPLOYMENT.md`
  - `reports/twcs_self_relabel_blind_v2.manifest.json`
- GitHub Actions run #51 completed successfully on commit `510694d`:
  - Python tests (3.11): 154 passed, one deprecation warning.
  - Frontend production build: passed.
  - Repository security checks: passed.
- GitHub Actions run #52 completed successfully on the final documentation commit `cdf8fcf`; all three jobs passed.

### Ruff legacy baseline

A full repository Ruff check reported 107 existing findings. The Windows formatter also encountered a source-range error. Do not mass-apply Ruff fixes or formatting to legacy files. Continue enforcing checks on changed Python files and address existing findings incrementally.

### Stage 0 exit-gate outcome

All Stage 0 exit gates were completed and the owner approved the stage. The annotated `v0.1.0` tag was created and pushed.

GitHub Actions run #51: https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51563135615

GitHub Actions run #52 (all three jobs passed): https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51564102227

The rebuild branch remains separate from `main`. No existing prototype history or tag has been rewritten.

## Stage 0 governance closeout — 2026-12-24

- GitHub branch metadata for `main` reports `protected: true`.
- The owner confirmed the classic protection rule was configured to require pull requests and the three CI checks (`Python tests (3.11)`, `Frontend production build`, and `Repository security checks`), with force pushes and deletion disabled.
- The connected integration cannot read detailed classic protection settings (HTTP 403); the boolean protection flag and owner confirmation are the available evidence.
- The remote `prototype-final` annotated tag and local `git cat-file` output both resolve to `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.
- Validation documentation commit: `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982`; run #52 passed all three jobs. A subsequent documentation commit records this governance closeout.
- Stage 0 is ready for owner acceptance. The annotated `v0.1.0` release tag has not been created.


## Stage 0 release record — 2026-12-24

- **Release:** `v0.1.0`
- **Tag type:** Annotated Git tag
- **Tag object SHA:** `07d93404c415c7974ad71469d8e1b43b8b4cb16e`
- **Tagged commit:** `063f283fcef5601577bd5129ec23c27085add6ba`
- **Tag message:** SupportIQ Stage 0: repository audit and development foundation
- **Remote ref:** `refs/tags/v0.1.0`
- **Owner approval:** Explicitly granted.
- **CI evidence:** Run #54 passed Python tests, frontend production build, and repository security checks on the tagged commit.
- **Prototype preservation:** `prototype-final` remains unchanged and resolves to `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.
- **Main branch:** Remains unchanged at the audited baseline; branch protection is enabled.
- **GitHub Release page:** Not created; this closeout publishes the annotated Git tag only.

Stage 0 is closed. Stage 1 is the next milestone and has not started.


## Stage 1.1 approval record — 2026-12-25

The owner approved `docs/product/PRD.md` (SIQ-PRD-001, version 0.1.0) as the product baseline. The PRD status has been updated accordingly.

This approval does not close the twelve open decisions in Section 14. Those remain visible for Stage 1.2 review and must be resolved or explicitly deferred before the database/API contract is frozen.

## Stage 1.2 design package — 2026-12-25

- Created a proposed system architecture and eight draft Architecture Decision Records under `docs/architecture/`.
- ADRs are proposals for review, not accepted decisions.
- No application feature code, database schema, migrations, or deployment infrastructure has been implemented.


## Stage 1.2 architecture approval — 2026-12-25

- Owner approved SIQ-ARCH-001 and all eight architecture ADRs.
- Architecture decision status and approval records are captured in the eight ADR files.
- docs/architecture/decision-log.md records which PRD decisions were resolved and which are explicitly deferred to Stage 1.3.
- Stage 1.2 acceptance checklist is complete.
- GitHub Actions run #60 passed all three jobs on the pre-approval architecture commit 6d17e9c.
- Approval authorizes Stage 1.3 design only; no feature code, database migrations, final API contracts or production deployment are approved.

## Stage 1.3 — Database Model and API Contract Design

- Stage status: In progress (design only).
- Scope: conceptual domain model, identity/membership/auth contracts, tenant-aware PostgreSQL/RLS design, ticket and prediction lifecycle, privacy decisions, and API request/response contracts.
- Plan: docs/architecture/stage-1.3-plan.md.
- Decision register: docs/architecture/decision-log.md.
- Exit gate: explicit owner approval of the Stage 1.3 design package before any implementation stage begins.


## Stage 1.3.1 conceptual domain model — 2026-12-25

- Drafted docs/architecture/domain-model.md (SIQ-DOM-001).
- Defines global identity/security, tenant workspace, ticket/support, classification/review, platform catalog and audit ownership domains.
- Defines conceptual relationships and cross-tenant invariants without freezing physical table definitions.
- Explicitly carries OD-001, OD-002, OD-004 through OD-010 and OD-012 as unresolved modeling inputs; OD-003 and OD-011 remain resolved per SIQ-DEC-001.
- Status: Draft for owner review. No schema, DDL, migrations, ORM models or API endpoints created.
- Next: owner review of the conceptual model, then PostgreSQL logical schema/RLS design.


## Stage 1.3.2 PostgreSQL logical design — 2026-12-25

- Drafted docs/architecture/postgresql-logical-design.md (SIQ-DB-001).
- Covers logical table catalogue, global/tenant/platform ownership, composite tenant-aware key conventions, session-to-membership integrity, RLS policy shape, transaction-local context, DB role separation and DB security test matrix.
- Explicitly documents that custom-setting RLS does not protect against arbitrary SQL execution as the application runtime role; it is a defense-in-depth control for accidental query-scope errors.
- This is a provisional design derived from draft SIQ-DOM-001. The conceptual model and logical schema remain awaiting owner review.
- No SQL DDL, Alembic migration, SQLAlchemy model, database role or API endpoint was created.


## Stage 1.3.3 API route inventory — 2026-12-25

- Drafted docs/architecture/api-contract.md (SIQ-API-001).
- Status: Draft for owner review; route inventory and logical contract conventions only.
- Includes global authentication, workspace discovery alternatives, members/RBAC, tickets, human review, assignment, taxonomy, audit, reporting and internal inference service route families.
- Explicitly preserves deferred decisions (including OD-002 login discovery) and does not freeze affected routes or request/response schemas.
- No OpenAPI implementation, Pydantic schemas, API endpoint code, database models or migrations have been created.
- Next action: owner review SIQ-DOM-001, SIQ-DB-001 and SIQ-API-001 as a connected design package; resolve decision-dependent areas before final contract approval.


## Stage 1.3 design approvals — 2026-12-25

- Owner approved SIQ-DOM-001 as the conceptual domain baseline.
- Owner approved SIQ-DB-001 as the logical PostgreSQL baseline, including the one-active-preset-role-per-membership MVP simplification.
- Owner approved SIQ-API-001 as the logical API route-inventory baseline and common contract conventions.
- Decision-dependent route behavior and schema details remain deferred as captured in SIQ-DEC-001; final Stage 1.3 API/schema package is not yet approved.
- Drafted SIQ-PHYS-001 at docs/architecture/physical-schema-spec.md. It describes proposed physical PostgreSQL types, columns, keys, constraints, indexes, RLS and role boundaries without executable SQL.
- No DDL, Alembic migrations, SQLAlchemy models, live DB changes, Pydantic endpoint schemas, or application features have been created.
- Next action: resolve product decisions that block physical schema/API freeze; owner-review SIQ-PHYS-001; then produce final OpenAPI schemas and executable DDL only after a separate explicit approval.


## Stage 1.3.4 physical schema integrity review — 2026-12-25

- Revised `docs/architecture/physical-schema-spec.md` (SIQ-PHYS-001) from draft version 0.1.0 to draft version 0.1.1.
- Corrected HumanReview taxonomy-version continuity: `human_reviews.taxonomy_version_id` now binds to the same PredictionSnapshot taxonomy version, and the review exposes the matching composite candidate key for `human_review_labels`.
- Corrected the PredictionSnapshot candidate-key ordering used by the HumanReview-to-PredictionSnapshot composite foreign key.
- Added same-User AuthSession rotation integrity and explicit restrictive references from platform security events to their User and Session.
- Documented a pre-tenant membership-discovery SELECT policy limited to the authenticated User's own Membership rows. The policy does not bypass RLS; its application-supplied identity context retains the documented SQL-injection limitation.
- The specification remains **Draft for owner review**. No executable DDL, Alembic migration, SQLAlchemy model, database role, live database change or application feature was created.
- Baseline verification: GitHub Actions run #92 completed successfully on commit `85833f19228b1af15f4263ddc6c20271de1a6134` (Python tests, frontend build and repository security checks). The documentation revision requires its own CI run.
- Next: review SIQ-PHYS-001 version 0.1.1, then resolve or explicitly exclude remaining PRD decision dependencies before the physical schema/API freeze.

## Stage 1.3.4 physical schema second-pass review — 2026-12-25

- Advanced SIQ-PHYS-001 to draft version 0.1.2 after a second referential-integrity and concurrency review.
- Made a direct Tenant-root foreign key mandatory for every tenant-owned table, in addition to composite tenant-aware child references.
- Added the missing TaxonomyLabel-to-TaxonomyVersion foreign key.
- Enforced at most one PredictionSnapshot per ClassificationAttempt and documented that successful predictions require intent and urgency labels; child-row existence must be enforced transactionally or by a reviewed deferred constraint mechanism.
- Tightened the last-active-Owner invariant: all operations capable of removing/demoting/transferring an Owner must serialize on the Tenant root row and re-check the invariant under the lock.
- SIQ-PHYS-001 remains draft and unapproved; implementation remains blocked pending explicit owner approval and resolution/exclusion of decision-dependent fields.

## Stage 1.3.4 physical schema specification approval — 2026-12-25

- Owner approved SIQ-PHYS-001 version 0.1.2 as the physical PostgreSQL schema specification baseline.
- Approval covers the proposed physical types, tables, tenant-root and tenant-aware keys, constraints, indexes, RLS scope, runtime/migration role boundaries and concurrency invariants.
- Decision-dependent fields/tables/indexes remain conditional. OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008, OD-009, OD-010 and OD-012 remain open unless separately resolved or explicitly excluded.
- The Stage 1.3 plan now records physical-specification approval and review of the runtime/migration DB-role model.
- This is design approval only. No executable DDL, Alembic migration, SQLAlchemy model, database role/grant, live DB change or feature endpoint is authorized.
- Latest baseline CI run #95 on commit `c906660f10b5803a3401ae8cfa1c495a4026802f` passed all three jobs: Python tests (3.11), frontend production build and repository security checks.
- Next: review the Stage 1.3 product-decision proposals, then finalize decision-dependent API contracts and security/integration tests.

## Stage 1.3 product-decision proposal package — 2026-12-25

- Added `docs/architecture/stage-1.3-decision-proposals.md` (SIQ-DP-001, v0.1.0) with recommendations for OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008, OD-009, OD-010 and OD-012.
- The recommendations are not approvals. No decision-log status was changed by creating the proposal package.
- OD-009 still needs the owner-approved canonical taxonomy catalogue. OD-010 still needs concrete retention/deletion periods and applicable privacy/legal review before production use.
- Next: owner review of SIQ-DP-001; record only explicitly approved decisions and propagate them to the PRD, decision log, API contract and affected schema sections.

## Stage 1.3 product-decision approval — 2026-12-25

- Owner replied “All Approved” to SIQ-DP-001 version 0.1.0 and synchronized the local branch through commit `18856bb`.
- Recorded OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008 and OD-012 as resolved MVP decisions.
- Recorded OD-009 as partially resolved: centrally managed versioned taxonomy, no tenant overrides, separate intent/urgency/department families and required intent/urgency outputs are approved; actual label values and department mappings remain to be reviewed.
- Recorded OD-010 as partially resolved: a data-class retention/deletion schedule is mandatory before production; exact durations/triggers and applicable privacy/legal review remain a production-use blocker.
- OD-003 remains resolved by ADR-0007; OD-011 remains resolved with cross-tenant model-improvement training OFF by default.
- Updated PRD and decision log to reflect the approved product direction. Dependent domain/database/API design updates are in progress; a new physical schema revision will be a draft until separately reviewed.
- No DDL, Alembic migration, SQLAlchemy model, database change, application endpoint, frontend feature or production deployment is authorized.

## Stage 1.3 approved MVP decisions and design propagation — 2026-12-25

- Owner approved all recommendations in SIQ-DP-001 v0.1.0 (“All Approved”). SIQ-DEC-001 and SIQ-PRD-001 are updated to v0.2.0.
- OD-001/002/004/005/006/007/008/012 are resolved MVP policies; OD-003 is resolved by ADR-0007; OD-011 remains cross-tenant model-improvement training OFF by default.
- OD-009 taxonomy policy/structure is approved (central, versioned, no tenant overrides; separate intent/urgency/department families; intent+urgency required and department may be absent). Actual canonical labels, department mappings and effective catalogue version remain a separate approval gate.
- OD-010 retention-governance approach is approved (data-class retention schedule required before production); concrete periods/triggers, deletion/anonymization, legal-hold, backup/export and privacy/legal review remain a production-use blocker.
- Updated SIQ-DOM-001 v0.2.0 and SIQ-DB-001 v0.2.0 for the approved onboarding, workspace-selection, role, invitation, manual-intake, assignment, taxonomy and retention policies.
- Updated SIQ-API-001 v0.2.0 with logical registration, global login/workspace selection, MFA, verified-email setup, role/ownership, ticket and assignment route direction. Final Pydantic schemas and OpenAPI remain gated.
- Updated SIQ-ARCH-001 and ADR-0005/ADR-0007 to reflect the approved authentication, setup-link and MFA direction.
- SIQ-PHYS-001 v0.1.2 remains the approved physical-schema baseline. SIQ-PHYS-001 v0.1.3 is a new draft revision for owner review; it adds workspace-registration, password-reset, TOTP, recovery-code and related schema proposals. The duplicate workspace-registration section was removed; recovery-code ownership and TOTP replay protections were tightened.
- SIQ-PLAN-001 updated to v0.2.0. CI for the latest document batch is required and will be reported separately.
- No executable DDL, Alembic migration, SQLAlchemy model, database role/grant, live database change, API endpoint, frontend feature, deployment or production customer-data processing is authorized.

## Stage 1.3.4 physical schema v0.1.3 approval — 2026-12-25

- Owner explicitly approved SIQ-PHYS-001 v0.1.3 as the current physical PostgreSQL schema specification baseline.
- The approval supersedes v0.1.2 and covers the physical design for approval-gated workspace registration, authenticate-first workspace discovery, verified-email invitations/setup, password reset, TOTP MFA/recovery, multi-Owner invariants, manual ticket intake, human-confirmed assignment, tenant-aware keys, RLS and database-role boundaries.
- Corrected one Markdown line-break rendering defect in the initial-owner verified-identity field row; no semantic change to the approved design.
- OD-009 actual taxonomy labels/department mappings and OD-010 concrete retention/deletion schedule/privacy review remain open.
- No executable DDL, Alembic migration, SQLAlchemy model, database role/grant, live DB change, API endpoint, frontend feature or production deployment is authorized.
- Next: role-permission matrix, ticket lifecycle/assignment state machine and PostgreSQL security/integration-test design.

## Stage 1.3.5–1.3.7 design drafts — 2026-12-25

- Added `docs/architecture/role-permission-matrix.md` (SIQ-RBAC-001 v0.1.0), a recommended matrix for Owner/Admin/Supervisor/Agent/Viewer. It is a draft, not an approved grant set.
- Added `docs/architecture/ticket-lifecycle-and-assignment.md` (SIQ-TICKET-001 v0.1.0), proposing Ticket status transitions, classification/review separation, manual triage behavior and assignment history/concurrency rules.
- Added `docs/architecture/postgresql-security-test-plan.md` (SIQ-TEST-001 v0.1.0), covering runtime DB privileges, RLS/tenant isolation, membership bootstrap, FKs, auth/MFA, RBAC, ownership races, ticket workflows, connection-pool cleanup and safe audit/logging.
- Updated SIQ-PLAN-001 to v0.4.0 and linked all three review artifacts. The related exit criteria remain unchecked until owner approval.
- These three files are design/test proposals only. No authorization code, API endpoints, executable test suite, DDL, migrations or database changes have been created.

## Stage 1.3.5–1.3.7 design approvals — 2026-12-26

- Owner explicitly approved SIQ-RBAC-001 v0.1.0, SIQ-TICKET-001 v0.1.0 and SIQ-TEST-001 v0.1.0 on 2026-12-26.
- SIQ-RBAC-001: approved five-role permission matrix. Viewer is read-only and `tickets.create` is denied. Platform-level Owner recovery authority/evidence remains a separate design task.
- SIQ-TICKET-001: approved ticket status, review and assignment lifecycle design. Active Supervisor/Agent Memberships are the default assignee pool; Owner/Admin require a later explicit policy change to become assignable. Exact manual-triage and history persistence representation remains to be selected before DDL.
- SIQ-TEST-001: approved PostgreSQL security/integration test design. Implementation and DB creation remain gated.
- The local owner-reported fast-forward pull advanced from `25f7491` to `9447d35`; `git status --short` was empty.
- GitHub Actions run #51771039027 passed Python tests (3.11), frontend production build and repository security checks on `9447d359c67b7b6d23bd242539b38c3649744581`.
- Stage 1.3 remains open for OD-009 catalogue values/mappings, OD-010 concrete retention/deletion/privacy review, final authentication/session/TOTP contracts, platform Owner recovery authority, ticket event/history persistence choices, final API/OpenAPI contracts and final stage acceptance.
- No executable DDL, Alembic migration, SQLAlchemy model, API endpoint, frontend feature, database role/grant, live database change or production deployment is authorized.


## Stage 1.3.8 — OD-009 taxonomy proposal — 2026-12-26

- Added `docs/architecture/taxonomy-catalogue-proposal.md` (SIQ-TAX-001 v0.1.0) for owner review.
- Reconciled the PRD four-intent/four-urgency baseline with current `configs/labels.yaml` and `configs/labels.json`; identified urgency ordinal mismatch, secondary-intent annotation ambiguity and the candidate four-department mapping.
- Reviewed source-mapping limitations: candidate Banking77/Bitext mappings are not approved gold labels; the source registry records no native urgency for Bitext, Banking77 or TWCS; security-sensitive Banking77 labels are currently excluded/unmapped in the candidate mapping.
- Recommended retaining the four-intent/four-urgency MVP, using business urgency ordinals 1–4, deriving department deterministically from intent, and keeping unsupported/security-sensitive cases unmapped/needs-review rather than defaulting to General.
- Updated SIQ-PLAN-001 to v0.6.0 and SIQ-DEC-001 to v0.3.0. OD-009 remains partially resolved pending explicit owner approval. No label config/source mapping/model/API/schema was modified.
- No DDL, migration, API implementation, model training, frontend feature or production data processing is authorized.


## Stage 1.3.8 OD-009 taxonomy catalogue approval — 2026-12-26

- Owner explicitly approved all nine recommendations in SIQ-TAX-001 v0.1.0. SIQ-TAX-001 v0.1.1 records approval; OD-009 is resolved at product-policy/catalogue level.
- Approved initial catalogue version: `supportiq-core-1.0.0`.
- Approved intent codes: `billing`, `technical`, `complaint`, `general`.
- Approved urgency codes: `low`, `medium`, `high`, `critical`, business ordinal 1–4.
- Approved departments: `billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`.
- Approved deterministic intent-to-department routing, nullable department for unmapped cases, security-sensitive exclusions/manual triage, exactly one primary intent/urgency for success and no unknown-to-General fallback.
- Propagated the approved taxonomy into SIQ-DEC-001 v0.4.0, SIQ-PRD-001 v0.3.0, SIQ-API-001 v0.3.0, SIQ-PHYS-001 v0.1.3 notes and SIQ-PLAN-001 v0.7.0.
- Physical mapping-persistence representation and final Pydantic/OpenAPI fields remain design work. Source-label mappings, dataset licence/provenance, adjudicated gold data and model release readiness remain separate.
- Stage 1.3 remains open for OD-010, final auth/TOTP/recovery contracts, platform Owner recovery authority, manual-triage/history persistence, versioned mapping persistence, final OpenAPI and formal stage acceptance.
- No source mapping or training config was activated; no model training, API implementation, DDL, migration, frontend feature or production data processing was authorized.


## Stage 1.3.9 OD-010 retention and privacy proposal — 2026-12-26

- Added `docs/architecture/data-retention-and-privacy-proposal.md` (SIQ-RET-001 v0.1.0) for owner/legal review.
- Proposed data-class schedule covers global identity, membership, credentials/session/MFA, workspace verification, ticket content, classification/predictions/reviews, assignment/status history, business audit, platform security/access logs, general ICT logs, incident evidence, exports, backups, subprocessors and tenant termination.
- India legal baseline verified 2026-12-26 using the DPDP Act, DPDP Rules 2025/commencement notification, CERT-In Directions and CERT-In FAQ. Core DPDP Section 8 and Rules 6/8 provisions are scheduled for 2027-05-13; do not represent these future rules as already in force. CERT-In's 180-day ICT log requirement is separate. The proposal explicitly qualifies the DPDP Rule 8(3) Seventh-Schedule scope and Third Schedule limited platform categories.
- Product defaults (24-month ticket/business-audit, 30-day identity closure, 35-day backup, seven-day export and tenant-termination windows) are proposals, not statutory periods.
- OD-010 remains partially resolved pending owner review and Indian privacy counsel validation. No real customer data or retention/deletion implementation is authorized.


## Stage 1.3.10 OD-010 retention schedule owner approval — 2026-12-26

- Owner approved `docs/architecture/data-retention-and-privacy-proposal.md` as SIQ-RET-001 v0.1.1, including class-specific clocks, deletion/anonymization, legal holds, backup/export/termination handling and the India-first product-policy baseline.
- OD-010 is owner-approved at product-policy level; applicable Indian privacy/legal validation and customer/sector-specific review remain required before production data processing. No real customer data or retention/deletion implementation is authorized.
\n\n## Stage 1.3 final closure and Stage 2 implementation authorization — 2026-12-26\n\n- Added SIQ-IMPL-001 v0.1.0 and completed the final design decisions in one pass.\n- Owner approved final session/authentication/MFA contracts, platform Owner recovery runbook design, ticket event/history and manual-triage persistence, versioned department mapping and final API schema semantics.\n- Updated SIQ-PHYS-001 to v0.1.4 and SIQ-API-001 to v0.4.0. SIQ-RET-001 v0.1.1 is approved as product policy; legal/privacy validation remains a production gate.\n- Stage 1.3 is closed. Stage 2 implementation is authorized on a new feature branch. main is unchanged.\n- Production data remains blocked pending applicable legal/privacy review and customer DPA. The existing experimental ML checkpoint remains blocked pending rights, gold-data, all-class urgency, calibration and model-release gates.\n

## Stage 2.1 implementation checkpoint — 2026-12-26

- Started Stage 2 on `stage2/implementation-2026-12-26`, based on the closed Stage 1.3 design branch. `main` remains unchanged.
- Added a separate SaaS FastAPI entrypoint at `src/supportiq/api/app.py`; the legacy experimental classifier API remains isolated under `src/api/`.
- Added validated SupportIQ settings, production CORS restrictions, Argon2id password primitives, opaque-token hashing, PostgreSQL engine/session helpers and transaction-local user/tenant context.
- Added initial SQLAlchemy identity, verified identity, credentials, Tenant, Membership and server-side session models with composite same-User/session constraints.
- Added first Alembic migration with Tenant/Membership RLS policies, an app_runtime NOLOGIN capability role, PostgreSQL 16 integration CI, tenant-isolation tests, local Docker Compose DB and setup runbook.
- CI run #221 passed all four jobs on commit `60f3603106978c5be0484f267ba0e60e605a4687`: Python 176 passed/4 expected skips, frontend production build passed, repository security scan passed, PostgreSQL 16 migration/RLS integration passed.
- Stage 2.1 foundation is complete. Login/session flows, CSRF enforcement, MFA, registration, RBAC, tickets, triage, reviews, assignments and frontend SaaS screens remain upcoming implementation slices.
- No real customer data, production model activation or production deployment is authorized; SIQ-RET-001 legal/privacy validation and ML dataset/model release gates remain binding.


## Stage 2.2.1 identity and base session implementation — 2026-12-26

- User verified local PostgreSQL 16 health, applied migration revision 20261226_0001 and verified app_runtime/supportiq_app privilege separation.
- User verified SaaS API live and readiness endpoints and confirmed the approved taxonomy metadata, with production inference disabled, human review required and automatic assignment disabled.
- Implemented in the Stage 2 branch and verified by CI run #239 for code commit `faa9c4cbd919589abb892bc304912ade9a7d6741`: operator-only initial workspace/Owner provisioning, single-use hash-only setup proofs, email identity activation, Argon2id credential creation, generic login failures, HMAC-keyed login rate limits, opaque server-side sessions, idle/absolute expiry, explicit session rotation, CSRF bootstrap/enforcement, workspace discovery/selection for non-privileged roles, operator-issued password reset and session revocation. Python suite: 182 passed/11 skipped; PostgreSQL integration: 11 passed; frontend build and repository secret scan passed.
- Owner/Admin workspace selection intentionally fails closed until TOTP MFA is implemented. Member invitations, automated email delivery, approval queue/audit integration, full RBAC, ticket workflow, frontend and production governance remain open.
- Setup and password-reset proofs are printed once by the operator CLI for secure out-of-band delivery; there is no email provider integration. Never store or share raw proof values in Git, chat or logs.
- Production customer data/model deployment remain blocked by applicable privacy/legal, data rights, gold evaluation, operational and security gates.
