# SupportIQ — System Architecture

**Document ID:** SIQ-ARCH-001  
**Version:** 0.1.0  
**Status:** Approved architecture baseline — Stage 1.3 database/API contracts remain gated  
**Related PRD:** [SIQ-PRD-001](../product/PRD.md)  
**Stage:** 1.2 — System Architecture  
**Last updated:** 2026-12-25  
**Branch:** `stage1/product-architecture-2026-12-24`

> The owner approved this architecture baseline and all eight ADRs on 2026-12-25. This approval authorizes Stage 1.3 detailed design only. It does not approve final database tables, migrations, API contracts, production deployment, model release or feature implementation.

## 1. Architecture goals

The architecture must:

1. Enforce tenant isolation as a backend and database invariant.
2. Keep authentication, authorization, and audit behavior centralized and testable.
3. Separate support-ticket business workflows from ML model execution.
4. Preserve human review and the distinction between model output and a human decision.
5. Start with a small operational footprint suitable for a first SaaS release.
6. Permit later scaling of inference and background work without redesigning core domain boundaries.
7. Keep the existing prototype isolated as a reference until its data and model governance gates are passed.

## 2. Proposed high-level design

**Recommended starting pattern:** a modular monolith for the core application API, with a separately deployable internal inference service. This keeps business transactions and tenant authorization simple while allowing ML dependencies and resource consumption to be isolated.

### 2.1 Logical components

| Component | Responsibility | Proposed runtime |
|---|---|---|
| Web client | Workspace UI, ticket queues, user admin, review screens | React + TypeScript SPA |
| Edge/reverse proxy | TLS termination, same-origin routing, request size/rate limits | Managed ingress in production; lightweight proxy locally |
| Application API | Authentication, memberships, RBAC, tenant scope, ticket domain, audit, dashboard queries | FastAPI modular monolith |
| Inference service | Model loading, preprocessing, prediction, model/version metadata | Separate internal Python service/container |
| Primary database | Tenants, identities, memberships, roles, tickets, predictions, reviews, audit records | PostgreSQL |
| Background execution | Long-running imports, bulk processing, report generation, retryable operations | Deferred; add worker/queue only when a concrete MVP use case requires it |
| Object storage | Attachments and larger exports | Deferred; private object storage when attachments/export are approved |

### 2.2 System context

```mermaid
flowchart LR
    Owner[Company Owner]
    Admin[Admin / Supervisor]
    Agent[Support Agent]
    Viewer[Viewer]
    Browser[SupportIQ Web App]
    API[SupportIQ Application API]
    DB[(PostgreSQL)]
    ML[Internal ML Inference Service]
    Owner --> Browser
    Admin --> Browser
    Agent --> Browser
    Viewer --> Browser
    Browser -->|HTTPS / same origin| API
    API -->|Tenant-scoped transactions| DB
    API -->|Internal authenticated request| ML
    ML -->|Model result and version| API
```

### 2.3 Container architecture

```mermaid
flowchart TB
    subgraph Client
      SPA[React + TypeScript SPA]
    end
    subgraph Edge
      Proxy[Reverse Proxy / TLS / Rate Limits]
    end
    subgraph Application
      Auth[Identity and Session Module]
      Tenant[Tenant Context and RBAC]
      Ticket[Ticket and Triage Module]
      Review[Human Review Module]
      Audit[Audit Module]
      Reporting[Dashboard / Reporting Module]
    end
    subgraph ML
      Infer[Internal Inference API]
      Model[Versioned Model Runtime]
    end
    DB[(PostgreSQL)]
    SPA --> Proxy
    Proxy --> SPA
    Proxy --> Auth
    Auth --> Tenant
    Tenant --> Ticket
    Tenant --> Review
    Tenant --> Audit
    Tenant --> Reporting
    Ticket --> Infer
    Infer --> Model
    Auth --> DB
    Tenant --> DB
    Ticket --> DB
    Review --> DB
    Audit --> DB
    Reporting --> DB
```

