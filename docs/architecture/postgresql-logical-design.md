# SupportIQ — PostgreSQL Logical Data Model and Tenant Isolation Design

**Document ID:** SIQ-DB-001  
**Version:** 0.2.0  
**Status:** Approved logical PostgreSQL baseline v0.2.0 — physical schema revision remains under review  
**Stage:** 1.3.2 — PostgreSQL logical model and RLS  
**Related:** SIQ-PRD-001, SIQ-ARCH-001, SIQ-DEC-001, SIQ-DOM-001, SIQ-PLAN-001  
**Prepared:** 2026-12-25

> This approved logical design is derived from the owner-approved system architecture and SIQ-DOM-001 conceptual domain model. Version 0.2.0 incorporates the separately approved MVP product decisions recorded in SIQ-DEC-001. It establishes logical table groups, ownership boundaries, tenant-aware key conventions, RLS strategy and database security tests. It remains a logical design, not executable DDL, an Alembic migration, an ORM implementation or authorization code; physical details remain subject to SIQ-PHYS-001 review.

## 1. Goals and non-goals

### Goals

1. Translate conceptual entities into a PostgreSQL-oriented logical table proposal.
2. Classify each table as global, tenant-owned or platform-managed.
3. Make tenant-consistent foreign keys a first-class invariant.
4. Define a fail-closed transaction-local tenant context and RLS strategy.
5. Separate database ownership/migration privileges from application runtime privileges.
6. Define the minimum negative tests needed to prove tenant isolation.
7. Keep unresolved product choices explicit and prevent them from becoming accidental schema commitments.

### Non-goals

- No executable CREATE TABLE or CREATE POLICY statements.
- No concrete SQL types, generated migration, ORM classes or repository methods.
- No final index sizing, partitioning, retention duration or production sizing.
- No finalized role/permission matrix, login UX, ticket taxonomy or data-deletion policy.
- No decision to use a specific PostgreSQL major version; version pinning is a deployment/toolchain decision.

## 2. Logical database schemas

Use one PostgreSQL database and one application schema for the initial release, consistent with ADR-0004. Logical namespaces below are organizational, not a recommendation to create multiple physical schemas for each tenant.

| Logical namespace | Purpose | Examples |
|---|---|---|
| identity | Global identity and first-party authentication | users, verified_identities, credentials, auth_sessions |
| tenancy | Company workspaces and tenant memberships | tenants, memberships, invitations |
| authorization | Platform permission catalog and tenant role assignments | role_catalog, permissions, role_permissions, membership_role_assignments |
| support | Tenant-owned tickets and operational history | tickets, ticket_assignments, ticket_status_events |
| classification | Tenant prediction records plus platform model/taxonomy catalog | classification_attempts, prediction_snapshots, model_versions, taxonomy_versions |
| governance | Tenant audit and restricted platform security activity | tenant_audit_events, platform_security_events |

Use UUID identifiers as the working default for externally referenced entities, subject to a later performance and operational review. IDs are identifiers, not authorization secrets.

## 3. Table catalogue

The fields below are logical field groups, not a final column list. Tenant-owned tables require a non-null tenant identifier. Platform onboarding and global security tables are not tenant-owned. The physical details for newly approved onboarding, setup-link and MFA flows are being reconciled in SIQ-PHYS-001 v0.1.3.

