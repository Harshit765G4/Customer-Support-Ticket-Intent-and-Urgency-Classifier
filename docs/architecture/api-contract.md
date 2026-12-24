# SupportIQ — API Contract and Route Inventory

**Document ID:** SIQ-API-001  
**Version:** 0.1.0  
**Status:** Approved logical API baseline — decision-dependent routes and final schemas remain gated  
**Stage:** 1.3.3 — API resource and contract design  
**Related documents:** SIQ-PRD-001, SIQ-ARCH-001, SIQ-DEC-001, SIQ-DOM-001, SIQ-DB-001, SIQ-PLAN-001  
**Prepared:** 2026-12-25

> This document is a draft route inventory and contract proposal. It is derived from the approved PRD/architecture and the draft conceptual and PostgreSQL logical designs. The owner has not yet approved SIQ-DOM-001 or SIQ-DB-001. This document does not freeze endpoint schemas, authorization grants, error details, database structures, OpenAPI YAML/JSON or implementation. Product decisions listed in Section 11 remain open or deferred.

## 1. API design objectives

1. Make FastAPI the source of truth for resource contracts and backend authorization.
2. Keep tenant context server-derived from the authenticated session and active Membership.
3. Prevent the browser from selecting arbitrary tenant IDs or bypassing membership/permission checks.
4. Preserve original model predictions separately from human review decisions.
5. Make ticket creation durable even if inference is unavailable.
6. Use explicit action endpoints for state transitions rather than allowing arbitrary status or assignment mutation.
7. Provide typed, versioned JSON contracts that can generate or validate frontend TypeScript types from OpenAPI.
8. Avoid exposing secrets, credentials, tokens, raw stack traces or unnecessary ticket PII in API responses and errors.

## 2. Conventions

### 2.1 Base path and media types

- Public application API base: `/api/v1`.
- Internal inference API base: `/internal/v1`, reachable only over the private application network.
- Request and response bodies use JSON unless a future approved upload/export operation requires another media type.
- The API publishes an OpenAPI document generated from the FastAPI route/schema definitions. The OpenAPI document becomes the frontend contract source after this design is approved.
- Breaking contract changes require a deliberate versioning decision; do not silently change an existing response shape.

### 2.2 Identifiers and tenant context

- Use opaque identifiers (UUID is the current logical proposal) for resource references.
- An identifier is not an authorization credential.
- Do not accept a client-supplied `tenant_id` as proof of tenant authority.
- Tenant-scoped endpoints resolve the active Tenant and Membership from the validated server-side Session.
- A resource ID from another tenant must not reveal that the resource exists. Return the agreed non-enumerating not-found response.
- Global authentication endpoints are distinct from tenant-scoped workspace endpoints.

### 2.3 Authentication and browser session

- Browser session is an opaque, high-entropy token in a Secure, HttpOnly, SameSite cookie.
- Persist only a cryptographic hash of the token.
- State-changing cookie-authenticated requests require CSRF protection.
- Session rotation/revocation applies on login, logout, password change/reset, account suspension and other approved security-sensitive changes.
- Password, session token, invitation token, reset token and CSRF secret must never appear in application logs.
- First-login credential-change restrictions must be enforced on the server for every protected route, not only by the UI.

### 2.4 Request metadata

Proposed common headers:

| Header | Purpose | Rule |
|---|---|---|
| `Content-Type: application/json` | Request representation | Required for JSON bodies. |
| `Accept: application/json` | Response representation | JSON is the default. |
| `X-Request-ID` | Correlation | Server generates one if absent; validate length/format if supplied; return it in response metadata and logs. |
| `X-CSRF-Token` | CSRF defense | Required for state-changing cookie-authenticated browser requests after bootstrap. |
| `Idempotency-Key` | Safe retry of selected create/action requests | Required only on routes explicitly marked idempotent; scope key to user/membership and operation. |
| `If-Match` | Optimistic concurrency | Required for mutable resources where concurrent edits must be detected. |

The exact header names, token bootstrap and idempotency retention rules remain implementation-level contract details.

## 3. Common response and error conventions

### 3.1 Resource responses

- Return the resource or operation result directly; do not wrap every response in an inconsistent ad-hoc envelope.
- Use ISO 8601 timestamps in UTC.
- Use stable machine-readable codes for enums and permission identifiers; display labels are presentation metadata.
- Avoid returning internal database column names or internal service stack traces.
- A successful write returns the new resource state and its identifier; state transitions also return the new state/history item where useful.

### 3.2 Error response

Proposed error media type: `application/problem+json`.

