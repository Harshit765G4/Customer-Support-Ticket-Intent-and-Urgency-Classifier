# SupportIQ — API Contract and Route Inventory

**Document ID:** SIQ-API-001  
**Version:** 0.4.0  
**Status:** Owner-approved API contract baseline — route, request/response and error semantics finalized; generated OpenAPI is produced by Stage 2 code  
**Stage:** 1.3.3 — API resource and contract design  
**Related documents:** SIQ-PRD-001, SIQ-ARCH-001, SIQ-DEC-001, SIQ-DOM-001, SIQ-DB-001, SIQ-PLAN-001  
**Prepared:** 2026-12-25

> This document records the approved logical API route inventory aligned with SIQ-DEC-001 v0.4.0, SIQ-DOM-001 v0.2.0, SIQ-DB-001 v0.2.0 and the owner-approved SIQ-TAX-001 v0.1.0 catalogue. It fixes product-level route direction and stable taxonomy codes, but final implementation-level request/response semantics are recorded in Section 12 and SIQ-IMPL-001. The actual OpenAPI document is generated from and tested against the Stage 2 FastAPI implementation. Applicable privacy/legal validation remains a production-use gate.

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

Routes below represent the approved logical route direction. Exact request/response fields and the granular role-permission matrix remain final design deliverables.

| Method and path | Auth context | Permission / scope | Purpose and contract notes |
|---|---|---|---|
| `GET /health/live` | None | Platform health only | Process liveness. Return minimal status; no secrets or detailed infrastructure data. |
| `GET /health/ready` | Internal/health probe | Platform health only | Readiness of required dependencies; restrict exposure and detail. |
| `GET /auth/csrf` | Anonymous or pre-auth bootstrap | No tenant scope | Establish/return CSRF bootstrap material using the chosen secure cookie pattern. Exact token transport TBD. |
| `POST /registration-requests` | Anonymous | Platform onboarding submission | Submit a company workspace registration request. No Tenant is created until company and initial-Owner verification and platform approval are complete. Public member self-signup is not supported. |
| `POST /auth/login` | Anonymous | Global identity lookup | Authenticate a verified email/mobile plus password globally. Create a restricted global-auth session; do not accept a tenant ID or workspace slug. Auto-select a sole active Membership or require workspace selection when multiple are eligible. |
| `GET /auth/session` | Valid session | Self | Return current global user, authentication assurance/restriction state, active workspace context if selected, and safe session metadata. |
| `GET /auth/workspaces` | Valid global-auth session; active tenant may be absent | Self | List only active Memberships for the authenticated User. The response includes safe workspace labels and whether each Membership requires MFA. Never reveal another User's Memberships. |
| `POST /auth/active-workspace` | Valid global-auth session | Self; Membership must belong to User | Select a Membership reference (not arbitrary tenant_id). Validate status. If its role is Owner/Admin, return MFA-required state and keep tenant-scoped routes blocked until TOTP/recovery verification succeeds; otherwise activate tenant context. |
| `POST /auth/logout` | Valid session | Self | Revoke current session and clear cookie. |
| `POST /auth/account-setup/consume` | Anonymous, one-time token proof | Self, proven by invitation/setup token | Consume a verified-email setup link (24-hour expiry) and set the recipient's password. Token is single-use/hash-only; resend invalidates the previous unused proof. |
| `POST /auth/password/change` | Valid session, including restricted account-security session | Self | Change password; enforce current/new password rules; rotate/revoke sessions. |
| `POST /auth/password/forgot` | Anonymous | Global identity lookup | Start email-based recovery without revealing account existence. Use a one-time high-entropy token, store only its hash and enforce expiry; do not reveal whether an identity exists. |
| `POST /auth/password/reset` | One-time reset proof | Self, proven by token | Consume one-time, high-entropy reset proof stored only as a hash. Reset proof is separate from invitation/setup; expiry is enforced but the operational window remains a security configuration detail. |
| `POST /auth/mfa/enrollment` | Authenticated global session | Self | Begin TOTP enrollment; reveal the enrollment secret/URI once over TLS and never log or persist it in plaintext. |
| `POST /auth/mfa/enrollment/verify` | Authenticated global session | Self | Verify the first TOTP before activating the factor; return recovery codes once, with hashes stored server-side. |
| `POST /auth/mfa/challenge` | Global-auth session | Self | Begin a TOTP challenge when the selected Membership is Owner/Admin. |
| `POST /auth/mfa/verify` | Pending MFA challenge | Self | Verify TOTP and mark session assurance before tenant-scoped access. |
| `POST /auth/mfa/recovery` | Pending MFA challenge | Self | Consume exactly one unused recovery code; issue security event and invalidate code transactionally. |
| `POST /auth/mfa/factors/{factor_id}/revocation` | Authenticated session with recent reauthentication | Self; privileged recovery safeguards | Revoke an enrolled factor; Owner/Admin recovery or removal must not bypass the mandatory MFA policy. |

