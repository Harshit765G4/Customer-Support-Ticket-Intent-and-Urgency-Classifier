# SupportIQ — Stage 1.2 Decision Disposition

**Document ID:** SIQ-DEC-001  
**Version:** 0.7.0  
**Status:** Final Stage 1 design package owner-approved and closed; Stage 2 implementation authorized; production legal/privacy/model-release gates remain  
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

| ID | Disposition | Approved MVP decision / constraint | Remaining design work |
|---|---|---|---|
| OD-001 | **Resolved** | Approval-gated company onboarding. Company representative submits a workspace registration request; verify the company and initial Owner before activation. The first approved registrant becomes the initial Owner. No public member self-signup; additional members are provisioned through workspace-controlled invitations. | Define review evidence, verification operations and registration-request state details. |
| OD-002 | **Resolved** | Authenticate globally first, then select a workspace. Auto-select the only active Membership; when multiple active Memberships exist, show only those workspaces. Keep the pre-tenant session restricted to account-security and workspace-selection routes. No public workspace slug or tenant login URL is required for MVP. | Finalize login, workspace-list, selection and MFA challenge contracts. |
| OD-003 | **Resolved by ADR-0007** | One global User identity; verified normalized email/mobile identifiers are globally unique. | Finalize normalization and recovery edge cases in auth contracts. |
| OD-004 | **Resolved** | Fixed platform permission catalogue and one active preset role per Membership. Owner may grant any approved preset, including Owner/Admin. Admin may manage Supervisor/Agent/Viewer memberships but cannot grant Owner/Admin or change the platform permission catalogue. No custom roles, multiple roles or per-member overrides in MVP. | Complete the granular role-to-permission matrix and review its capability scope. |
| OD-005 | **Resolved** | Multiple active Owners are permitted; every Tenant must retain at least one active Owner. Only an active Owner may grant/revoke Owner. Transfer grants and confirms the successor first, then demotes the outgoing Owner. Last-Owner removal/demotion is blocked. Platform recovery is a separate strongly verified and audited process, not a tenant-user endpoint. | Define platform recovery authority/evidence and test all concurrent Owner-change paths. |
| OD-006 | **Resolved** | Email-only account setup links; verified email is required for member provisioning. Links are high-entropy, single-use, stored as hashes and expire after 24 hours. Resend invalidates earlier unused links. Recipient sets their password; password reset is separate and uses equivalent one-time token controls. SMS setup delivery is out of MVP. | Define delivery provider, abuse/rate limits and operational recovery. |
| OD-007 | **Resolved** | Manual single-ticket creation in the authenticated workspace only. No CSV/bulk import, public email intake, external integration or customer-facing intake in the first MVP. | Keep excluded intake paths out of the MVP schema/routes. |
| OD-008 | **Resolved** | AI output is recommendation-only. Review/accept/correct/override is separate from assignment. Assignment is an explicit human action after review; no automatic assignment or reassignment from model output. Owner/Admin/Supervisor may assign; Agent works on assigned tickets and cannot assign/reassign under the default MVP policy. | Finalize detailed ticket status/review/assignment transitions and role-permission matrix. |
| OD-009 | **Resolved — taxonomy catalogue approved** | Centrally managed, versioned taxonomy; no tenant label overrides. Four primary intents (`billing`, `technical`, `complaint`, `general`); four urgency levels (`low`, `medium`, `high`, `critical`) with business ordinals 1–4; four departments (`billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`). Exactly one intent and one urgency are required for successful classification. Department is derived deterministically from intent and may be absent when no approved mapping exists. Unknown/ambiguous/out-of-scope cases are not defaulted to General. Initial catalogue version: `supportiq-core-1.0.0`. | Source-to-canonical dataset mappings, label adjudication, provenance/licensing and model release readiness remain separate ML/data-governance gates. The physical representation of the versioned intent-to-department mapping and final Pydantic/OpenAPI schemas must be settled in detailed design before implementation. |
| OD-010 | **Owner-approved product schedule; legal validation outstanding** | A data-class retention/deletion schedule is mandatory before production; no universal duration is assumed. It must cover identity/auth/session, ticket content, predictions/reviews, tenant audit, platform security events, backups/exports and tenant termination. | Owner approved SIQ-RET-001 v0.1.1 on 2026-12-26 as the SupportIQ product-policy baseline. Applicable privacy/legal review must validate processing roles, territorial and sector scope, DPA/customer instructions and mandatory overrides before production. No real customer data in production until then. |
| OD-011 | **Resolved for MVP — default OFF** | No cross-tenant customer-data training/model improvement by default. Any future opt-in requires explicit consent and a new review. | Maintain tenant data separation in all training pipelines. |
| OD-012 | **Resolved** | Password + opaque server-side sessions remain the baseline. Require MFA for Owner/Admin before production; TOTP authenticator-app MFA is the MVP default. Recovery codes are stored only as protected hashes; factor enrollment/removal/recovery is audited. MFA is available but optional for other roles. Enterprise SSO/SAML/OIDC is deferred beyond MVP. | Specify factor/session assurance, TOTP secret protection, recovery and enrollment contracts/tests. |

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