Conceptual shape:

```json
{
  "type": "https://supportiq.example/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "validation_error",
  "detail": "One or more fields are invalid.",
  "request_id": "req_example",
  "field_errors": [
    {
      "field": "subject",
      "code": "required",
      "message": "This field is required."
    }
  ]
}
```

The host name above is illustrative only and must be replaced with the production documentation origin. Do not include secrets, credential-existence clues, tenant-existence clues, raw ticket contents or tracebacks in problem details.

### 3.3 Proposed status semantics

| HTTP status | Meaning |
|---|---|
| 200 | Read or successful action with a response body. |
| 201 | Resource created. |
| 202 | Operation accepted but not complete; use only for explicitly asynchronous operations. |
| 204 | Successful operation with no response body. |
| 400 | Malformed request or invalid protocol-level operation. |
| 401 | Missing, invalid or expired authentication. Do not reveal whether an identity exists. |
| 403 | Authenticated context lacks the required permission or is in a restricted first-login state. |
| 404 | Resource absent or intentionally concealed because it is outside the active tenant. |
| 409 | State conflict, duplicate operation, invariant violation or idempotency-key conflict. |
| 412 | `If-Match` precondition failed due to concurrent modification. |
| 422 | Well-formed request has invalid field values or business validation errors. |
| 429 | Rate limit reached; include a safe retry hint where appropriate. |
| 503 | A required dependency is unavailable. Ticket creation must not be rolled back solely because optional inference failed after the ticket was durably stored. |

The final error-code catalogue, localization and retry policy are Stage 1.3 review items.

## 4. Pagination, filtering and concurrency

### 4.1 Collection endpoints

- Use cursor-based pagination for potentially large tenant collections.
- Proposed parameters: `limit` (bounded server-side) and opaque `cursor`.
- Response concept: `items`, `next_cursor` (null when complete), and optional `has_more`.
- Filters must be explicitly allowlisted and permission-scoped.
- Sorting must use a stable deterministic order (for example, `created_at` plus a unique ID tie-breaker).
- The cursor must not be treated as an authorization token; tenant scope is revalidated on every request.

### 4.2 Mutable resources

- Use optimistic concurrency for high-risk updates (membership, role assignment, ticket metadata/status, and assignment state).
- An `ETag`/version token may be returned on reads and required through `If-Match` on mutation.
- If another actor changed the resource, return 412 or the agreed 409 conflict and require the client to refresh.
- Append-only prediction/review/audit evidence is not updated through ordinary PATCH routes.

## 5. Public route inventory — platform and authentication

All routes below are proposed. Permission names are examples of stable permission codes, not an approved role matrix.

| Method and path | Auth context | Permission / scope | Purpose and contract notes |
|---|---|---|---|
| `GET /health/live` | None | Platform health only | Process liveness. Return minimal status; no secrets or detailed infrastructure data. |
| `GET /health/ready` | Internal/health probe | Platform health only | Readiness of required dependencies; restrict exposure and detail. |
| `GET /auth/csrf` | Anonymous or pre-auth bootstrap | No tenant scope | Establish/return CSRF bootstrap material using the chosen secure cookie pattern. Exact token transport TBD. |
| `POST /auth/login` | Anonymous | Global identity lookup | Authenticate a verified email/mobile plus password. Workspace input/selection is conditional on OD-002. |
| `GET /auth/session` | Valid session | Self | Return current global user, authentication assurance/restriction state, active workspace context if selected, and safe session metadata. |
| `GET /auth/workspaces` | Valid global-auth session; active tenant may be absent | Self | List only workspaces with an eligible Membership for the authenticated User. Required only for authenticate-then-select flow. |
| `POST /auth/active-workspace` | Valid global-auth session | Self; Membership must belong to User | Select a workspace by Membership reference, validate status and create/rotate the tenant-scoped session context. Required only if workspace selection occurs after authentication. |
| `POST /auth/logout` | Valid session | Self | Revoke current session and clear cookie. |
| `POST /auth/password/change` | Valid session, including restricted first-login session | Self | Change password; enforce current/new password rules; rotate/revoke sessions. |
| `POST /auth/password/forgot` | Anonymous | Global identity lookup | Start recovery without revealing account existence. Delivery workflow depends on OD-006. |
| `POST /auth/password/reset` | One-time reset proof | Self, proven by token | Consume one-time reset proof; token hashing, delivery and expiry depend on OD-006. |

### 5.1 OD-002 workspace discovery alternatives