The diagram is logical. The modules can initially run in one API process and one database. They are not separate microservices.

## 3. Core application boundaries

The FastAPI application is proposed as a modular monolith with explicit internal module boundaries:

- **identity:** credentials, identity verification, sessions, password lifecycle.
- **tenancy:** workspace lifecycle, tenant context, memberships and workspace status.
- **authorization:** permission catalog, role presets, role grants and policy evaluation.
- **tickets:** ticket creation, status, assignment, queues and tenant-scoped retrieval.
- **classification:** inference orchestration and immutable prediction snapshots.
- **review:** human acceptance, correction, override and reason capture.
- **audit:** append-only business/security activity records.
- **reporting:** tenant-scoped aggregates and dashboards.
- **platform:** configuration, health checks, observability, error mapping and shared infrastructure adapters.

Modules should own their business rules and repositories. Cross-module access should occur through explicit application services/interfaces, not arbitrary imports of another module's database models.

## 4. Identity, membership and tenant resolution

### 4.1 Accepted identity model — ADR-0007

Recommended design: separate a global login identity from a tenant membership.

- A **User** represents a person and their verified login identities.
- A **Tenant** represents one company workspace.
- A **Membership** links a User to a Tenant and stores that member's tenant-specific status and role.
- One person may have memberships in more than one tenant.
- Roles and permissions are evaluated in the active membership context, not globally.

This model makes cross-company membership possible without duplicating credentials. ADR-0007 is accepted and resolves OD-003. OD-002 is now resolved: authenticate globally first, then select the only active Membership or choose among the User's active Memberships.

### 4.2 Approved target login flow

1. `POST /auth/login` validates the global verified email/mobile and password and creates a restricted global-auth session.
2. If the User has one active Membership, the server selects it automatically. If multiple exist, `GET /auth/workspaces` returns only the User's active Memberships and the user selects one by Membership reference.
3. The selected role is checked. Owner/Admin requires TOTP MFA before tenant-scoped access; until verified, the session remains restricted to account-security routes.
4. After selection and any required MFA, the server stores the active Membership/Tenant context in the opaque server-side session.
5. Browser-supplied tenant IDs are never authority. No public workspace slug or tenant-specific login URL is required in the MVP.

## 5. Authorization and RBAC

### 5.1 Proposed model

Authorization is a policy evaluation over:

- authenticated user;
- active tenant membership;
- role assigned to that membership;
- permissions attached to the role;
- approved preset role assigned to the active Membership;
- resource tenant/team/ownership scope.

Suggested core concepts:

- `Permission`: stable code such as `tickets.read`, `tickets.assign`, `tickets.review`, `members.manage`, `roles.manage`, `audit.read`.
- `Role`: one of the five fixed platform presets (Owner, Admin, Supervisor, Agent, Viewer).
- `RolePermission`: platform-managed permission grant.
- `MembershipRole`: one active preset role assigned to a Membership. Custom roles, multi-role composition and per-member allow/deny overrides are excluded.

Default is deny. The API checks permission and resource scope for every operation. UI visibility is only a convenience, never the security boundary.

### 5.2 Owner invariants

- A tenant must always have at least one active Owner.
- Multiple active Owners are permitted, but every Tenant must retain at least one active Owner.
- Only an active Owner may grant or revoke the Owner preset. Transfer grants the successor Owner and verifies active status before demoting the outgoing Owner.
- Every operation that can remove/demote/suspend an Owner locks the Tenant root row and re-checks the invariant in the transaction.
- Admin may manage only Supervisor/Agent/Viewer and cannot grant Owner/Admin or alter platform permission definitions.
- Platform recovery is a separate strongly verified and audited process, not a tenant-user endpoint.
- SupportIQ platform operators (if introduced) are not tenant Owners and require a separately audited support-access model.

The exact role/permission matrix is a Stage 1.3/authorization design deliverable, not frozen here.

## 6. Tenant isolation and data access

### 6.1 Proposed shared-database model