### 5.1 Approved OD-002 workspace discovery flow

1. `POST /auth/login` authenticates the global User using a verified email/mobile identity and password.
2. If the User has one active Membership, the server selects it automatically. If multiple active Memberships exist, `GET /auth/workspaces` returns only those workspaces and the user chooses one via `POST /auth/active-workspace`.
3. The browser never supplies tenant_id as authority; the selected Membership is validated against the authenticated User and stored in the server-side session.
4. A pre-tenant session is restricted to account-security and workspace-selection routes. It cannot access tickets, roles, audit or tenant data.
5. If the selected Membership is Owner/Admin, TOTP MFA is mandatory before tenant-scoped access. Until successful MFA, the session remains restricted. Other roles may use MFA optionally.
6. No public workspace slug or tenant-specific login URL is required for MVP. Do not disclose workspaces the User is not a member of.

## 6. Public route inventory — workspace, members and authorization

These routes require a selected active Membership. All records are scoped to the active workspace derived from the session.

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `GET /workspace/current` | `workspace.read` | Return safe workspace profile and current membership context. |
| `PATCH /workspace/current` | `workspace.manage` | Update approved workspace metadata only; workspace slug/handle is not assumed. |
| `GET /members` | `members.read` | List tenant memberships with cursor pagination and allowed filters. |
| `POST /members` | `members.create` | Create a membership invitation for a verified email address. Email is mandatory for provisioning; send a single-use setup link expiring after 24 hours. Resend revokes prior unused proof. Owner may invite any preset; Admin may invite Supervisor/Agent/Viewer only. |
| `GET /members/{membership_id}` | `members.read` | Read one membership in current tenant scope. |
| `PATCH /members/{membership_id}` | `members.update` | Update allowed profile fields; role and status changes use explicit operations. |
| `POST /members/{membership_id}/suspension` | `members.manage` | Suspend membership with actor, reason (if required) and audit event. |
| `POST /members/{membership_id}/reactivation` | `members.manage` | Reactivate only when account and tenant policy permit it. |
| `GET /roles` | `roles.read` | Return available role presets; tenant-custom roles remain unapproved. |
| `GET /permissions` | `roles.read` | Return the platform permission catalogue visible to the active tenant. |
| `PUT /members/{membership_id}/role` | `roles.assign` | Assign one active platform preset to the Membership. Owner may assign any preset, including Owner/Admin; Admin may assign Supervisor/Agent/Viewer only. No custom roles, multiple roles or per-member overrides. Owner removal/transfer follows the last-Owner invariant. |
| `POST /workspace/ownership-transfers` | `ownership.transfer` | Owner-only, audited transfer. Grant the successor Owner and confirm active status before demoting the outgoing Owner; serialize on the Tenant root and never remove the last active Owner. Platform recovery is not a tenant route. |
| `GET /audit-events` | `audit.read` | List authorized tenant audit events; never return platform security events. |

Role and permission behavior:

- Default deny.
- API authorization evaluates the authenticated User, active Membership, role/permission grants and resource scope.
- UI route visibility is not a security control.
- An actor cannot grant a role or permission beyond their authority.
- Owner may grant any preset including Owner/Admin. Admin may manage Supervisor/Agent/Viewer only and cannot grant Owner/Admin or alter the platform permission catalogue.
- Multiple active Owners are permitted, with at least one active Owner always maintained; only Owners may grant/revoke Owner.
- Custom roles, multiple active roles and per-member permission overrides are excluded.
- The detailed capability-to-role grant matrix remains a separate design item; all permission checks are server-side and default-deny.

## 7. Public route inventory — tickets and triage

