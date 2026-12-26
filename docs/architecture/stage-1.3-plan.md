# SupportIQ — Stage 1.3 Plan: Database Model and API Contract Design

**Document ID:** SIQ-PLAN-001  
**Version:** 1.0.0  
**Status:** Stage 1.3 design package owner-approved and closed on 2026-12-26; Stage 2 implementation authorized; production legal/privacy/model-release gates remain  
**Stage:** 1.3  
**Architecture baseline:** SIQ-ARCH-001, approved 2026-12-25

## 1. Objective

Translate the approved modular-monolith, PostgreSQL, tenant-isolation, session-authentication and inference-boundary decisions into a reviewable conceptual domain model and API contract.

Stage 1.3 is a design stage. It produces diagrams, entity definitions, constraints, request/response contracts, security invariants and test cases. It does not create production migrations or feature endpoints.

## 2. Fixed architecture constraints

- Core business API remains a FastAPI modular monolith.
- Web client remains React + TypeScript SPA.
- PostgreSQL is the system of record; SQLAlchemy and Alembic are the planned persistence tools.
- Tenant-owned rows must be tenant-scoped and protected by application authorization, tenant-aware constraints and PostgreSQL RLS.
- Global identity is separate from tenant membership; verified normalized email/phone identifiers are globally unique.
- Browser auth uses opaque server-side sessions in Secure, HttpOnly, SameSite cookies with CSRF protection.
- ML inference remains an internal service, not directly accessible from the browser.
- Model predictions are immutable snapshots; human review/correction is stored separately.
- One-ticket inference starts bounded and synchronous, with a safe review-required fallback.
- No general-purpose message broker is introduced until a concrete durable asynchronous use case is approved.
- Cross-tenant training/model improvement is OFF by default.
- No real customer data is sent to the public prototype/demo.

## 3. Required design artifacts

### 3.1 Conceptual domain model

Define entities, relationships, ownership, lifecycle and invariants for at least:

- Global identity: User, VerifiedIdentity, credential/security state and Session.
- Tenant boundary: Tenant, TenantMembership, invitation/activation and workspace state.
- Authorization: Permission, Role, RolePermission, MembershipRole and any approved scope/override model.
- Support domain: Ticket, TicketStatus/history, Assignment, TicketComment or activity (only if in MVP scope), Attachment metadata if approved.
- ML domain: TaxonomyVersion, Intent/Urgency/Department labels, PredictionSnapshot, ModelVersion and HumanReview.
- Governance: AuditEvent, data-retention/deletion state and consent state if required.
- Platform: idempotency records or other shared operational entities only where justified.

For each entity, specify whether it is global, tenant-owned or platform-managed. Define primary keys, tenant-aware foreign keys, unique constraints, nullable/optional fields, status transitions and deletion behavior. Avoid speculative entities until the PRD requires them.

### 3.2 PostgreSQL tenant-isolation design

Specify:

- Which tables are tenant-owned and therefore require tenant_id.
- Composite primary/foreign-key or unique-index patterns that prevent cross-tenant references.
- RLS enablement/force behavior and policy shape for reads and writes.
- Transaction-local tenant context and safe connection-pool handling.
- Separate migration/owner and application runtime DB roles; runtime role must not bypass RLS.
- Explicit behavior for global identity tables that do not use a tenant key.
- Tests for cross-tenant reads, writes, joins, identifier substitution, rollback and pooled-connection reuse.

### 3.3 Authentication and authorization contracts

Carry the owner-approved OD-001/002/004/005/006/012 MVP policies into the detailed auth/tenancy contracts. Define:

- Company registration and workspace verification.
- Login workspace discovery and active-tenant selection.
- Global identity lookup, identifier normalization and verification.
- Member invitation, activation, password setup/reset and recovery.
- Membership lifecycle and suspension.
- Role presets, permission codes, Owner/Admin limits and transfer invariants.
- TOTP enrollment/challenge/recovery, encrypted factor-secret storage, hash-only recovery codes and session assurance for Owner/Admin; enterprise SSO/SAML/OIDC is deferred.
- Session creation, renewal, revocation, expiry and CSRF behavior.

