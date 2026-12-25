# SupportIQ — Conceptual Domain Model

**Document ID:** SIQ-DOM-001  
**Version:** 0.2.0  
**Status:** Approved conceptual domain baseline updated for owner-approved MVP decisions — dependent physical/API details remain gated  
**Stage:** 1.3.1 — Conceptual Domain Model  
**Related documents:** SIQ-PRD-001, SIQ-ARCH-001, SIQ-DEC-001, SIQ-PLAN-001  
**Prepared:** 2026-12-25

> This document translates the approved product and architecture baselines into conceptual business entities, ownership boundaries, relationships and invariants. It is not a physical PostgreSQL schema. It does not freeze columns, SQL types, indexes, foreign keys, RLS policies, migrations or API contracts.

## 1. Design objectives

The conceptual model must:

1. Separate a person's global login identity from their membership in a company workspace.
2. Make tenant ownership explicit for every company-owned business record.
3. Keep authorization and tenant membership distinct from authentication.
4. Preserve model predictions as immutable evidence and human decisions as separate records.
5. Preserve the model and taxonomy versions used for every successful prediction.
6. Make assignment and review auditable without assuming automatic routing.
7. Avoid collecting customer/requester or ticket metadata that the approved PRD has not yet required.
8. Support PostgreSQL tenant-aware constraints and RLS without treating the conceptual diagram as executable DDL.

## 2. Domain boundaries and ownership

The model uses four logical ownership domains.

| Domain | Ownership | Examples | Tenant isolation rule |
|---|---|---|---|
| Global identity and security | Global person/account | User, Verified Identity, Credential, Session | A user can belong to multiple tenants. Global identifiers are globally unique after normalization and verification. Session tenant context must refer to a membership of the authenticated user. |
| Tenant workspace and support operations | One company workspace | Tenant, Membership, Invitation, Ticket, Assignment, Prediction, Review, tenant audit event | Every tenant-owned business record belongs to exactly one tenant. Tenant-scoped access must be derived from the authenticated membership. |
| Platform-managed catalogs | SupportIQ platform | Permission catalog, role presets, model versions, taxonomy versions and labels | Platform-managed records are not customer-owned. Tenant-specific overrides are not assumed. |
| Platform security operations | SupportIQ platform security | Cross-workspace security events and operational security records | Restricted to authorized platform operations; never exposed through ordinary tenant queries. |

**Important:** global identity is not global authorization. Authenticating a User does not grant access to any tenant. A valid active Membership and the permissions granted in that membership context are required for every tenant-scoped operation.

## 3. Conceptual entity catalogue

### 3.1 Global identity and security

| Entity | Purpose | Main relationships | Ownership |
|---|---|---|---|
| **User** | Represents one person/account in SupportIQ. | Has verified identities, credential/security state, sessions and tenant memberships. | Global |
| **VerifiedIdentity** | Represents a verified email address or mobile number used to locate the global User. | Belongs to one User. | Global |
| **Credential** | Represents the authentication credential and its lifecycle, such as password hash, credential-change state and reset state. | Belongs to one User. | Global |
| **Session** | Represents a revocable server-side authenticated session. Stores a hash of the opaque token, lifecycle timestamps, active membership context and MFA assurance state. | Belongs to one User; optional active Membership must belong to that User. | Global security record with tenant context reference |
| **MFAFactor** | Represents an enrolled TOTP authenticator for a global User. | Belongs to one User; enrollment, removal and recovery generate security events. | Global security |
| **MFARecoveryCode** | Represents a one-time recovery code stored only as a cryptographic hash. | Belongs to one User/MFA enrollment; may be consumed once. | Global security |
| **PasswordResetToken** | Represents a single-use password-reset proof, stored only as a hash. | Belongs to one global User and has an expiry/consumption lifecycle. | Global security

**Accepted identity rules from ADR-0007:**