For the initial SaaS footprint, use one PostgreSQL database and shared tables with a non-null `tenant_id` on tenant-owned rows.

Required controls:

1. Every tenant-owned row stores a tenant identifier.
2. Repository methods require an explicit server-derived tenant context.
3. Foreign keys and unique constraints include tenant identity where needed to prevent cross-tenant references.
4. Application services reject cross-tenant references before mutation.
5. PostgreSQL Row-Level Security (RLS) is proposed as defence in depth for tenant-owned tables.
6. Tenant context is set transaction-locally for each database transaction; pooled connections must not retain one request's tenant context for another request.
7. Application runtime database role must not be a superuser, table owner with RLS bypass, or otherwise bypass RLS.
8. Background tasks, scheduled jobs, exports and inference callbacks must carry an explicit tenant scope and revalidate it.
9. Tests must attempt cross-tenant reads, writes, updates, deletes, joins, exports and identifier substitution.

RLS does not replace application authorization; both layers are required. The exact policies and migration approach will be specified in Stage 1.3.

### 6.2 Data classes

| Data | Scope | Notes |
|---|---|---|
| User identity and login credentials | Global identity/security domain | Minimize PII; never store raw credentials |
| Membership, roles and workspace settings | Tenant | Tenant-specific authorization |
| Tickets and attachments | Tenant | Strict tenant scoping and retention policy |
| Predictions and reviews | Tenant | Preserve model output and human decision separately |
| Audit events | Tenant plus platform-security context where required | Restrict access and avoid secrets/ticket-body leakage |
| Taxonomy/model metadata | Platform-managed versioned configuration | Tenant overrides require explicit design |

## 7. Authentication and browser security

**Approved approach:** opaque, server-side sessions delivered in secure cookies for the first-party web app, with TOTP MFA required for Owner/Admin Membership access before production.

- Store only a cryptographic hash of the session token server-side.
- Use `HttpOnly`, `Secure`, and an appropriate `SameSite` cookie policy.
- Use CSRF protection for state-changing cookie-authenticated requests.
- Prefer same-origin web/API routing so browser credential policy remains straightforward.
- Rotate session tokens on login and privilege changes.
- Revoke sessions on logout, password change, account suspension and security-sensitive credential reset.
- Rate-limit login, password reset and account activation.
- Use a modern password hashing scheme (Argon2id is the proposal, subject to implementation review).
- Do not store session tokens or passwords in browser localStorage/sessionStorage.
- Audit authentication, MFA enrollment/removal/recovery and administrative security events without recording credentials.
- Require TOTP MFA for Owner/Admin; make MFA optional for Supervisor/Agent/Viewer. Store TOTP secrets encrypted at rest with an application/KMS-managed key and recovery codes as hashes only.
- Use verified-email, single-use account-setup links with a 24-hour expiry; resending invalidates previous unused setup links. Password reset remains separate and uses equivalent one-time hash-only token protection.
- Enterprise SSO/SAML/OIDC is deferred beyond MVP.

## 8. Ticket and ML inference flow

### 8.1 Proposed synchronous single-ticket flow

```mermaid
sequenceDiagram
    actor Agent
    participant Web as Web Client
    participant API as Application API
    participant DB as PostgreSQL
    participant ML as Inference Service

    Agent->>Web: Submit ticket
    Web->>API: POST /api/v1/tickets
    API->>API: Authenticate and authorize
    API->>DB: Create tenant-scoped ticket
    DB-->>API: Ticket ID
    API->>ML: Classify text + taxonomy version
    ML->>ML: Validate input and run model
    ML-->>API: Intent, urgency, routing, model version
    API->>DB: Store immutable prediction snapshot
    API->>DB: Set review-required state as applicable
    API-->>Web: Ticket + prediction + review state
    Web-->>Agent: Display result and review action
```

### 8.2 Inference safety