### 3.4 Ticket and classification contracts

Carry the approved manual-intake and human-confirmed-assignment policies into ticket/classification contracts. Define:

- Authenticated manual single-ticket creation only; no CSV/bulk/public-email/external/customer-facing intake in the MVP.
- Ticket lifecycle and assignment state machine.
- Intent, urgency and department taxonomy with stable identifiers and versions.
- Prediction schema, model/taxonomy version fields, confidence/uncertainty representation and failure state.
- Human accept/correct/override flow and reason capture.
- Audit history and permission checks.
- Internal inference service contract and timeout/failure mapping.

### 3.5 Privacy and governance contracts

Carry the approved OD-010 governance decision and the OD-011 cross-tenant-training OFF default into data-flow and model-governance designs. Define:

- PII minimization and fields prohibited from logs.
- Ticket, attachment, prediction, review and audit retention.
- Deletion/anonymization behavior, including legal/audit exceptions.
- Export and tenant-termination handling.
- Any future model-improvement consent as a separate explicit opt-in scope.

### 3.6 API contract

Use the updated logical route inventory SIQ-API-001 v0.2.0 in [api-contract.md](api-contract.md) as the starting point. Reconcile it against SIQ-DOM-001 v0.2.0, SIQ-DB-001 v0.2.0 and SIQ-PHYS-001 v0.1.3 before freezing request/response schemas. Produce typed request/response schemas for:

- Health and service metadata.
- Registration/workspace discovery and activation.
- Login, logout, session and account security.
- Tenant/workspace and current membership context.
- Members, roles and permissions.
- Tickets, queues, assignment and ticket history.
- Classification predictions and human review.
- Taxonomy/model metadata.
- Audit events and dashboards only to the extent needed by the MVP.

For each route specify method/path, authentication requirement, permission code, tenant scope, input schema, response schema, validation/error behavior, pagination, idempotency and concurrency rules. Keep the OpenAPI contract as the source for frontend types.

### 3.7 API route inventory and review

- Review `docs/architecture/api-contract.md` for public and internal route boundaries.
- Confirm that the authenticate-first-then-select flow and pre-tenant session restrictions are consistently applied in login/session route contracts.
- Validate that every tenant-scoped route derives tenant context from the server-side session and checks the active Membership and permission.
- Define error, pagination, idempotency and concurrency behavior consistently.
- Reconcile the inference contract and failure behavior with the approved inference boundary; preserve a ticket when inference fails.
- Use the approved SIQ-TAX-001 catalogue and stable codes for taxonomy-dependent contracts; keep the exact versioned department-mapping persistence/API payload shape in detailed design. Keep OD-010 retention/deletion-dependent lifecycle contracts provisional.

### 3.8 Physical PostgreSQL schema specification

SIQ-PHYS-001 v0.1.3 was approved by the owner on 2026-12-25 as the physical schema specification baseline. SIQ-TAX-001 later resolved OD-009 catalogue values without changing the physical table/key structure. OD-010 concrete retention/deletion rules remain open, as does the physical persistence representation for the versioned department mapping. No DDL or Alembic migration is permitted without a separately authorized implementation stage.

### 3.9 Product decision proposal review

The owner approved SIQ-DP-001 v0.1.0 on 2026-12-25. OD-001/002/004/005/006/007/008/009/012 are resolved MVP policies; OD-009's actual catalogue was approved through SIQ-TAX-001 on 2026-12-26. OD-010 requires a data-class retention schedule but concrete periods/triggers and privacy/legal review remain a production-use blocker.

### 3.10 MVP role-permission matrix

Use [SIQ-RBAC-001](role-permission-matrix.md) v0.1.0 as the owner-approved MVP role-to-permission matrix. It preserves the fixed five-role model, Admin privilege boundaries, assigned-ticket Agent scope and default deny. Platform-level Owner recovery authority/evidence remains a separate design item; no implementation is authorized.