### 3.1 Global identity and authentication

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| users | Global | id, account status, created_at, updated_at | Primary identity principal. No tenant_id. |
| verified_identities | Global | id, user_id, identity_type (email/mobile), normalized_value, verified_at, created_at | FK to users. Globally unique normalized verified identifier per identity_type. Login lookup uses verified values only. |
| user_credentials | Global | user_id, password_hash, password_changed_at, credential_version, must_change_password, updated_at | One-to-one with users. Never store plaintext password or recoverable password. Argon2id is the accepted proposal from ADR-0005. |
| auth_sessions | Global security | id, user_id, token_hash, active_tenant_id (nullable), active_membership_id (nullable), mfa_verified_at (nullable), mfa_method (nullable), created_at, last_seen_at, expires_at, revoked_at, rotated_from_session_id (nullable) | Token hash unique. Session belongs to one User. Optional selected Membership must belong to the same User and Tenant. Session records whether required TOTP MFA has been completed. |
| password_reset_tokens | Global security | id, user_id, token_hash, created_at, expires_at, consumed_at, revoked_at | One-time, high-entropy reset proof stored as hash; separate from invitation/setup lifecycle. |
| user_mfa_factors | Global security | id, user_id, factor_type (TOTP), encrypted_secret, enrolled_at, verified_at, revoked_at | TOTP secret protected with application/KMS-managed encryption; factor enrollment/removal audited. |
| mfa_recovery_codes | Global security | id, user_id, factor_id, code_hash, created_at, consumed_at, revoked_at | One-time recovery codes; store hashes only and allow each code once. |

**Identity rules**

- A verified email/mobile is globally unique after normalization, per accepted ADR-0007.
- Unverified identity challenges are not modeled as login identities; add a separate challenge table only when the registration/verification flow is selected.
- Store only a cryptographic password hash and a hash of the opaque session token.
- The browser never receives the stored session hash.
- Global authentication alone is insufficient: a tenant operation requires a valid active Membership and its permissions.
- OD-002 is resolved: authenticate globally first, auto-select a sole active Membership or require selection from the authenticated User's own active Memberships. The global-auth session remains restricted until selection and any role-required MFA is complete.

**Session-to-membership integrity:** use a composite reference so the selected membership is for the authenticated user; separately ensure the selected membership belongs to the selected tenant. The exact null-pair and revocation constraints will be specified with DDL after the conceptual model is approved.

### 3.2 Tenant and membership

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| tenants | Tenant root | id, display_name, status, created_at, updated_at | Created only after approval-gated company/initial-Owner verification. No public slug/login URL is required for MVP. |
| workspace_registration_requests | Platform-managed pre-tenant | id, company_legal_name, requested_workspace_name, initial_owner_email, optional initial_owner_mobile, requester_user_id (nullable), verification states, status, reviewed_at, created_tenant_id (nullable), safe verification reference | No tenant_id before approval. An approved request provisions the Tenant and initial Owner Membership; email verification alone does not activate a workspace. |
| memberships | Tenant-owned | id, tenant_id, user_id, status, joined_at, suspended_at, created_at, updated_at | FK to tenants and users. Unique (tenant_id, id), unique (tenant_id, user_id), and unique (user_id, id) candidate keys to support composite references. |
| invitations | Tenant-owned | id, tenant_id, target verified email, invited_by_membership_id, accepted_user_id (nullable), setup_token_hash, status, created_at, expires_at (24h), consumed_at, revoked_at | Verified email required. Token single-use/hash-only; resend invalidates prior unused invitation. Issuer Membership must belong to same Tenant. |

Membership is the authorization boundary for a person inside a company. Suspension of one Membership must not disable the User's other memberships.

One membership row per User per Tenant is the current baseline. Rejoin, deleted-member reactivation and retention behavior need to be decided with OD-010.

The Tenant must have at least one active Owner. A normal CHECK constraint cannot enforce a cross-row invariant such as "at least one active Owner exists." The eventual design needs a serialized application operation, transaction locking and/or a carefully reviewed database enforcement mechanism, plus concurrent tests. Do not rely on a UI check.

### 3.3 Authorization catalog and membership role assignment

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| role_catalog | Platform-managed | id, stable role_code, display_name, description, enabled | Initial presets: owner, admin, supervisor, agent, viewer. |
| permissions | Platform-managed | id, permission_code, description, enabled | Stable permission identifiers such as tickets.read and members.manage. |
| role_permissions | Platform-managed | role_id, permission_id | Unique (role_id, permission_id); defines preset grants. |
| membership_role_assignments | Tenant-owned | id, tenant_id, membership_id, role_id, assigned_by_membership_id, assigned_at, revoked_at | Membership and assigning Membership must belong to same Tenant; role comes from platform catalog. |