The PRD requires login by email or mobile plus password and unambiguous tenant resolution. ADR-0007 accepts one global identity, but it does not choose the user experience. Two compatible API flows are possible:

**Option A — workspace first**

1. User enters a workspace address/slug or tenant-specific login URL.
2. A non-enumerating workspace resolution step identifies the target tenant.
3. `POST /auth/login` receives `identifier`, `password` and the resolved workspace context.
4. API verifies a Membership in that tenant and creates the tenant-scoped session.

This requires a tenant login handle/URL policy and abuse-safe workspace resolution.

**Option B — authenticate, then select**

1. `POST /auth/login` authenticates the global User and creates a restricted global-auth session without active tenant scope.
2. `GET /auth/workspaces` returns only that User's eligible Memberships.
3. `POST /auth/active-workspace` selects a Membership and establishes the tenant context.
4. Until selection, the session can access only account-security and workspace-selection routes.

This avoids a public workspace lookup but creates a pre-tenant session state that must be strictly restricted.

**No route is final until OD-002 is resolved.** Never accept an arbitrary tenant ID from the browser as a substitute for Membership validation.

## 6. Public route inventory — workspace, members and authorization

These routes require a selected active Membership. All records are scoped to the active workspace derived from the session.

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `GET /workspace/current` | `workspace.read` | Return safe workspace profile and current membership context. |
| `PATCH /workspace/current` | `workspace.manage` | Update approved workspace metadata only; workspace slug/handle is not assumed. |
| `GET /members` | `members.read` | List tenant memberships with cursor pagination and allowed filters. |
| `POST /members` | `members.create` | Create/provision a membership invitation or activation workflow. Name, email/mobile and target role are PRD requirements; direct temporary-password issuance is not assumed. |
| `GET /members/{membership_id}` | `members.read` | Read one membership in current tenant scope. |
| `PATCH /members/{membership_id}` | `members.update` | Update allowed profile fields; role and status changes use explicit operations. |
| `POST /members/{membership_id}/suspension` | `members.manage` | Suspend membership with actor, reason (if required) and audit event. |
| `POST /members/{membership_id}/reactivation` | `members.manage` | Reactivate only when account and tenant policy permit it. |
| `GET /roles` | `roles.read` | Return available role presets; tenant-custom roles remain unapproved. |
| `GET /permissions` | `roles.read` | Return the platform permission catalogue visible to the active tenant. |
| `PUT /members/{membership_id}/role` | `roles.assign` | Assign the single active preset role under the provisional Stage 1.3.2 simplification. Multi-role/custom role behavior remains unapproved. |
| `GET /audit-events` | `audit.read` | List authorized tenant audit events; never return platform security events. |

Role and permission behavior:

- Default deny.
- API authorization evaluates the authenticated User, active Membership, role/permission grants and resource scope.
- UI route visibility is not a security control.
- An actor cannot grant a role or permission beyond their authority.
- The Owner/Admin role matrix, custom-role policy, permission overrides and multi-Owner behavior remain unresolved under OD-004/OD-005.
- The route list must be revised if the owner selects multiple active roles, custom roles, or another authorization model.

## 7. Public route inventory — tickets and triage

These routes require a selected active Membership and ticket-level permission checks. Ticket fields and intake method are provisional until OD-007 is resolved.

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `POST /tickets` | `tickets.create` | Create one ticket through the approved MVP intake path. Manual single-ticket intake is the current safe design default, not yet a final product decision. Persist the ticket before/independently of inference success. |
| `GET /tickets` | `tickets.read` | Tenant/team-scoped queue with cursor pagination and allowlisted filters (status, assignment, intent, urgency, date range). |
| `GET /tickets/{ticket_id}` | `tickets.read` | Return ticket, current classification state, most recent valid prediction, human-review history and current assignment as permitted. |
| `PATCH /tickets/{ticket_id}` | `tickets.update` | Update only approved editable ticket fields; must not directly rewrite prediction, review or assignment history. Use optimistic concurrency. |
| `POST /tickets/{ticket_id}/reclassification` | `tickets.classify` | Request a new classification attempt. Keep prior attempts and predictions immutable; respect rate limits and model readiness. |
| `POST /tickets/{ticket_id}/reviews` | `tickets.review` | Accept/correct/override a prediction. Request includes decision, reviewed label codes and a reason when policy requires it. Creates an append-only human review. |
| `POST /tickets/{ticket_id}/assignments` | `tickets.assign` | Confirm or make a manual assignment to a Membership in the same Tenant. Validate assignee status and actor permission; append assignment history. |
| `POST /tickets/{ticket_id}/status-transitions` | `tickets.transition` | Apply a permitted ticket lifecycle transition; do not allow arbitrary status overwrite. Record actor and time. |

