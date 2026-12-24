# SupportIQ — Stage 1.2 Decision Disposition

**Document ID:** SIQ-DEC-001  
**Version:** 0.1.0  
**Status:** Owner-approved architecture decisions and explicit Stage 1.3 deferrals  
**Approval date:** 2026-12-25  
**Related documents:** SIQ-PRD-001, SIQ-ARCH-001, ADR-0001 through ADR-0008

## 1. Approval scope

The owner approved the Stage 1.2 system architecture and all eight ADRs on 2026-12-25. The accepted architecture is the baseline for detailed design.

This approval authorizes Stage 1.3 design work only. It does not approve a physical database schema, executable DDL, migrations, complete API contracts, production deployment, ML model release or feature implementation.

## 2. Accepted architecture decisions

| ADR | Accepted decision | Stage 1.3 implementation-design constraint |
|---|---|---|
| ADR-0001 | Modular monolith for the core FastAPI application; explicit internal domain boundaries. | Design module ownership and service interfaces before route/model implementation. |
| ADR-0002 | React + TypeScript SPA with Vite and Tailwind; browser is untrusted. | API contracts remain backend-defined and typed; UI permissions are not security controls. |
| ADR-0003 | PostgreSQL with SQLAlchemy and Alembic. | Schema and integration tests must target PostgreSQL behavior. |
| ADR-0004 | Shared database/schema with tenant_id, tenant-aware constraints, application scoping and PostgreSQL RLS. | Define transaction-local tenant context, runtime/migration roles, constraints and cross-tenant tests. |
| ADR-0005 | Opaque server-side browser sessions delivered in Secure, HttpOnly, SameSite cookies; hashed tokens, CSRF protection and revocation. | Specify session, CSRF, password lifecycle, expiry and recovery contracts before implementation. |
| ADR-0006 | Separate internal inference service; bounded single-ticket synchronous inference; safe pending/review fallback. | Define internal request/response schemas, service authentication, version metadata, timeout and failure contracts. |
| ADR-0007 | Global User identity with verified, normalized, globally unique email/phone identifiers and tenant-scoped memberships. | Model User, VerifiedIdentity, Tenant and Membership separately. OD-002 login discovery remains open. |
| ADR-0008 | Defer a general-purpose broker/worker until a concrete durable asynchronous use case exists. | Do not add Kafka, Redis or Celery to the MVP without a new decision and use case. |

## 3. Product decision dispositions inherited from the PRD

| ID | Disposition | Decision / safe design constraint | Stage 1.3 work required |
|---|---|---|---|
| OD-001 | Deferred | No unverified public tenant provisioning or public member self-signup is assumed. | Decide company onboarding, verification, tenant creation and invitation policy. |
| OD-002 | Deferred | Global identity is accepted, but the exact workspace discovery interaction is not. Tenant context must be established through a verified membership before tenant-scoped access. | Choose workspace URL/slug flow versus authenticate-then-workspace-selection; define login and session APIs. |
| OD-003 | **Resolved by ADR-0007** | A person has one global identity; verified email and phone identifiers are globally unique after normalization. | Define normalization, verification, uniqueness and recovery constraints. |
| OD-004 | Deferred | Default-deny permissions; no UI-only enforcement. Owner/Admin grant boundaries are not yet frozen. | Approve role/permission matrix, Owner/Admin privilege limits and custom-role policy. |
| OD-005 | Deferred | A tenant must always retain at least one active Owner; final-Owner removal requires a verified transfer. Co-Owner policy is open. | Decide one versus multiple Owners, transfer/recovery authority and invariant enforcement. |
| OD-006 | Deferred | One-time, expiring account-setup flow is the accepted security direction; delivery channel/provider and recovery details remain open. | Define token lifecycle, delivery channel, resend/revoke, expiry and first-login restrictions. |
| OD-007 | Deferred | Manual single-ticket intake is the initial design default; bulk CSV/API intake is not assumed. | Confirm ticket intake method and define creation/import contracts. |
| OD-008 | Deferred | AI output is a recommendation; preserve human confirmation before assignment as the safe MVP default. | Define review/accept/override/assign state transitions and permissions. |
| OD-009 | Deferred | Taxonomy is versioned and centrally managed; actual department values and ownership are not frozen. | Approve canonical intent, urgency and department taxonomy, versioning and tenant override rules. |
| OD-010 | Deferred | Minimize PII; ticket body and credentials must not leak into logs. No production retention period is assumed. | Approve retention, deletion, export, legal hold and audit-record retention policies before production. |
| OD-011 | **Resolved for MVP — default OFF** | No cross-tenant customer-data training or model improvement by default. Any future opt-in requires explicit consent and a new review. | Keep tenant data out of shared training pipelines; any future opt-in is a separate scope/consent decision. |
| OD-012 | Deferred | Secure password authentication and server-side sessions form the baseline; MFA/SSO scope is not yet selected. | Decide whether MFA or enterprise identity providers are MVP requirements before auth implementation. |

**Meaning of “Deferred”:** the item is deliberately carried into Stage 1.3 and is not approved by implication. It must be resolved or explicitly excluded with a rationale before the relevant schema/API contract is frozen. Production use cannot proceed while a required privacy/security decision remains unresolved.

## 4. Stage 1.3 design gates

The following outputs must be reviewed before any product implementation begins:

1. Conceptual domain model and entity ownership map, including global versus tenant-owned data.
2. PostgreSQL logical schema, tenant-aware keys/constraints, RLS policy design, transaction context and separate migration/runtime roles.
3. Authentication, workspace discovery, session lifecycle, membership, role and permission contracts.
4. Ticket lifecycle, taxonomy, prediction snapshot, human review, assignment and audit contracts.
5. API resource map and request/response schemas, including validation, error format, pagination, idempotency and concurrency behavior.
6. Privacy/data lifecycle decisions, including retention and deletion.
7. PostgreSQL integration-test and cross-tenant security-test plan.
8. Explicit owner approval of the Stage 1.3 design package.

## 5. Approval record

- **Approver:** Product owner.
- **Approval date:** 2026-12-25.
- **Approved scope:** System architecture and ADR-0001 through ADR-0008.
- **Next stage:** Stage 1.3 — Database Model and API Contract Design.
- **Feature implementation:** Not authorized by this record.