- One person is represented by one global User.
- Verified email and phone identifiers are globally unique after normalization and verification.
- A User can hold memberships in multiple Tenants.
- A user authenticated globally is not authorized for a tenant until an active Membership is established.
- **Approved OD-002 flow:** authenticate the global User first, automatically select the only active Membership, or present a selector containing only the User's active workspaces when several exist. Until selection, the session is restricted to account-security and workspace-selection routes.

### 3.2 Tenant workspace and membership

| Entity | Purpose | Main relationships | Ownership |
|---|---|---|---|
| **WorkspaceRegistrationRequest** | Represents an approval-gated request to create a company workspace before a Tenant is activated. | Captures company and initial-Owner verification state; on approval it creates a Tenant and initial Owner Membership. | Platform-managed pre-tenant record |
| **Tenant** | Represents one company's SupportIQ workspace and lifecycle. | Has memberships, invitations, tickets and tenant audit events. | Tenant root |
| **Membership** | Connects one global User to one Tenant and represents that person's workspace-specific status and authorization context. | Belongs to one User and one Tenant; has role assignment(s), may create/review/assign tickets. | Tenant |
| **Invitation** | Represents a workspace invitation and account-setup link for an additional member. | Belongs to one Tenant; issued by an authorized Owner/Admin Membership; requires a verified email and a single-use 24-hour setup link. | Tenant |
| **Role** | Represents one of the five fixed platform presets: Owner, Admin, Supervisor, Agent or Viewer. | Grants Permissions through RolePermission; one active preset is assigned to a Membership. | Platform-managed preset only |
| **Permission** | Represents a stable server-enforced capability such as `tickets.read` or `members.manage`. | Connected to Roles through RolePermission. | Platform-managed catalog |
| **RolePermission** | Connects a Role to a Permission. | Many-to-many association. | Same scope as Role definition |
| **MembershipRole** | Assigns a Role to a Membership. | Belongs to one Membership and one Role. | Tenant assignment |


The five role presets are fixed platform-managed roles. Owner may grant any preset, including Owner/Admin. Admin may manage only Supervisor, Agent and Viewer memberships and cannot grant Owner/Admin or alter the platform permission catalogue. Multiple Owners are permitted, but at least one active Owner must remain. The exact capability grants still require a granular role-permission matrix.

### 3.3 Ticket and support operations

| Entity | Purpose | Main relationships | Ownership |
|---|---|---|---|
| **Ticket** | Represents one support request handled in a Tenant workspace. | Belongs to one Tenant; may have classification attempts, prediction snapshots, human reviews, assignment history and audit events. | Tenant |
| **Assignment** | Records an assignment or reassignment of a Ticket to a Membership, including the actor and effective period. | Belongs to one Ticket and Tenant; assigned-to and assigned-by Memberships must belong to the same Tenant. | Tenant |
| **TicketStatusHistory** *(design candidate)* | Preserves ticket lifecycle changes when a separately queryable status history is required. | Belongs to one Ticket and records the actor where applicable. | Tenant |

The MVP intake is manual single-ticket creation by an authenticated workspace member. CSV/bulk import, public email intake, external integrations, customer-facing intake, attachments and separate Customer/Contact/Team entities remain out of scope. Ticket retention and deletion details remain subject to the OD-010 schedule sub-gate.

No separate Customer, Contact, Comment, Attachment or Team entity is required by the approved PRD baseline. Add one only when an approved user journey requires it. Avoid storing customer PII in duplicate ticket fields without a defined purpose and retention policy.

### 3.4 Classification, prediction and human review