- Inference service is internal-only; it is not exposed directly to browsers.
- API sends only the minimum required ticket text and versioned taxonomy context.
- Requests carry a tenant-scoped correlation ID; the model service does not make tenant authorization decisions.
- Model response is validated against known taxonomy values and schema before persistence.
- API persists a prediction snapshot linked to ticket, model version and taxonomy version.
- A human review/override is stored separately; never overwrite the original model output.
- Timeout, unavailable model, invalid response, or unsupported class must result in a recoverable `needs_review` or `unclassified` state, not ticket loss.
- Confidence is not shown as calibrated probability unless calibration has been tested and approved.
- No feedback is automatically promoted to training data.

### 8.3 Why separate inference from the API?

The inference runtime has different dependencies, memory behavior and scaling needs from account/ticket CRUD. A separate container boundary protects the API from model initialization and resource spikes and permits later CPU/GPU-specific deployment. It remains in the same repository and can share typed internal contracts.

For the first local development setup, inference may run on CPU. Hardware-specific optimizations and GPU deployment are operational decisions, not assumptions for correctness.

## 9. API design principles

- Prefix public application endpoints with `/api/v1`.
- Use REST resources and consistent HTTP semantics.
- Publish OpenAPI from FastAPI and keep request/response schemas typed.
- Use a consistent error envelope with stable error codes and correlation IDs.
- Validate input at the API boundary and again at trust boundaries between services.
- Derive user, tenant and permissions from authenticated server context.
- Do not accept a client-supplied `tenant_id` as proof of access.
- Enforce pagination limits, request body limits, rate limits and explicit filtering.
- Use idempotency keys for future retry-prone creation/import operations where needed.
- Keep ML inference contracts internal and versioned separately from public CRUD endpoints.

Candidate route families (not frozen contracts):

| Route family | Purpose |
|---|---|
| `/auth/*` | Login, logout, current session, password change/reset |
| `/workspaces/*` | Workspace registration, profile and settings |
| `/members/*` | Tenant membership and account administration |
| `/roles/*` and `/permissions/*` | Role presets and permission administration |
| `/tickets/*` | Ticket intake, queues, assignment and status |
| `/tickets/{id}/predictions/*` | Prediction history and current model result |
| `/tickets/{id}/reviews/*` | Human acceptance/correction/override |
| `/audit-events/*` | Authorized audit access |
| `/dashboard/*` | Tenant-scoped summary and operational metrics |

## 10. Data and infrastructure architecture

### 10.1 Initial local development topology

Proposed Docker Compose services:

- `web`: React/Vite development container.
- `api`: FastAPI application.
- `inference`: internal ML inference container.
- `db`: PostgreSQL.
- optional `proxy`: same-origin routing for browser auth and API.

Avoid adding Redis, Kafka, Celery or a separate event broker until a confirmed use case requires durable asynchronous processing. For bulk imports/reporting later, add a worker and queue through a dedicated ADR.

### 10.2 Production topology (conceptual)

- Static SPA delivered through CDN/managed frontend hosting or the same-origin reverse proxy.
- FastAPI application containers behind managed HTTPS ingress.
- Internal inference deployment with restricted network access and independent resource limits.
- Managed PostgreSQL with automated backups, restore tests, encryption and restricted credentials.
- Secret manager for database credentials, cookie keys and internal-service credentials.
- Centralized metrics, logs and traces with PII redaction.
- Private object storage for attachments if enabled.
- CI builds immutable images and runs migrations as a controlled release step.

No cloud provider is selected in this architecture draft.

## 11. Reliability and failure behavior

| Failure | Required behavior |
|---|---|
| Inference service timeout/unavailable | Save ticket; mark classification pending/needs-review; allow retry or manual triage |
| Database unavailable | Fail closed; do not fake a successful mutation |
| Invalid model taxonomy output | Reject prediction; keep ticket available for human review |
| Session revoked/expired | Return unauthenticated response; require re-authentication |
| Permission removed during active session | Re-evaluate permissions on each request or use short, invalidatable authorization cache |
| Tenant context missing | Reject the request; never fall back to a global query |
| Audit persistence failure for a critical security action | Fail the operation or use a transaction/outbox strategy so the action cannot silently proceed unaudited |

