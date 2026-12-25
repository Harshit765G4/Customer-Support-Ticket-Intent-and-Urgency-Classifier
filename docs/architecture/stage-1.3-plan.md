# SupportIQ — Stage 1.3 Plan: Database Model and API Contract Design

**Document ID:** SIQ-PLAN-001  
**Version:** 0.1.0  
**Status:** Design plan — owner-approved stage scope  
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

Resolve OD-001, OD-002, OD-004, OD-005, OD-006 and OD-012 before freezing auth/tenancy contracts. Define:

- Company registration and workspace verification.
- Login workspace discovery and active-tenant selection.
- Global identity lookup, identifier normalization and verification.
- Member invitation, activation, password setup/reset and recovery.
- Membership lifecycle and suspension.
- Role presets, permission codes, Owner/Admin limits and transfer invariants.
- Whether MFA/SSO is in the first implementation scope.
- Session creation, renewal, revocation, expiry and CSRF behavior.

### 3.4 Ticket and classification contracts

Resolve OD-007, OD-008 and OD-009 before freezing ticket APIs. Define:

- Single-ticket intake and any approved import/API intake.
- Ticket lifecycle and assignment state machine.
- Intent, urgency and department taxonomy with stable identifiers and versions.
- Prediction schema, model/taxonomy version fields, confidence/uncertainty representation and failure state.
- Human accept/correct/override flow and reason capture.
- Audit history and permission checks.
- Internal inference service contract and timeout/failure mapping.

### 3.5 Privacy and governance contracts

Resolve OD-010. Carry the accepted OD-011 MVP default (cross-tenant training OFF) into data-flow and model-governance designs. Define:

- PII minimization and fields prohibited from logs.
- Ticket, attachment, prediction, review and audit retention.
- Deletion/anonymization behavior, including legal/audit exceptions.
- Export and tenant-termination handling.
- Any future model-improvement consent as a separate explicit opt-in scope.

### 3.6 API contract

Use the draft route inventory in [SIQ-API-001](api-contract.md) as the starting point. Reconcile it against the reviewed conceptual model, logical PostgreSQL model and resolved PRD decisions before freezing request/response schemas. Produce typed request/response schemas for:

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

### 3.8 Physical PostgreSQL schema specification

SIQ-PHYS-001 version 0.1.2 is approved as the physical schema specification baseline. It defines proposed column types, keys, constraints, indexes, RLS scope and runtime/migration privileges. Decision-dependent fields, tables and indexes remain conditional. Do not generate DDL or Alembic migrations until the relevant product-decision blockers are resolved or explicitly excluded and a separate implementation stage is authorized.

### 3.7 API route inventory and review

- Review `docs/architecture/api-contract.md` for public and internal route boundaries.
- Resolve workspace discovery (OD-002) before finalizing login/session route contracts.
- Validate that every tenant-scoped route derives tenant context from the server-side session and checks the active Membership and permission.
- Define error, pagination, idempotency and concurrency behavior consistently.
- Reconcile the inference contract and failure behavior with the approved inference boundary; preserve a ticket when inference fails.
- Keep route and schema decisions affected by deferred PRD items explicitly provisional.

### 3.9 Product decision proposal review

The owner approved SIQ-DP-001 version 0.1.0 on 2026-12-25. OD-001/002/004/005/006/007/008/012 are recorded as resolved MVP decisions. OD-009 taxonomy governance is approved but the actual catalogue remains pending; OD-010's mandatory data-class retention schedule is approved but concrete periods and applicable privacy/legal review remain a production-use blocker. Update affected designs before final API/schema freeze.

## 4. Stage 1.3 exit criteria

- [ ] PRD decisions required for schema/API are resolved or explicitly excluded with rationale.
- [x] Conceptual ER diagram, entity dictionary and ownership boundaries approved as the conceptual baseline.
- [x] Global and tenant-owned data boundaries are explicit.
- [x] Logical tenant-aware key, constraint and RLS design approved; physical DDL remains gated.
- [x] Physical PostgreSQL schema specification SIQ-PHYS-001 v0.1.2 approved by the owner on 2026-12-25; decision-dependent schema details remain conditional.
- [x] Runtime/migration database-role model reviewed and approved as a design baseline; executable grants remain gated.
- [ ] Authentication, workspace-discovery and session contracts reviewed.
- [ ] Role/permission matrix and Owner invariants reviewed.
- [ ] Ticket lifecycle, taxonomy, prediction and human-review contracts reviewed.
- [x] Logical API route inventory and contract conventions approved; final request/response schemas remain gated.
- [ ] Decision-dependent routes and final request/response schemas reviewed.
- [ ] Privacy, retention and deletion decisions reviewed.
- [ ] PostgreSQL integration and cross-tenant security-test plan reviewed.
- [ ] Owner explicitly approves the Stage 1.3 design package.

**Only after Stage 1.3 approval** may a separate implementation stage create migrations, backend endpoints, frontend features or deployable product behavior.