| Entity | Purpose | Main relationships | Ownership |
|---|---|---|---|
| **ClassificationAttempt** | Tracks an inference attempt and its operational state, including pending, succeeded, failed or retry outcomes where needed. | Belongs to one Ticket; references the model and taxonomy version used for the attempt. | Tenant |
| **PredictionSnapshot** | Stores the immutable successful model output: intent, urgency, department recommendation, confidence/uncertainty and version metadata. | Belongs to one Ticket and one ClassificationAttempt; references ModelVersion and TaxonomyVersion. | Tenant |
| **HumanReview** | Stores a human's decision about a prediction, including accept/correct/override action, selected labels, reviewer Membership, time and reason where required. | Belongs to one Ticket; references the PredictionSnapshot and reviewer Membership. | Tenant |
| **ModelVersion** | Identifies an immutable model artifact/configuration and its release metadata. | Referenced by ClassificationAttempt and PredictionSnapshot. | Platform-managed |
| **TaxonomyVersion** | Identifies the versioned classification vocabulary used by the model and UI. | Contains versioned intent, urgency and department labels; referenced by predictions and attempts. | Platform-managed |
| **TaxonomyLabel** | Represents a stable label code and display metadata within a TaxonomyVersion and label family. | Belongs to a TaxonomyVersion. Intent and urgency are required for a successful classification; department may be absent if unmapped. | Platform-managed; tenant overrides excluded in MVP |

A PredictionSnapshot is evidence of what the model returned at a point in time. A HumanReview is evidence of what an authorized person accepted or changed. The human decision must never overwrite or mutate the original PredictionSnapshot.

A Ticket may have multiple ClassificationAttempts and PredictionSnapshots over time (for example, an explicit retry or a later reclassification). The final rule for selecting the current effective result belongs in the ticket lifecycle/API design.

A failed or invalid inference must not lose the Ticket. The Ticket remains available for manual handling and an explicit pending/needs-review state. A failed attempt need not create a PredictionSnapshot because it did not produce a valid prediction.

**Approved routing rule:** AI output is recommendation-only. A human review (accept/correct/override) is separate from Assignment; an explicit human assignment action may follow review. The model cannot create or change an assignment. Owner/Admin/Supervisor may assign; Agent works assigned tickets only under the MVP default.

### 3.5 Audit and governance

| Entity | Purpose | Main relationships | Ownership |
|---|---|---|---|
| **TenantAuditEvent** | Append-only record of tenant-scoped business and security activity, including actor, action, target and timestamp. | Belongs to one Tenant; actor is a Membership when applicable. | Tenant |
| **PlatformSecurityEvent** | Restricted record of global authentication/security activity that is not naturally owned by one Tenant. | May reference a global User or Session. | Platform security |

Audit records must not store passwords, raw session/reset tokens, secrets or unnecessary ticket-body content. Whether the implementation uses separate tables or a shared physical event store is a Stage 1.3 persistence decision. The logical distinction between tenant audit visibility and platform security visibility is required.

A consent/preference entity for model improvement is not required in the MVP baseline because cross-tenant training is OFF by default (OD-011). Any future opt-in requires a separate explicit product and data-governance decision.

## 4. Conceptual relationship diagram

The diagram shows logical relationships, not SQL table definitions or cardinalities that have not yet been approved.

```mermaid
erDiagram
    USER ||--o{ VERIFIED_IDENTITY : has
    USER ||--o| CREDENTIAL : authenticates_with
    USER ||--o{ SESSION : opens
    USER ||--o{ MEMBERSHIP : joins
    TENANT ||--o{ MEMBERSHIP : contains
    TENANT ||--o{ INVITATION : issues
    MEMBERSHIP ||--o{ MEMBERSHIP_ROLE : receives
    ROLE ||--o{ MEMBERSHIP_ROLE : assigned_as
    ROLE ||--o{ ROLE_PERMISSION : grants
    PERMISSION ||--o{ ROLE_PERMISSION : included_in

    TENANT ||--o{ TICKET : owns
    TICKET ||--o{ ASSIGNMENT : has_history
    MEMBERSHIP ||--o{ ASSIGNMENT : acts_in
    TICKET ||--o{ CLASSIFICATION_ATTEMPT : has
    CLASSIFICATION_ATTEMPT ||--o| PREDICTION_SNAPSHOT : produces
    MODEL_VERSION ||--o{ CLASSIFICATION_ATTEMPT : executes
    TAXONOMY_VERSION ||--o{ CLASSIFICATION_ATTEMPT : uses
    TICKET ||--o{ HUMAN_REVIEW : reviewed_by_human
    PREDICTION_SNAPSHOT ||--o{ HUMAN_REVIEW : evaluated_by
    MEMBERSHIP ||--o{ HUMAN_REVIEW : reviewer
    TAXONOMY_VERSION ||--o{ TAXONOMY_LABEL : defines
    TENANT ||--o{ TENANT_AUDIT_EVENT : records
    MEMBERSHIP ||--o{ TENANT_AUDIT_EVENT : actor
    USER ||--o{ PLATFORM_SECURITY_EVENT : security_activity
```