These routes require a selected active Membership and ticket-level permission checks. MVP ticket creation is manual single-ticket entry by an authenticated workspace member; bulk/import/public/external intake is excluded.

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `POST /tickets` | `tickets.create` | Create one ticket manually through the authenticated workspace application. No CSV/bulk/import/public/email/external intake in MVP. Persist the ticket before/independently of inference success. |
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
    "department": "billing_finance"
  },
  "reason": "Customer reports an incorrect charge."
}
```

This illustrates the intended meaning only. Intent and urgency are required for successful classification; department may be absent for unsupported/unmapped cases under the approved SIQ-TAX-001 catalogue. The stable department codes are derived deterministically from intent; the original PredictionSnapshot is never overwritten.

### 7.3 Assignment and routing

AI output is recommendation-only. Human review (accept/correct/override) does not itself create an Assignment. A separate explicit human assignment action follows review; the model cannot create or change assignments. Owner/Admin/Supervisor may assign/reassign; Agents work assigned tickets and cannot assign/reassign under the MVP default. The API validates the assignee is an active Membership in the same Tenant and records immutable assignment history.

## 8. Public route inventory — taxonomy, model metadata and reporting

| Method and path | Example permission | Purpose and contract notes |
|---|---|---|
| `GET /taxonomy/versions` | `taxonomy.read` | Return supported taxonomy versions and lifecycle status safe for the tenant. |
| `GET /taxonomy/versions/{version_id}` | `taxonomy.read` | Return stable label codes and display metadata for one version. |
| `GET /classification/status` | `classification.read` | Return safe inference availability/readiness state; do not disclose internal hostnames, credentials or detailed infrastructure. |
| `GET /dashboard/summary` | `reports.read` | Tenant-scoped aggregate counts and operational indicators; reporting scope is P1 and can be deferred. |

Taxonomy is centrally managed and versioned with no tenant overrides in MVP. The owner-approved initial version is `supportiq-core-1.0.0`. Stable intent codes are `billing`, `technical`, `complaint`, `general`; urgency codes are `low`, `medium`, `high`, `critical`; department codes are `billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`. Successful predictions require one intent and one urgency. Department is deterministically derived from intent, may be null for unmapped/unsupported cases, and never creates an Assignment. Unknown/ambiguous/out-of-scope content is not defaulted to General. Model release readiness remains subject to separate ML-governance gates.

## 9. Internal inference service contract

The inference service is not part of the public browser API and must not be routable from the public edge.

**Proposed operation:** `POST /internal/v1/classifications`

Authentication: service-to-service authentication over a private network. The application API authorizes the user and tenant; the inference service does not make tenant-membership or RBAC decisions.

Conceptual request:

```json
{
  "request_id": "req_example",
  "text": "The customer-facing ticket text required for classification.",
  "taxonomy_version": "supportiq-core-1.0.0",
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
  "taxonomy_version": "supportiq-core-1.0.0",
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

The following fixed capability identifiers form the initial platform permission catalogue. The role-to-permission matrix is a separate design deliverable; a catalogue entry does not itself grant that permission to a role.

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

Owner/Admin/Supervisor are the MVP roles allowed to assign/reassign tickets. Agents can process assigned work but cannot assign/reassign. Owner grants any preset; Admin may grant only Supervisor/Agent/Viewer and cannot grant Owner/Admin. The complete matrix for other capabilities must be documented before implementation. No custom roles or per-member overrides exist in MVP.

## 11. Remaining product-decision sub-gates

| Decision | Approved disposition | Remaining API contract impact |
|---|---|---|
| OD-010 retention/deletion | Data-class retention schedule mandatory before production; no universal duration assumed. | Concrete periods/triggers and deletion/export/anonymization semantics must be approved before production endpoints or real customer-data use. |

## 12. Stage 1.3.3 review checklist

- [x] Owner accepts the proposed base path, versioning and media-type conventions as the API design baseline.
- [x] Owner accepts the session and CSRF contract assumptions at the logical design level.
- [x] OD-002 authenticate-first-then-select flow is selected and reflected in the route inventory.
- [x] Workspace/member/role/ownership/invitation routes reflect OD-001/004/005/006 MVP decisions.
- [x] Ticket create/review/assignment routes reflect manual intake and human-confirmed assignment under OD-007/008.
- [x] Owner/Admin TOTP MFA and session-assurance route families are included under OD-012.
- [x] Error, pagination, idempotency and concurrency behavior are accepted as baseline conventions, with route-specific rules to be finalized.
- [x] Internal inference request/response boundary and failure semantics are accepted at the logical contract level.
- [x] Tenant and permission requirements are specified as mandatory checks for every protected route.
- [x] MFA route direction reflects mandatory Owner/Admin TOTP and optional MFA for other roles. OD-010's concrete retention/deletion schedule remains a production-use sub-gate.
- [ ] OpenAPI schemas and examples are reconciled with the final approved physical schema and product decisions.
- [ ] Owner explicitly approves the final Stage 1.3 API contract package.

## 13. Approval and next step

The owner approved SIQ-API-001 as the logical API route-inventory baseline on 2026-12-25. Version 0.2.0 updates its route direction to reflect the owner-approved MVP product decisions. Final request/response fields and generated OpenAPI remain separate design deliverables.

OD-001/002/004/005/006/007/008/009/012 are resolved at the product-policy level and reflected in this route inventory. SIQ-TAX-001 v0.1.0 fixes the initial catalogue identifier and stable codes. OD-010's concrete retention schedule remains a production-use sub-gate. Final Pydantic/OpenAPI schemas, including exact taxonomy payload shape and the physical representation of the versioned intent-to-department mapping, remain separate design deliverables.

## Approval record

- **Owner approval:** 2026-12-25.
- **Approved scope:** Logical resource/route inventory updated for owner-approved OD-001/002/004/005/006/007/008/012 decisions, trust boundaries, common API conventions and internal inference boundary.
- **Not approved:** Final Pydantic schemas, generated OpenAPI contract, endpoint code, database models or migrations.
- **Next step:** Complete final Pydantic request/response schemas, validation/error examples and generated OpenAPI; decide the physical representation of the versioned department mapping; complete OD-010 retention/privacy review; then request approval of the final Stage 1.3 contract package.


## Taxonomy alignment update — 2026-12-26

- Updated SIQ-API-001 to v0.3.0 after owner approval of SIQ-TAX-001 v0.1.0.
- Logical taxonomy route semantics now reference initial catalogue `supportiq-core-1.0.0`, stable intent/urgency/department codes, one-intent/one-urgency success requirements, deterministic department recommendation and nullable unmapped behavior.
- Final Pydantic request/response schemas and generated OpenAPI remain unapproved and are Stage 1.3 exit work.


## 12. Final request/response and state-change contracts — SIQ-IMPL-001 v0.1.0

### 12.1 Shared request/response rules
- All request models forbid unknown fields. UUIDs are opaque references, not authorization credentials. Server-owned fields are never accepted as authority.
- Use ISO-8601 UTC timestamps. Lists use bounded cursor pagination (default 25, maximum 100) with deterministic (created_at, id) ordering.
- State-changing cookie-authenticated routes require CSRF. Session cookies are described in SIQ-IMPL-001.
- Problem responses use application/problem+json with type, title, status, stable code, safe detail, request_id and optional field_errors. Never include database errors, stack traces, tokens or ticket text.
- Tenant scope is always derived from the validated session's active Membership. A foreign tenant identifier is indistinguishable from a missing resource (404).

### 12.2 Authentication resources
- Login request: verified email identifier and password. Response: user-safe profile, session assurance/restriction state and either active workspace context or a workspace-selection/MFA-required state. No tenant ID accepted.
- Workspace list response: membership_id, workspace display name, role code and requires_mfa. Selection request contains membership_id only.
- Session response: authenticated user ID, safe identity display value, active membership/workspace if selected, role code, MFA assurance, must_change_password and absolute/idle expiry timestamps. No session token/hash is returned in JSON.
- CSRF bootstrap returns one random synchronizer token and binds its hash to the current session. State-changing routes require X-CSRF-Token.
- Logout returns 204 and clears/revokes the session. Login/logout/session errors do not reveal identity existence.

### 12.3 Ticket and workflow resources
- Ticket creation request contains subject (1–200 chars) and body (1–20,000 chars) only. The server creates an open Ticket, tenant/creator references, version 1 and ticket_created event before optional inference. Response returns Ticket ID, subject, body only to authorized tenant roles, status, version/ETag, timestamps and classification_state; it must not return a synthetic assignee.
- Ticket list uses bounded cursor pagination and allowlisted status/assignment filters. Agents see only tickets assigned to their active Membership; other roles follow approved permission matrix.
- Ticket transition request contains target status, required reason code where specified, and the current If-Match ETag. Assignment commands contain target Membership ID, optional bounded reason and If-Match. Caller cannot supply actor, tenant or current assignment.
- Ticket history returns ordered ticket_events with safe metadata only. Manual-triage endpoints expose case status, reason and resolution code. Triage resolution is a distinct explicit human action.
- HumanReview creation references a PredictionSnapshot and a decision plus at most one label per family. The original prediction remains immutable. Assignment is a separate command and may proceed only after required review or triage is resolved.
- Ticket write operations are transactional and concurrency-checked. Stale If-Match returns 412; invalid state transition or duplicate current assignment returns 409.

### 12.4 Internal inference boundary
- Internal inference is reachable only on the private service network and is authenticated service-to-service. It accepts a single bounded ticket text and version context; it returns strict intent/urgency codes and optional raw scores under the supported taxonomy/model contract.
- The inference service may not choose a tenant, review decision, ticket status or Assignment. Unknown, invalid, unsupported and unmapped outcomes are explicit safe states, never coerced to general.
- An inference timeout/failure cannot roll back a durable Ticket. The application opens a manual triage case where the reason requires it.
- Current prototype model remains disabled for real customer tickets until all rights, adjudicated-gold-data, class coverage, calibration and production model-release gates pass.

### 12.5 OpenAPI and compatibility
- FastAPI/Pydantic v2 route schemas generate the authoritative OpenAPI document. CI validates route schema invariants and compares a checked-in generated snapshot when one is published.
- Do not manually maintain a competing OpenAPI schema. Breaking changes require a documented versioning decision.