**Approved MVP role model:** one active platform preset per Membership; custom roles, multiple active roles and per-member allow/deny overrides are excluded. Owner may grant any preset including Owner/Admin. Admin may assign/manage Supervisor, Agent and Viewer only; Admin cannot grant Owner/Admin or edit the platform permission catalogue. Multiple active Owners are allowed, subject to the at-least-one-active-Owner invariant. The granular capability matrix remains a detailed design deliverable.

The API must apply default-deny authorization for every operation. RLS filters tenant rows; it does not replace permission or object-level authorization.

### 3.4 Tickets and assignment history

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| tickets | Tenant-owned | id, tenant_id, ticket_key (optional tenant-local display key), subject, body, status, created_by_membership_id, created_at, updated_at, closed_at (nullable) | Creator Membership must belong to same Tenant. Exact fields and status list depend on OD-007 and OD-010. |
| ticket_assignments | Tenant-owned | id, tenant_id, ticket_id, assigned_to_membership_id, assigned_by_membership_id, assigned_at, ended_at, assignment_reason (optional) | Ticket, assignee and assigner must all belong to same Tenant. Preserve history; one current assignment at most is a candidate invariant. |
| ticket_status_events | Tenant-owned, conditional | id, tenant_id, ticket_id, previous_status, new_status, actor_membership_id, occurred_at, reason (optional) | Separate lifecycle history is useful only if the audit event is not sufficient for the query/reporting need. Decide before physical schema freeze. |

MVP ticket intake is authenticated manual single-ticket entry. Exclude CSV/bulk import, public email intake, external integrations and customer-facing intake. Keep source/channel, requester/customer identity, external references and attachments out of the MVP unless a later approved journey requires them. OD-010's retention sub-gate still governs whether any future PII fields may be added.

AI department output is recommendation-only. Human review and explicit assignment are separate actions; assignment is performed by a human after review. No model-driven automatic assignment/reassignment is permitted. Owner/Admin/Supervisor are the MVP assign-capable roles; Agents process assigned tickets.

### 3.5 Classification and human review

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| model_versions | Platform-managed | id, version, artifact_digest, runtime_metadata, release_status, created_at | Immutable model release identity. No model binary is stored in Git or this table. |
| taxonomy_versions | Platform-managed | id, version, status, effective_at, created_at | Centrally managed versioned vocabulary; no tenant overrides in MVP. Actual catalogue values remain a separate review gate. |
| taxonomy_labels | Platform-managed | id, taxonomy_version_id, label_family (intent/urgency/department), stable_code, display_name, enabled | Unique code within taxonomy_version_id + label_family. Expose stable codes, not display labels as identifiers. |
| classification_attempts | Tenant-owned | id, tenant_id, ticket_id, attempt_number, status, model_version_id, taxonomy_version_id, requested_by_membership_id (nullable), started_at, finished_at, safe_error_code | Ticket and requester Membership must belong to same Tenant. Model/taxonomy versions are platform references. |
| prediction_snapshots | Tenant-owned | id, tenant_id, ticket_id, classification_attempt_id, model_version_id, taxonomy_version_id, output_schema_version, created_at | Must reference an attempt for the same Tenant/Ticket and the exact ModelVersion/TaxonomyVersion used by that attempt. Immutable after creation. |
| prediction_output_labels | Tenant-owned child | tenant_id, prediction_snapshot_id, taxonomy_version_id, label_family, taxonomy_label_id, raw_score (nullable) | One output per family. Intent and urgency each required for successful classification; department recommendation may be absent when no approved mapping exists. Taxonomy is platform-managed/versioned with no tenant overrides; actual label values remain pending. |
| human_reviews | Tenant-owned | id, tenant_id, ticket_id, prediction_snapshot_id, reviewer_membership_id, decision (accept/correct/override), reason (conditional), created_at | Prediction, Ticket and reviewer Membership must belong to same Tenant. Append-only decision history. |
| human_review_labels | Tenant-owned child | tenant_id, human_review_id, taxonomy_version_id, label_family, taxonomy_label_id | One reviewed output per family. Initial proposal retains the PredictionSnapshot taxonomy version; explicit taxonomy migration/re-mapping must be designed if review can use another version. |