## 5. Core domain invariants

These are conceptual invariants to carry into schema, service and security design.

### 5.1 Identity and membership

1. A verified global identity value maps to at most one global User.
2. A User has at most one Membership in a given Tenant unless a later approved requirement states otherwise.
3. An active Membership links exactly one User and one Tenant.
4. A Session can select only a Membership belonging to its authenticated User.
5. Tenant authorization is evaluated using the active Membership, not merely the global User.
6. Suspending a Membership in one Tenant must not implicitly suspend the User's other Tenant memberships.

### 5.2 Tenant ownership

1. Each Ticket, Assignment, ClassificationAttempt, PredictionSnapshot, HumanReview and TenantAuditEvent belongs to exactly one Tenant, directly or through a tenant-owned parent.
2. A Membership referenced by a tenant-owned record must belong to the same Tenant as that record.
3. Tenant-owned references must not cross Tenant boundaries.
4. A tenant-scoped query with missing tenant context fails closed; there is no implicit global fallback.
5. Every Tenant must retain at least one active Owner. The final-Owner transfer and multi-Owner policy is still to be designed.

### 5.3 Ticket, prediction and review

1. Ticket creation is durable even when inference is unavailable.
2. A PredictionSnapshot is immutable after creation.
3. A HumanReview is a separate human-authored decision; it does not rewrite the PredictionSnapshot.
4. Prediction records identify both the model version and taxonomy version.
5. Human review and assignment actions identify the acting Membership and timestamp.
6. A model recommendation does not silently become a ticket assignment.
7. Invalid taxonomy output or inference failure leaves the Ticket available for human handling.

### 5.4 Audit

1. Business/security events that the PRD requires are recorded with actor, action, target and timestamp where applicable.
2. Tenant users can access only tenant audit events permitted by their role.
3. Platform-level security events are not exposed as tenant audit data.
4. Audit records are append-only from the application perspective.
5. Sensitive credentials, tokens and unnecessary ticket content are excluded from event payloads.

## 6. Entity ownership matrix for Stage 1.3 schema work

| Entity | Logical scope | Direct tenant key needed conceptually? | Notes |
|---|---|---:|---|
| User | Global | No | Person/account principal |
| VerifiedIdentity | Global | No | Globally unique normalized verified value |
| Credential | Global | No | Never store plaintext password |
| Session | Global security | No | Optional active Membership context must reference same User; records MFA assurance |
| MFAFactor / MFARecoveryCode | Global security | No | TOTP factor secret encrypted; recovery code hash-only |
| PasswordResetToken | Global security | No | One-time, expiring, hash-only proof |
| WorkspaceRegistrationRequest | Platform-managed | No | Pre-tenant, approval-gated company onboarding |
| Tenant | Tenant root | Self | Workspace root |
| Membership | Tenant | Yes | Joins a User to a Tenant |
| Invitation | Tenant | Yes | Verified-email invitation and 24-hour single-use setup link |
| Role | Platform | No | Fixed Owner/Admin/Supervisor/Agent/Viewer presets; no custom roles |
| Permission | Platform | No | Stable permission catalog |
| RolePermission | Same scope as Role | Depends | Grant mapping |
| MembershipRole | Tenant | Yes | Assignment must be tenant-consistent |
| Ticket | Tenant | Yes | Tenant-owned root business record |
| Assignment | Tenant | Yes | Tenant must match Ticket and both Membership references |
| TicketStatusHistory | Tenant | Yes | Conditional based on status history requirements |
| ClassificationAttempt | Tenant | Yes | Tenant-owned inference operation |
| PredictionSnapshot | Tenant | Yes | Immutable output |
| HumanReview | Tenant | Yes | Separate human decision |
| ModelVersion | Platform | No | Immutable release identity |
| TaxonomyVersion | Platform | No | Versioned vocabulary |
| TaxonomyLabel | Platform | No | Label family/code belongs to a version |
| TenantAuditEvent | Tenant | Yes | Append-only tenant activity |
| PlatformSecurityEvent | Platform security | No | Restricted global security event |