### 7.1 Ticket creation and inference outcome

The proposed create flow is:

1. Authenticate and authorize the caller in the active Tenant.
2. Validate the approved intake payload and persist the Ticket durably.
3. Create a ClassificationAttempt and call the internal inference service within a bounded timeout.
4. If valid, persist an immutable PredictionSnapshot with model and taxonomy versions.
5. If the inference service is unavailable, times out or returns invalid output, persist a safe attempt failure state and leave the Ticket available for human handling.
6. Return the created Ticket with an explicit classification state; do not discard the Ticket merely because classification failed.

Proposed classification states exposed to the client: `pending`, `classified`, `needs_review`, `unable_to_classify`. Final values and transition rules remain a design decision. Do not represent an uncalibrated raw score as a calibrated probability.

### 7.2 Human review payload — conceptual only

```json
{
  "decision": "correct",
  "labels": {
    "intent": "billing",
    "urgency": "high",
    "department": "billing_support"
  },
  "reason": "Customer reports an incorrect charge."
}
```

This illustrates the intended meaning only. The department catalogue, allowed label families, mandatory reason policy and whether partial corrections are permitted remain open under OD-009/OD-008. The original PredictionSnapshot is never overwritten.

### 7.3 Assignment and routing

A model recommendation is not an assignment. The application must not create an Assignment solely because the model recommended a department. An authorized human confirms the assignment, and the API validates that the selected assignee is an active Membership in the current Tenant. OD-008 must finalize the transitions and allowed assignment targets.

## 8. Public route inventory — taxonomy, model metadata and reporting

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `GET /taxonomy/versions` | `taxonomy.read` | Return supported taxonomy versions and lifecycle status safe for the tenant. |
| `GET /taxonomy/versions/{version_id}` | `taxonomy.read` | Return stable label codes and display metadata for one version. |
| `GET /classification/status` | `classification.read` | Return safe inference availability/readiness state; do not disclose internal hostnames, credentials or detailed infrastructure. |
| `GET /dashboard/summary` | `reports.read` | Tenant-scoped aggregate counts and operational indicators; reporting scope is P1 and can be deferred. |

The exact taxonomy labels, department mappings, tenant overrides, model release readiness and reporting definitions remain subject to the PRD and ML-governance gates.

## 9. Internal inference service contract

The inference service is not part of the public browser API and must not be routable from the public edge.

**Proposed operation:** `POST /internal/v1/classifications`

Authentication: service-to-service authentication over a private network. The application API authorizes the user and tenant; the inference service does not make tenant-membership or RBAC decisions.

Conceptual request:

```json
{
  "request_id": "req_example",
  "text": "The customer-facing ticket text required for classification.",
  "taxonomy_version": "taxonomy-v1",
  "output_schema_version": "1"
}
```

Conceptual successful response:

```json
{
  "status": "succeeded",
  "labels": {
    "intent": "billing",
    "urgency": "medium",
    "department": null
  },
  "scores": {
    "intent": null,
    "urgency": null
  },
  "score_semantics": "unavailable_or_not_calibrated",
  "review_required": true,
  "review_reasons": ["model_not_approved"],
  "model_version": "model-version-id",
  "taxonomy_version": "taxonomy-v1",
  "output_schema_version": "1"
}
```

Requirements:

- Send only the minimum ticket text and taxonomy context needed for classification.
- No tenant ID is needed by the model for label inference; tenant authorization remains in the application service.
- Enforce payload-size limits and bounded execution time.
- Validate returned labels against the requested taxonomy version.
- Return model and taxonomy version identifiers with every successful prediction.
- Distinguish invalid output, unsupported labels, model unavailable and timeout states.
- Do not return stack traces or model filesystem paths.
- Keep raw score semantics explicit; null means unavailable, not zero.
- The API must persist a ticket even when inference fails and mark it for manual handling.
- The model is not production-approved until data provenance/licensing, gold evaluation, per-class metrics, calibration, thresholds and release governance pass.

The final internal authentication mechanism, retry policy and response schema require implementation-level security review.

## 10. Permission catalogue — initial candidates

The following codes are design candidates to help route review. They are not the final permission matrix.