**Immutability:** prediction snapshots and review decisions are append-only from the application perspective. Corrections create a HumanReview (and its reviewed labels); they do not update the original prediction. The runtime DB role should receive INSERT and SELECT only on immutable evidence tables, not UPDATE or DELETE, subject to reviewed retention/deletion procedures.

**Scores are not automatically calibrated confidence.** Preserve raw model scores with the model version and score semantics. Do not label a UI value as a calibrated probability unless model evaluation and calibration gates separately support that claim.

Inference failure creates/updates the ClassificationAttempt state and leaves the Ticket available for human handling; it does not require a successful PredictionSnapshot.

### 3.6 Audit and platform security

| Proposed table | Scope | Logical contents | Key relationships / constraints |
|---|---|---|---|
| tenant_audit_events | Tenant-owned | id, tenant_id, actor_membership_id (nullable for system actor), action_code, target_type, target_id, occurred_at, request_id, safe_metadata | Actor Membership must belong to same Tenant when non-null. Append-only from application perspective. |
| platform_security_events | Platform security | id, user_id (nullable), session_id (nullable), event_code, occurred_at, request_id, safe_metadata | Restricted global authentication/security events. Not visible through tenant reporting. |

Do not put passwords, session/reset tokens, secrets or full ticket bodies in audit metadata. Keep event payloads structured, minimal and schema-reviewed. A data-class retention/deletion schedule is mandatory before production; concrete periods/triggers and privacy/legal review remain pending under OD-010.

## 4. Tenant-aware key and foreign-key convention

For every tenant-owned parent table, include:

- A primary identifier (UUID candidate).
- A non-null tenant_id.
- A candidate unique key on (tenant_id, id), even when id is globally unique, so child tables can use tenant-aware foreign keys.

A child relation must reference tenant-owned parents using the pair (tenant_id, parent_id), not parent_id alone.

For Membership references, use (tenant_id, membership_id). For relationships that must also prove a User identity, add the User identifier to the candidate key and reference the full pair.

**Examples of invariants to encode in the later DDL:**

1. Ticket creator belongs to the same Tenant as the Ticket.
2. Assignment Ticket, assignee Membership and assigning Membership all share one Tenant.
3. ClassificationAttempt Ticket and requesting Membership share one Tenant.
4. PredictionSnapshot references the same Tenant/Ticket/attempt and model/taxonomy version as its ClassificationAttempt.
5. HumanReview Ticket, PredictionSnapshot and reviewer Membership all share one Tenant.
6. TenantAuditEvent actor Membership, when present, belongs to that Tenant.
7. Session active Membership belongs to its authenticated User and selected Tenant.

Composite FK enforcement is the primary relational guard against cross-tenant references. Application validation remains mandatory for clear errors and authorization semantics.

## 5. Row-Level Security strategy

### 5.1 Tables in scope

Enable RLS on every tenant-owned table, including future tenant-owned tables introduced after the MVP. Initial candidates:

- memberships and invitations;
- membership_role_assignments;
- tickets, ticket_assignments and ticket_status_events (if retained);
- classification_attempts, prediction_snapshots and their label children;
- human_reviews and human_review_labels;
- tenant_audit_events.

The Tenant root table requires a separate policy design because it is the tenant registry, and the global identity/session and platform catalog tables do not use tenant_id in the same way. Do not apply one generic policy to all tables without classifying their ownership.

### 5.2 Runtime tenant context

The application must derive tenant_id from the authenticated server-side session and an active Membership. Never accept a browser-provided tenant_id as authority.

For each tenant-scoped unit of work:

1. Authenticate the opaque session using the global identity/security path.
2. Resolve and validate the active Membership and its Tenant.
3. Begin a database transaction.
4. Set a transaction-local tenant context (for example, a custom PostgreSQL setting via set_config with transaction-local scope).
5. Perform queries using tenant-scoped repositories; keep tenant_id in explicit query predicates as well.
6. Commit or roll back the transaction.
7. Let transaction end clear the local context before the connection returns to the pool.