This is a logical ownership recommendation. The physical implementation may use composite primary keys, tenant-aware foreign keys, unique indexes and RLS policies as detailed in the next Stage 1.3 design artifact.

## 7. Remaining modeling gates after MVP product-decision approval

| PRD decision | Approved policy | Remaining modeling gate |
|---|---|---|
| OD-009 taxonomy | Centrally managed, versioned, no tenant overrides; intent/urgency required; department optional when unmapped. | Actual canonical label codes, department catalogue/mappings and effective version require a separate review. |
| OD-010 retention/deletion | Data-class schedule required before production; no universal period assumed. | Concrete durations/triggers, deletion/anonymization and legal/privacy review must be approved before production use. |

OD-001/002/004/005/006/007/008/012 are resolved in SIQ-DEC-001. OD-003 and OD-011 were resolved previously.

## 8. Deliberately not modeled as MVP entities yet

The following should not be added without a user journey and an approved scope decision:

- Customer/Contact master data.
- Ticket comments or collaboration threads.
- File attachments and object-storage metadata.
- Teams, queues with team ownership or complex workload-balancing entities.
- External ticketing-system integrations and API credentials.
- Bulk-import jobs, event outbox, worker jobs, broker messages or retry queues.
- Billing, subscriptions, chatbots or customer self-service portals.
- Model-training consent records for cross-tenant training (default OFF).

Some may be added later. Their omission is intentional, not a claim that the product will never need them.

## 9. Review checklist

- [x] Owner accepts the global identity / tenant membership boundary.
- [x] Owner accepts the tenant-owned versus platform-managed ownership map.
- [x] Owner accepts immutable PredictionSnapshot and separate HumanReview concepts.
- [x] Owner accepts the Assignment history concept and human-confirmation routing default.
- [x] Owner accepts separate tenant audit and platform security visibility.
- [x] Owner-approved OD-001/002/004/005/006/007/008/012 decisions are reflected in the conceptual model.
- [x] OD-009 taxonomy governance and OD-010 mandatory retention-schedule approach are reflected; their detailed catalog/schedule gates remain explicit.
- [x] Physical PostgreSQL schema and RLS policy design remains a separate review gate.

## 10. Approval and next step

The owner approved SIQ-DOM-001 as the conceptual domain baseline on 2026-12-25. The accepted model establishes global identity versus tenant membership, explicit entity ownership, immutable model prediction evidence, separate human review, assignment history and audit visibility boundaries.

OD-009 taxonomy governance/structure and OD-010 the requirement for a data-class retention schedule are approved. The actual taxonomy catalogue and concrete retention periods remain sub-gates before final label contracts/model release and production data use respectively.

## Approval record

- **Owner approval:** 2026-12-25.
- **Approved scope:** Conceptual entities, ownership domains, relationships and domain invariants in this document.
- **Not approved:** Physical SQL types/columns, final keys/indexes, RLS policies, migration scripts, ORM models or endpoint implementation.
- **Next step:** Reconcile this updated conceptual baseline with SIQ-DB-001 and the SIQ-PHYS-001 version 0.1.3 draft; prepare the taxonomy catalogue and retention schedule sub-gates.