### 3.11 Ticket lifecycle and assignment state model

Use [SIQ-TICKET-001](ticket-lifecycle-and-assignment.md) v0.1.0 as the owner-approved Ticket/status/review/assignment state model. The exact history persistence representation and manual-triage event/entity representation remain physical/API detail items before DDL.

### 3.12 PostgreSQL security and integration-test plan

Use [SIQ-TEST-001](postgresql-security-test-plan.md) v0.1.0 as the owner-approved PostgreSQL integration/security test design baseline. It covers app_runtime privileges, RLS, membership bootstrap, composite FK integrity, auth/MFA, RBAC, ownership concurrency, ticket workflows, pool cleanup and safe audit/logging. Test implementation and database creation remain gated.

## 4. Stage 1.3 exit criteria

- [x] Owner-approved MVP policy decisions OD-001/002/004/005/006/007/008/012 recorded in SIQ-DEC-001 v0.2.0 and PRD v0.2.0.
- [x] OD-009 actual canonical taxonomy labels, department catalogue/mappings, unmapped handling and initial catalogue version approved in SIQ-TAX-001 v0.1.0.
- [x] SIQ-TAX-001 v0.1.0 approved; source-to-canonical mappings remain separately subject to provenance, sample-quality and licence gates.
- [x] Owner approval of OD-010 product retention schedule, clock-start events, deletion/anonymization, legal-hold, backup/export and tenant-termination policy recorded in SIQ-RET-001 v0.1.1. Applicable privacy/legal validation remains a production gate.
- [x] Conceptual ER diagram, entity dictionary and ownership boundaries approved; SIQ-DOM-001 v0.2.0 updated for owner-approved decisions.
- [x] Global and tenant-owned data boundaries are explicit.
- [x] Logical tenant-aware key, constraint and RLS design approved; SIQ-DB-001 v0.2.0 updated for owner-approved decisions.
- [x] SIQ-PHYS-001 v0.1.2 approved as the original physical schema specification baseline.
- [x] SIQ-PHYS-001 v0.1.3 reviewed and approved as the decision-aligned physical schema revision; executable DDL/migrations remain gated.
- [x] Runtime/migration DB-role model approved as a design baseline; executable grants remain gated.
- [x] Authenticate-first-then-select workspace discovery, approval-gated workspace onboarding, verified-email setup and Owner/Admin MFA direction reflected in auth/API design.
- [x] Final authentication/session/TOTP enrollment, recovery, revocation and session-assurance contracts reviewed in SIQ-IMPL-001 v0.1.0; implementation and tests authorized for Stage 2.
- [x] SIQ-RBAC-001 v0.1.0 role-permission matrix approved; fixed role grants, Admin boundaries, Agent scope and Viewer read-only behavior documented.
- [x] Platform-level Owner recovery authority, evidence, escalation and audit procedure defined in SIQ-IMPL-001 v0.1.0; no staff impersonation or recovery endpoint is permitted.
- [x] Manual single-ticket intake and model-recommendation-only/human-assignment policies reflected in domain, database and API design.
- [x] SIQ-TICKET-001 v0.1.0 ticket lifecycle/review/assignment model approved, including transition authority and assignment concurrency direction.
- [x] Manual-triage case and append-only ticket event/history persistence finalized in SIQ-IMPL-001 v0.1.0 and SIQ-PHYS-001 v0.1.4.
- [x] OD-009 taxonomy label families, stable codes, deterministic department mapping policy and physical mapping relation finalized in SIQ-TAX-001 and SIQ-PHYS-001 v0.1.4.
- [x] SIQ-API-001 v0.2.0 logical route direction updated for owner-approved MVP policies.
- [x] Request/response, validation, error, pagination, concurrency and internal-inference semantics finalized in SIQ-API-001 v0.4.0 and SIQ-IMPL-001 v0.1.0; generated OpenAPI is produced from Stage 2 route models.
- [x] Product retention/deletion and privacy governance schedule approved in SIQ-RET-001 v0.1.1. Applicable legal/privacy counsel validation remains a production-data gate, not a Stage 1.3 design-completion blocker.
- [x] SIQ-TEST-001 v0.1.0 PostgreSQL integration/security test plan approved; per-table RLS coverage and runtime-role test execution strategy documented.
- [x] Owner explicitly approved the final Stage 1.3 design package and authorized Stage 2 implementation on 2026-12-26.