Missing tenant context must yield no accessible tenant rows (default deny), not a global fallback. Do not set a session-level tenant variable on a pooled connection.

### 5.3 Policy shape

For tenant-owned rows, the logical policy must require:

- the row's tenant_id equals the transaction-local tenant context;
- both visibility and write checks enforce the same tenant boundary;
- INSERT and UPDATE cannot create or move a row into another Tenant;
- missing or null tenant context denies access.

Define explicit command policies (SELECT, INSERT, UPDATE, DELETE) or a reviewed ALL policy with USING and WITH CHECK semantics. Keep policies small, consistent and generated/tested for every tenant-owned table. Do not rely on a permissive policy added later to accidentally widen access; review how multiple policies are combined.

PostgreSQL RLS uses USING to filter existing rows and WITH CHECK to validate rows being inserted/updated; an RLS-enabled table with no applicable policy is default-deny. These behaviors must be considered when writing each policy. See the official PostgreSQL CREATE POLICY documentation: https://www.postgresql.org/docs/18/sql-createpolicy.html

### 5.4 Role and owner separation

Use separate database principals:

| Principal | Purpose | Required restrictions |
|---|---|---|
| schema_owner / migration_owner | Owns schema objects and applies reviewed Alembic migrations | Not used by the API process; credentials restricted to deployment/migration workflow. |
| app_runtime | Normal FastAPI request processing | Not superuser, not BYPASSRLS, not table owner; no DDL, TRUNCATE, ownership or role-management privileges; only required CRUD and sequence/function access. |
| security_reader (conditional) | Restricted platform security review | Not used by tenant users or the general request path. |
| backup_operator (operational) | Controlled backup/restore | Separate operational controls; not an application connection identity. |

Where table ownership or maintenance needs require owner privileges, keep them out of the runtime pool. Enable and consider FORCE ROW LEVEL SECURITY on tenant tables so the table owner is subject to policy during ordinary access, but note that superusers and BYPASSRLS roles still bypass RLS. PostgreSQL documents these exceptions: https://www.postgresql.org/docs/18/ddl-rowsecurity.html

Grant the runtime role only necessary table and column privileges. RLS is additional to ordinary SQL privileges: it does not grant SELECT/INSERT/UPDATE/DELETE by itself. Explicitly withhold TRUNCATE and schema/role/ownership privileges from app_runtime.

### 5.5 Critical RLS limitation

A transaction-local custom setting is context supplied by the application. It is not an independent proof of the end-user's identity. A runtime role that can set an arbitrary tenant context must not be treated as protected against arbitrary SQL execution under that role.

Therefore:

- RLS is defense in depth against omitted tenant predicates, accidental broad ORM queries and many classes of application mistakes.
- RLS does not make SQL injection safe and does not replace parameterized queries, input validation, least privilege or code review.
- A compromise that permits arbitrary SQL as app_runtime may be able to alter a custom tenant setting; threat-model and test this explicitly.
- Keep app_runtime's database privileges narrow and prevent untrusted SQL execution.
- If the product threat model requires stronger isolation against a fully compromised application DB session, evaluate a different trust boundary (for example dedicated tenant databases or separately authenticated database identities) in a new ADR. That is not selected in the current MVP architecture.

This limitation must remain visible in the Stage 1.3 threat model; do not describe a GUC-based RLS policy as a hard security boundary against arbitrary SQL execution.

## 6. Transaction and connection-pool lifecycle

One tenant-scoped request must be one well-defined transaction/unit of work where practicable.

- Resolve authenticated User and active Membership before tenant operations.
- Begin a transaction and set transaction-local context before tenant queries.
- Avoid ORM lazy loads or background callbacks that execute after the context transaction has ended.
- Do not allow a request to switch tenant context mid-transaction.
- On rollback, context must end with the transaction.
- Test connection reuse by performing a Tenant A transaction then a Tenant B transaction on the same pooled connection and verifying no context carries over.
- Do not run tenant-scoped SQL from startup hooks or unscoped scheduled jobs.
- No background queue is approved yet; any future worker must obtain a tenant scope from an authorized job envelope and revalidate it before execution.