## 12. Observability and operations

- Structured logs with request/correlation ID, service, route, duration and outcome.
- Do not log passwords, cookies, session tokens, raw secrets, or full ticket bodies by default.
- Metrics for API latency/error rates, database pool health, inference latency/timeouts, queue depth (if later introduced), and review backlog.
- Trace correlation across API and inference boundaries.
- Health endpoints must distinguish liveness from readiness.
- Model version and taxonomy version appear in prediction/audit metadata.
- Backup/restore exercises and retention enforcement are production-readiness gates.

## 13. Architecture threat model and security test strategy

### 13.1 Assets and trust boundaries

**Primary assets:** tenant ticket content and attachments; user identities and credentials; sessions; tenant memberships, roles and permissions; immutable predictions and human reviews; audit records; model/taxonomy versions; application secrets and database credentials.

**Trust boundaries:**

- The browser and user-supplied request data are untrusted.
- The public edge/reverse proxy is the boundary into the application network.
- The application API is the policy-enforcement point for authentication, tenant context and authorization.
- PostgreSQL is a separate trust boundary; the runtime application role is deliberately less privileged than the migration/owner role.
- The inference service is an internal service boundary and is not directly reachable from the browser.
- Any future worker, object storage or reporting export path is a separate boundary and must carry/revalidate tenant scope.

### 13.2 Architecture-level threat scenarios and controls

| Threat scenario | Required design control |
|---|---|
| Tenant spoofing or insecure direct object reference | Derive tenant context from the authenticated server-side session; require active membership; never trust a client-selected tenant ID as authorization. |
| Missing tenant filter or cross-tenant relationship | Tenant-scoped repositories, tenant-aware foreign keys/uniqueness, PostgreSQL RLS, and negative cross-tenant tests. |
| Tenant context leaks through pooled DB connections | Transaction-local tenant context, cleanup at transaction end, runtime role without RLS bypass, and pooled-connection isolation tests. |
| Session theft, fixation, CSRF or credential guessing | Opaque server-side sessions, hashed tokens, Secure/HttpOnly/SameSite cookies, CSRF protection, rotation/revocation and rate limits. |
| Privilege escalation or removal of the last Owner | Default-deny permission checks on the API, server-enforced role scope, Owner invariants and audited ownership changes. |
| Malformed or adversarial ticket input / invalid model output | Request size and schema validation, bounded inference calls, response-schema validation, safe failure state and human review. |
| Inference service exposure or unnecessary data disclosure | Private service networking, service authentication, no browser access, minimum required ticket payload, and no inference authorization decisions. |
| Sensitive ticket data or credentials exposed through logs/telemetry | Redaction, data minimization, no credential/token logging, and an approved retention/deletion policy before production. |
| Background work executes outside the originating tenant's authority | Any future job must carry an explicit tenant context, revalidate membership/authorization and be idempotent/audited. |

These scenarios and controls are a proposed threat baseline derived from the accepted architecture. They must be reviewed against the final routes, schema, infrastructure and deployment during Stage 1.3. Concrete control details and tests are not approved for implementation until the Stage 1.3 exit gate.

### 13.3 Security test strategy

Architecture-level test categories:

- Tenant A cannot list, read, edit, delete, export or infer on Tenant B resources.
- IDs supplied from another tenant do not bypass scope.
- RLS remains effective under pooled connections and transaction rollback.
- No cross-tenant foreign key can be created.
- Agent cannot grant Admin/Owner permissions or invoke admin-only endpoints.
- Last Owner cannot be removed or demoted without a verified transfer.
- First-login restricted session cannot reach normal ticket/admin endpoints.
- CSRF, session fixation, session revocation and brute-force/rate-limit tests.
- Inference response schema/taxonomy validation and failure fallback.
- Review audit preserves original prediction and human correction.

## 14. Accepted architecture decision records

All eight ADRs below were approved by the owner on 2026-12-25. Detailed implementation contracts remain Stage 1.3 deliverables.