**Stage 1.3 is now closed and Stage 2 is separately authorized** by the owner on 2026-12-26. Implementation proceeds on a new feature branch; production/legal/model gates remain binding.

Stage 2 implementation is authorized as recorded in SIQ-IMPL-001. This authorization excludes main-branch changes, production deployment, real customer data and production model activation.

## Stage 1.3.4 physical schema v0.1.3 approval — 2026-12-25

- Owner explicitly approved SIQ-PHYS-001 v0.1.3.
- The approved physical design replaces v0.1.2 as the current physical schema specification baseline.
- Approval remains limited to design. No DDL, migration, ORM, DB grant/role, live database change or application implementation is authorized.
- OD-009 catalogue values and OD-010 concrete retention/deletion rules remain separate sub-gates.
- Next design package: role-permission matrix, ticket lifecycle/assignment state machine and PostgreSQL security/integration-test plan.

## Stage 1.3.5–1.3.7 design approvals — 2026-12-26

- Owner explicitly approved SIQ-RBAC-001 v0.1.0, SIQ-TICKET-001 v0.1.0 and SIQ-TEST-001 v0.1.0.
- SIQ-RBAC-001 is the approved five-role authorization matrix. Viewer is read-only; `tickets.create` is denied. Platform-level Owner recovery authority/evidence remains a separate design item.
- SIQ-TICKET-001 is the approved MVP workflow model. Active Supervisor and Agent Memberships are the default eligible assignees; Owner/Admin assignment is excluded unless separately enabled. Exact manual-triage and history persistence representations remain detail work.
- SIQ-TEST-001 is the approved PostgreSQL security/integration test design. It does not create tests, a database, migrations or database grants.
- Stage 1.3 remains open for OD-010 concrete retention/deletion/privacy review, final auth/session/TOTP contracts, platform recovery authority, manual-triage/history persistence choices, versioned department-mapping persistence, final API/OpenAPI contracts and the complete design-package exit review.
- No executable DDL, Alembic migration, ORM model, API endpoint, frontend feature, DB role/grant, live database change or production deployment is authorized.


### 3.13 Canonical taxonomy catalogue proposal

SIQ-TAX-001 v0.1.0 was approved by the owner on 2026-12-26 and is recorded as approved in v0.1.1. OD-009 is resolved at product-policy/catalogue level with initial catalogue `supportiq-core-1.0.0`. Source-to-canonical dataset mappings and ML readiness remain independent gates. The versioned intent-to-department mapping's physical persistence and final API payload shape remain design-detail items before DDL.


## Stage 1.3.8 OD-009 taxonomy catalogue approval — 2026-12-26

- Owner approved all nine recommendations in SIQ-TAX-001 v0.1.0. SIQ-TAX-001 v0.1.1 records the approval and is the approved product catalogue baseline.
- OD-009 is resolved at product-policy/catalogue level. Initial effective catalogue identifier: `supportiq-core-1.0.0`.
- Updated SIQ-DEC-001 to v0.4.0, SIQ-PRD-001 to v0.3.0 and SIQ-API-001 to v0.3.0 for the approved taxonomy values and logical response semantics.
- SIQ-PHYS-001 v0.1.3 structural baseline remains approved; exact physical persistence of the versioned intent-to-department mapping remains a final design detail before DDL.
- Source-to-canonical dataset mappings, label adjudication, dataset licensing/provenance, gold evaluation, critical-urgency readiness, calibration and model release approval remain separate ML/data gates.
- No configuration activation, model training, Pydantic/OpenAPI implementation, DDL, migration or product code is authorized.