Global authentication lookups that precede tenant selection should be limited to global identity/session tables and run with the minimum privileges required. Do not expose a broad "all tenants" query to normal tenant endpoints.

## 7. Index and uniqueness strategy

Logical indexes to consider after table/field approval:

- Global verified identity lookup: unique (identity_type, normalized_value) among verified identities.
- Membership lookup: unique (tenant_id, user_id), plus indexes for (tenant_id, status) and (user_id, status) where needed.
- Tenant query paths: B-tree indexes beginning with tenant_id for common ticket lists and foreign-key lookups.
- Ticket queues: candidate composite indexes over tenant_id, status and a stable sort key; exact ordering and filters depend on UI requirements.
- Assignment history: (tenant_id, ticket_id, assigned_at); partial unique index for one active assignment only if the business rule is approved.
- Classification history: (tenant_id, ticket_id, created_at) and (tenant_id, status, created_at) as query patterns require.
- Prediction/review lookups: tenant_id with ticket_id and creation time.
- Audit browsing: (tenant_id, occurred_at) and action/target indexes only where authorized reports need them.

Do not index every column. Confirm each index against the API query inventory and EXPLAIN plans. For unique constraints, consider whether error behavior could reveal the existence of another tenant's data; global identity uniqueness is intentionally global by ADR-0007, but API errors should not expose account membership or tenant details.

## 8. Deletion, retention and immutable records

OD-010's retention governance approach is approved, but concrete periods/triggers remain unresolved. Therefore:

- No retention duration is assumed in this design.
- No automatic hard-delete cascade is approved for tickets, reviews or audit.
- Referential actions must be selected with the data-lifecycle policy; default toward restrictive deletes until behavior is approved.
- Credential/session revocation and user access suspension must be distinguishable from deleting a global User.
- Prediction and HumanReview immutability is an application/database privilege rule, not a promise that data can never be removed. A legally required deletion/retention process still needs approved policy.
- Audit and security events must not become a hidden permanent store of ticket PII.

## 9. Security test matrix for the database layer

| Test ID | Scenario | Expected outcome |
|---|---|---|
| DBSEC-001 | No tenant context; SELECT from tenant table | No tenant rows visible (default deny). |
| DBSEC-002 | No tenant context; INSERT/UPDATE tenant row | Rejected. |
| DBSEC-003 | Tenant A context reads Tenant B ticket ID | No row visible; endpoint returns a non-disclosing not-found/forbidden behavior as defined by API contract. |
| DBSEC-004 | Tenant A inserts a ticket with Tenant B membership as creator | Composite FK or application validation rejects it. |
| DBSEC-005 | Tenant A updates tenant_id to Tenant B | WITH CHECK rejects it. |
| DBSEC-006 | Tenant A assigns a Tenant B Membership to a Tenant A ticket | Composite FK rejects it. |
| DBSEC-007 | Tenant A creates a PredictionSnapshot referencing Tenant B attempt/ticket | Composite FK rejects it. |
| DBSEC-008 | Tenant A writes a HumanReview referencing another tenant's prediction or reviewer | Composite FK rejects it. |
| DBSEC-009 | Pooled connection handles A, commits, then handles B | B sees only B; no leaked tenant context. |
| DBSEC-010 | Transaction rolls back after setting tenant context | Context is absent in the next transaction. |
| DBSEC-011 | app_runtime attempts DDL, TRUNCATE, role change or table ownership change | Permission denied. |
| DBSEC-012 | app_runtime queries tenant tables as table owner or BYPASSRLS | Not possible by role design; tests inspect role attributes and table ownership. |
| DBSEC-013 | Invalid/empty tenant context value | Access fails closed; never falls back to unrestricted query. |
| DBSEC-014 | Arbitrary-SQL threat simulation sets another tenant context | Demonstrates the documented custom-setting limitation; informs the residual-risk decision rather than claiming RLS prevents it. |
| DBSEC-015 | Runtime tries to UPDATE/DELETE immutable PredictionSnapshot or HumanReview | Permission denied except approved retention/deletion process. |
| DBSEC-016 | Two concurrent requests attempt to remove/suspend final Owners | At least one operation is rejected; tenant retains an active Owner. |
| DBSEC-017 | Ticket creation and audit append occur as one business transaction | Either both commit or neither does for actions requiring atomic audit. |