## 6. Stage 1.3 MVP product-decision approval record

- **Approver:** Product owner.
- **Approval date:** 2026-12-25.
- **Approved source:** SIQ-DP-001 version 0.1.0; owner replied “All Approved”.
- **Resolved:** OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008 and OD-012.
- **Partially resolved:** OD-009 policy/structure approved; actual taxonomy catalogue remains pending. OD-010 governance/schedule requirement approved; concrete retention periods and applicable privacy/legal review remain pending.
- **Previously resolved:** OD-003 by ADR-0007; OD-011 as cross-tenant model-improvement training OFF by default.
- **Implementation boundary:** These are product/design decisions only. They do not authorize DDL, Alembic migrations, ORM models, API/frontend implementation, deployment or real customer-data processing.

## OD-009 taxonomy proposal — 2026-12-26

- Added `docs/architecture/taxonomy-catalogue-proposal.md` (SIQ-TAX-001 v0.1.0) for owner review.
- The proposal is based on the existing PRD four-intent/four-urgency scope and reconciles `configs/labels.yaml`, `configs/labels.json`, `configs/source_label_mapping.yaml`, `configs/banking77_mapping.json` and `configs/data_sources.yaml`.
- OD-009 remains partially resolved. The actual label catalogue, four candidate departments/mappings, unmapped handling and initial effective version have not been approved.
- Dataset source mappings, annotation quality, licence/provenance review and model release readiness are separate from product taxonomy approval.


## OD-009 taxonomy catalogue approval — 2026-12-26

- Owner explicitly approved all nine recommendations in SIQ-TAX-001 v0.1.0.
- OD-009 is resolved at product-policy/catalogue level. Initial catalogue identifier: `supportiq-core-1.0.0`.
- Approved intents: `billing`, `technical`, `complaint`, `general`; approved urgency levels: `low`, `medium`, `high`, `critical`, ordinal 1–4; approved departments: `billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`.
- Approved one-intent/one-urgency successful output, deterministic department recommendation, nullable/unmapped handling, no unknown-to-General fallback, and the security-sensitive exclusions/manual-triage route.
- Dataset source mappings, annotation quality, licence/provenance review and model readiness remain independent gates.


## OD-010 retention and privacy proposal — 2026-12-26

- Added `docs/architecture/data-retention-and-privacy-proposal.md` (SIQ-RET-001 v0.1.0) for owner/legal review.
- The document proposes data-class-specific retention clocks and product defaults; it separates CERT-In 180-day ICT logging from the forthcoming DPDP Rule 6(1)(e) one-year security-log safeguard and qualifies scope/commencement dates.
- Product periods are recommendations, not statutory requirements. OD-010 remains partially resolved until explicit owner approval and applicable privacy/legal review.
- Production data remains blocked. No retention/deletion implementation is authorized.


## OD-010 retention and privacy schedule approval — 2026-12-26

- Owner approved SIQ-RET-001 v0.1.1 as the product retention schedule, including class-specific periods/triggers, deletion/anonymization, legal holds, backup/export and tenant-termination treatment.
- Product periods are SupportIQ defaults, not blanket statutory requirements. OD-010 is owner-approved at product-policy level; applicable privacy/legal validation remains outstanding and is required before production data processing.
\n\n## Final Stage 1.3 design approval and Stage 2 authorization — 2026-12-26\n\n- Owner approved SIQ-IMPL-001 v0.1.0 in response to the request to complete remaining design work in one pass and begin coding.\n- Finalized session/authentication/MFA, password recovery, platform Owner break-glass procedure, ticket event/history and manual triage records, versioned department mappings, API schemas and implementation/production gates.\n- SIQ-PHYS-001 v0.1.4 and SIQ-API-001 v0.4.0 are the final design baselines for Stage 2.\n- Stage 1.3 is closed; Stage 2 is authorized on a separate feature branch. No changes to main, no real customer data, no production deployment and no production ML model activation are authorized.\n