| ADR | Accepted decision |
|---|---|---|
| [ADR-0001](decisions/ADR-0001-modular-monolith.md) | Modular monolith for the core API |
| [ADR-0002](decisions/ADR-0002-frontend-spa.md) | React/TypeScript SPA |
| [ADR-0003](decisions/ADR-0003-postgresql.md) | PostgreSQL + SQLAlchemy + Alembic |
| [ADR-0004](decisions/ADR-0004-tenant-isolation.md) | Shared DB/schema, tenant keys, composite constraints and RLS |
| [ADR-0005](decisions/ADR-0005-browser-authentication.md) | Opaque server-side sessions in secure cookies |
| [ADR-0006](decisions/ADR-0006-inference-boundary.md) | Separate internal inference container |
| [ADR-0007](decisions/ADR-0007-identity-membership.md) | Global identity plus tenant memberships; OD-002 authenticate-first-then-select flow resolved in Stage 1.3 |
| [ADR-0008](decisions/ADR-0008-async-processing.md) | Defer broker/worker until a concrete need exists |

## 15. PRD product-decision disposition after Stage 1.3 owner approval

The owner approved SIQ-DP-001 on 2026-12-25. SIQ-DEC-001 is the authoritative record. OD-001/002/004/005/006/007/008/012 are resolved for the MVP. OD-009 taxonomy governance is approved but actual label values/mappings remain pending. OD-010's data-class retention schedule is mandatory but its concrete periods/triggers and applicable privacy/legal review remain production blockers.

- OD-001: approval-gated company registration; verify company and initial Owner before activation; no public member self-signup.
- OD-002: authenticate first, then auto-select a sole active Membership or choose among the User's active Memberships.
- OD-004: fixed platform role catalogue; Owner can grant all presets; Admin cannot grant Owner/Admin; no custom roles or per-member overrides.
- OD-005: multiple active Owners allowed; at least one must remain; Owner transfer is audited and successor-first.
- OD-006: verified-email 24-hour single-use setup links; reset tokens separate and hash-only.
- OD-007: manual single-ticket intake only.
- OD-008: AI recommendation-only; human review and explicit assignment are separate; no automatic assignment.
- OD-009: central versioned taxonomy with no tenant overrides; actual label catalogue pending review.
- OD-010: data-class retention schedule required before production; concrete periods/legal review pending.
- OD-012: TOTP MFA required for Owner/Admin before production; enterprise SSO deferred.

OD-003 remains resolved by ADR-0007 and OD-011 remains cross-tenant model-improvement training OFF by default.

## 16. Stage 1.2 acceptance criteria

- [x] Owner approves the modular monolith and service boundaries.
- [x] Owner approves frontend and deployment boundaries.
- [x] Tenant identity model is accepted; OD-002 login discovery is resolved as authenticate-first-then-select from the User's active Memberships.
- [x] Tenant isolation approach (application scoping, database constraints, RLS) is accepted.
- [x] Opaque server-side session model is accepted; Owner/Admin TOTP MFA is required for production and enterprise SSO is deferred beyond MVP.
- [x] Inference boundary and failure behavior are accepted.
- [x] Async processing is deferred until a concrete durable-workflow need exists.
- [x] Remaining PRD open decisions are assigned to Stage 1.3 with explicit dispositions.
- [x] Architecture security test categories are accepted; detailed threat-model validation against the Stage 1.3 schema, routes and infrastructure is deferred to Stage 1.3.
- [x] Stage 1.3 database/API design scope is agreed.

Approval of the architecture does not approve the final table schema, RLS policies, migration scripts or API request/response contracts. Those remain Stage 1.3 deliverables.

## 17. Architecture approval record

| Field | Value |
|---|---|
| Document | SIQ-ARCH-001 |
| Approved status | Approved architecture baseline |
| Owner approval date | 2026-12-25 |
| ADRs accepted | ADR-0001 through ADR-0008 |
| Next stage | Stage 1.3 — Database Model and API Contract Design |
| Implementation authorization | Not granted; design work only |