Tests must run against PostgreSQL, not only SQLite, because RLS, role attributes, transaction-local settings and composite constraints are PostgreSQL-specific.

## 10. Remaining detailed design gates affecting the physical schema

| Decision | Approved policy | Remaining physical-schema consequence |
|---|---|---|
| OD-009 taxonomy | Platform-managed versioned taxonomy, no tenant overrides, separate intent/urgency/department families; successful prediction requires intent and urgency; department may be absent. | Actual labels, department mapping, catalogue ownership and effective version remain pending separate approval. |
| OD-010 retention/deletion | Data-class retention/deletion schedule mandatory before production; no universal duration assumed. | Exact durations/triggers, FK deletion/anonymization, legal holds, audit retention, backups/exports and purge workflow remain pending. |

## 11. Stage 1.3.2 review checklist

- [x] Owner accepts the proposed logical table catalogue as a baseline, subject to the decision-dependent tables/fields called out in this document.
- [x] Owner accepts global versus tenant-owned table classification.
- [x] Owner accepts composite-key and tenant-aware foreign-key conventions.
- [x] Owner accepts the session-to-membership integrity proposal as the target integrity rule; exact DDL remains gated.
- [x] Owner accepts one active preset role per Membership; custom roles, multiple roles and per-member overrides are excluded. Owner/Admin grant boundaries and multiple-Owner behavior follow SIQ-DEC-001.
- [x] Owner accepts the RLS transaction-local context and its documented limitations.
- [x] Owner accepts the database role separation and privilege model.
- [x] Owner accepts immutable prediction/review storage as the logical baseline.
- [x] Owner accepts the PostgreSQL security test matrix as the test-design baseline.
- [x] Owner-approved OD-001/002/004/005/006/007/008/012 dispositions are reflected; OD-009 catalogue values and OD-010 concrete retention schedule remain explicit sub-gates.

## 12. Approval and next step

The owner approved SIQ-DB-001 as the logical PostgreSQL baseline on 2026-12-25. This version incorporates the later approved MVP product decisions. It establishes global/tenant/platform ownership, role and onboarding policy direction, session/MFA security concepts, manual ticket intake, human-confirmed assignment and PostgreSQL/RLS boundaries. SIQ-PHYS-001 v0.1.3 is the follow-on physical-specification draft.

OD-009 actual taxonomy values and OD-010 concrete retention periods/privacy review remain pending. Other MVP policy choices listed in SIQ-DEC-001 are approved and should be carried into dependent schema/API designs.

## Approval record

- **Owner approval:** 2026-12-25.
- **Approved scope:** Logical PostgreSQL entities/table catalogue, ownership, tenant-aware relationship conventions, RLS design principles and database test strategy.
- **Accepted MVP simplification:** One active preset role per Membership; multi-role, custom tenant roles and per-member permission overrides are not part of this baseline.
- **Not approved:** Executable DDL, final column SQL types, Alembic migrations, SQLAlchemy models, DB connection implementation or production rollout.
- **Next step:** Review SIQ-PHYS-001 version 0.1.3 against the new onboarding, setup-link, ownership and MFA requirements; then finalize API contracts and the remaining taxonomy/retention sub-gates.

## 13. Technical references

- PostgreSQL 18 — CREATE POLICY: https://www.postgresql.org/docs/18/sql-createpolicy.html
- PostgreSQL 18 — Row Security: https://www.postgresql.org/docs/18/ddl-rowsecurity.html
- PostgreSQL 18 — ALTER TABLE and FORCE ROW LEVEL SECURITY: https://www.postgresql.org/docs/18/sql-altertable.html