| Permission code | Intended capability |
|---|---|
| `workspace.read` | Read current workspace profile. |
| `workspace.manage` | Update approved workspace settings. |
| `members.read` | List and read workspace memberships. |
| `members.create` | Provision members or invitations. |
| `members.update` | Update allowed membership profile fields. |
| `members.manage` | Suspend/reactivate members. |
| `roles.read` | Read role and permission catalogue. |
| `roles.assign` | Assign approved role presets. |
| `roles.manage` | Manage role definitions/grants if custom roles are later approved. |
| `tickets.create` | Create support tickets. |
| `tickets.read` | Read tickets within allowed tenant/team scope. |
| `tickets.update` | Update approved ticket metadata. |
| `tickets.classify` | Request reclassification. |
| `tickets.review` | Accept/correct/override predictions. |
| `tickets.assign` | Assign/reassign tickets. |
| `tickets.transition` | Apply permitted ticket state transitions. |
| `classification.read` | Read classification state and supported metadata. |
| `taxonomy.read` | Read supported taxonomy versions and labels. |
| `audit.read` | Read permitted tenant audit events. |
| `reports.read` | Read tenant operational summaries. |

A permission catalogue entry does not grant that permission to any role. The role-permission matrix must be designed and approved separately.

## 11. Product decisions that block final route/schema freeze

| Decision | Current disposition | API contract impact |
|---|---|---|
| OD-001 registration and workspace verification | Deferred | Whether public registration-request, workspace provisioning and first-Owner routes exist. |
| OD-002 workspace discovery | Deferred | Workspace-first login versus global authentication followed by workspace selection; final login/session routes cannot be frozen. |
| OD-004 Admin grants and role customization | Deferred | Permission codes, role endpoints, single-role versus multiple-role assignment and grant constraints. |
| OD-005 co-Owners and ownership transfer | Deferred | Owner transfer route, co-Owner rules and final-Owner invariants. |
| OD-006 activation and recovery | Deferred | Invitation acceptance, setup/reset flows, token proof, delivery channel and lifecycle. |
| OD-007 ticket intake method | Deferred | Ticket create payload and whether manual, CSV, API or integration intake is in MVP. |
| OD-008 routing and assignment | Deferred | Review-to-assignment transition, whether any automatic assignment is ever allowed and assignment endpoints. |
| OD-009 taxonomy ownership | Deferred | Label values, department mapping, version visibility and review payload. |
| OD-010 retention and deletion | Deferred | Delete/anonymize/export operations, response semantics and retention-sensitive history. |
| OD-012 MFA/SSO | Deferred | Authentication routes, assurance requirements and provider callbacks. |

OD-003 is resolved: global verified email/mobile identity is unique after normalization. OD-011 is resolved for MVP: cross-tenant customer-data training is OFF by default.

A deferred decision may be carried forward as a clearly marked route placeholder, but it must not be converted into a finalized contract or implementation assumption.

## 12. Stage 1.3.3 review checklist

- [x] Owner accepts the proposed base path, versioning and media-type conventions as the API design baseline.
- [x] Owner accepts the session and CSRF contract assumptions at the logical design level.
- [ ] OD-002 login flow is selected before finalizing authentication routes.
- [ ] Workspace, member and role-management routes reflect the final OD-001/004/005/006 policies.
- [ ] Ticket create, review, assignment and status transition contracts reflect final OD-007/008/009 choices.
- [x] Error, pagination, idempotency and concurrency behavior are accepted as baseline conventions, with route-specific rules to be finalized.
- [x] Internal inference request/response boundary and failure semantics are accepted at the logical contract level.
- [x] Tenant and permission requirements are specified as mandatory checks for every protected route.
- [ ] Retention/deletion and MFA/SSO implications are finalized for applicable routes.
- [ ] OpenAPI schemas and examples are reconciled with the final approved physical schema and product decisions.
- [ ] Owner explicitly approves the final Stage 1.3 API contract package.

## 13. Approval and next step

The owner approved SIQ-API-001 as the logical API route-inventory baseline on 2026-12-25. The approval covers route families, public versus internal service boundaries, session/tenant authorization principles, common error and pagination conventions, and the bounded inference/failure contract.

OD-001/002/004/005/006/007/008/009/010/012 remain deferred. Routes and payloads dependent on those choices are illustrative/provisional and are not final contracts.

## Approval record

- **Owner approval:** 2026-12-25.
- **Approved scope:** Logical resource/route inventory, trust boundaries, common API conventions and internal inference boundary.
- **Not approved:** Final login flow, decision-dependent route behavior, final Pydantic schemas, generated OpenAPI contract, endpoint code, database models or migrations.
- **Next step:** Reconcile the physical database specification with the API resource schemas, resolve blockers and request approval of the final Stage 1.3 contract package.