### Remaining implementation-readiness gates

1. OD-010 concrete retention/deletion schedule, legal holds, backup/export, tenant termination and applicable privacy/legal review.
2. Final authentication/session/TOTP enrollment, revocation, recovery and session-assurance contracts; platform-level Owner recovery authority/evidence/escalation/audit.
3. Manual-triage event/entity and Ticket history persistence representation; versioned department-mapping persistence decision.
4. Final Pydantic request/response schemas, validation/error semantics, examples and generated OpenAPI.
5. Complete Stage 1.3 design-package review and explicit owner acceptance, followed by a separate Stage 2 implementation authorization.



### 3.14 Data retention and privacy governance proposal

Added [SIQ-RET-001](data-retention-and-privacy-proposal.md) v0.1.0 for owner/legal review. It proposes class-specific clocks and product defaults for global identity, credentials/sessions/MFA, workspace verification, tickets, predictions/reviews, assignments, business audit, security/ICT logs, exports, backups, subprocessors and tenant termination. It distinguishes existing CERT-In 180-day ICT logging from the forthcoming DPDP Rule 6(1)(e) one-year retention for relevant security logs/personal data (scheduled to commence 2027-05-13), and does not treat the DPDP Third Schedule's limited three-year categories or Rule 8(3)'s Seventh-Schedule purposes as universal SaaS rules. OD-010 remains partially resolved until explicit owner approval and applicable privacy/legal review.


## Stage 1.3.9 OD-010 retention/privacy proposal — 2026-12-26

- Added `docs/architecture/data-retention-and-privacy-proposal.md` (SIQ-RET-001 v0.1.0) for owner and legal review.
- The schedule separates product defaults from legal obligations and distinguishes controller/fiduciary responsibilities from processor/subprocessor instructions.
- India-first legal baseline checked on 2026-12-26: CERT-In 180-day rolling ICT log requirement; DPDP Act Sections 7–10 and DPDP Rules 5–16 scheduled to commence 2027-05-13; Rule 6(1)(e) one-year retention is scoped to relevant security logs/personal data for access detection/investigation/remediation, not all application or ticket data. Rule 8(3)'s Seventh-Schedule purpose restriction and the Third Schedule's limited platform classes are explicitly qualified.
- The proposal's 24-month ticket/business-audit, 30-day identity/offboarding, 35-day backup, seven-day export and 30-day termination windows are product recommendations only and require owner/customer/legal review.
- OD-010 remains partially resolved. No production data, deletion worker, retention schema, DDL, migration or API implementation is authorized.


## Stage 1.3.10 OD-010 retention schedule owner approval — 2026-12-26

- Owner approved SIQ-RET-001 v0.1.1 as the SupportIQ product retention schedule, covering data-class periods and clock starts, deletion/anonymization, legal holds, backups/exports, subprocessors and tenant termination.
- OD-010 is owner-approved at product-policy level. Applicable privacy/legal validation remains required before production data processing; this approval is not a legal opinion and does not authorize implementation.
- No real customer data, retention worker, retention schema, DDL, migration or API implementation is authorized. Stage 1.3 remains open for the remaining design gates and final acceptance.
\n\n## Stage 1.3 final design closure and Stage 2 authorization — 2026-12-26\n\n- Owner approved SIQ-IMPL-001 v0.1.0, closing final auth/session/TOTP/recovery design, platform Owner recovery procedure, Ticket history/manual triage representation, versioned department-mapping persistence and API schema semantics.\n- SIQ-PHYS-001 v0.1.4 and SIQ-API-001 v0.4.0 record the final detail baselines. SIQ-RET-001 v0.1.1 remains subject to applicable privacy/legal counsel validation before real customer data.\n- Stage 1.3 is closed. Stage 2 implementation is explicitly authorized on a separate feature branch. main remains unchanged.\n- Production customer data, production model activation and production deployment remain gated by the requirements in SIQ-IMPL-001.\n