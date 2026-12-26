# SupportIQ — Final Implementation Decisions and Stage 1.3 Closure

**Document ID:** SIQ-IMPL-001  
**Version:** 0.1.0  
**Status:** Owner-approved final design decisions and implementation authorization  
**Approved:** 2026-12-26  
**Scope:** Close the remaining Stage 1.3 design details and authorize Stage 2 implementation on a separate feature branch.

> This document records the final implementation-level choices made under the owner's explicit instruction to complete the outstanding design decisions in one pass and begin coding. It does not waive production privacy/legal, data licensing, security review or release gates.

## 1. Final authentication and browser-session contract

### 1.1 Identity and password

- One global User identity is shared across all workspaces. Verified email is required for initial activation; verified mobile may be stored as a secondary identity but is not an MVP login or invitation-delivery channel.
- Normalize email using Unicode normalization, trim surrounding whitespace and case-fold the domain and local part for the product's global identity lookup. Do not implement provider-specific dot/plus alias collapsing.
- Passwords are hashed with Argon2id. Enforce a 12-character minimum, 128-character maximum, no silent truncation and a breached/common-password blocklist hook. Do not force periodic rotation absent compromise.
- Login failure responses are generic and rate-limited by both normalized identifier hash and source network signal. Do not disclose account existence or account status.
- Setup/invitation proof remains single-use, hash-only and expires 24 hours after issue. Password-reset proof is separate, hash-only, single-use and expires 30 minutes after issue. Resending a proof revokes the prior unused proof.
- Password change/reset increments credential version and revokes all existing sessions except a newly issued post-change session.

### 1.2 Session and cookie

- Generate a 256-bit opaque session token using a cryptographically secure random generator. Persist only SHA-256(token) bytes; compare hashes using constant-time comparison where application comparison is needed.
- Session idle timeout: 30 minutes. Absolute lifetime: 12 hours. Every authenticated request checks both; session renewal rotates the token and records the previous session reference.
- Browser cookie: __Host-supportiq_session, Secure, HttpOnly, SameSite=Lax, Path=/, no Domain, with Max-Age bounded by the absolute expiry. Local HTTP development may disable Secure only through an explicit development setting; production configuration must reject insecure cookies.
- Tenant/Membership selection is stored on the server-side session. The browser submits a Membership ID for selection, never a tenant ID as authority.
- A global-auth session with no active Membership can access only login/account-security/workspace-discovery operations. Workspace selection validates membership ownership and status. Owner/Admin Membership selection remains restricted until MFA succeeds.
- Logout revokes the server-side session and clears the cookie. Account suspension, password reset/change, global user disablement and detected compromise revoke applicable sessions.
- CSRF uses a synchronizer-token pattern bound to the session: a random token is returned by the CSRF bootstrap endpoint, the server stores only its hash, and state-changing cookie-authenticated requests must return the same value in X-CSRF-Token. Rotate on authentication/session rotation and reject missing, mismatched or stale tokens. Do not enable wildcard credentialed CORS.

### 1.3 MFA

- TOTP is the only MVP factor. Use 30-second steps, SHA-1 interoperability mode, six digits and a ±1-step verification window. Security-sensitive enrollment/recovery/revocation requires recent password reauthentication.
- Owner/Admin roles require a verified TOTP factor before tenant-scoped session activation. MFA is optional for Supervisor/Agent/Viewer.
- TOTP acceptance is replay-protected: lock the factor row and atomically accept only a time-step greater than the stored last-accepted step.
- Store TOTP secrets encrypted using an application/KMS-managed key; never store plaintext or write it to logs. Keep encryption key material outside the database and configuration repository.
- Generate ten high-entropy recovery codes at verified enrollment and after regeneration. Show them once; store only a keyed digest or cryptographic hash and consume one code transactionally. Regeneration revokes all prior unused codes.
- Removing the last active factor from an Owner/Admin is blocked unless a replacement factor is verified or the controlled platform recovery procedure has completed. No recovery action may silently downgrade the MFA requirement.

## 2. Platform-level Owner recovery

- There is no platform super-user account, tenant impersonation endpoint or support-staff bypass in the MVP application.
- If every active Owner is locked out, use a documented break-glass case outside ordinary tenant APIs. Require (a) a support case and business reason, (b) independent verification of the company's legal authority using the original registration evidence/reference and an out-of-band callback to a previously verified company contact, (c) two distinct authorized platform approvers, (d) notice to all known active Owner contacts, and (e) a 24-hour delay before changing Owner access except where a documented legal/safety emergency requires the same two-person approval and post-event review.
- The action may restore access only to the verified corporate representative; it must not expose ticket content to SupportIQ support staff or enable impersonation. Grant/confirm a successor Owner before revoking or disabling the previous Owner role. Preserve the at-least-one-active-Owner invariant.
- Record approvers, evidence references (not identity documents), timestamps, rationale, affected workspace and before/after state in restricted, tamper-evident platform audit. Require independent review within one business day.
- This is an operational recovery procedure, not a feature endpoint. Stage 2 must not implement an unaudited staff recovery API. A formal runbook and legal review are required before operating real customer workspaces.

## 3. Ticket history and manual-triage persistence

### 3.1 Canonical event stream

Use one append-only ticket_events relation for the tenant-visible ticket timeline rather than parallel generic status and ticket-audit event stores. Store: event ID, tenant ID, ticket ID, event type, nullable actor Membership for system events, occurred-at timestamp, optional from/to status, optional request/correlation ID and bounded allow-listed JSON metadata. Event metadata must never contain ticket body text, secrets or arbitrary request payloads.

Supported event types in the first release:
- ticket_created
- status_changed
- classification_requested, classification_succeeded, classification_failed
- human_review_submitted
- manual_triage_opened, manual_triage_resolved
- assignment_created, assignment_ended

The same transaction that mutates the Ticket, review, triage or Assignment writes the corresponding event. Events are immutable to app_runtime. Retention/deletion uses a separately reviewed governance path.

### 3.2 Ticket concurrency

- Add a positive integer version to Ticket, default 1. Increment it for every mutable Ticket state/metadata change, including status transitions and assignment changes.
- Return an ETag derived from Ticket ID and version. Require If-Match for status/assignment/metadata mutations. A stale version returns HTTP 412 and changes nothing.
- Status and assignment writes lock the Ticket row, validate the current state and actor scope, apply the change, increment version and append history in one transaction.

### 3.3 Manual triage case

Use ticket_triage_cases as a distinct operational record, not a Boolean on Ticket and not an Assignment. It stores tenant/ticket, status (pending, in_progress, resolved), reason code, opened time, optional resolver Membership, resolution code and resolution time. Permit at most one unresolved case per Ticket using a partial unique index. Opening/resolving a case writes a ticket event.

Open a triage case when classification is unavailable/invalid, a security-sensitive case has no approved route, or the taxonomy cannot safely map the ticket. Do not turn an unknown/ambiguous prediction into general. A triage case must be resolved by a permitted human before an Assignment is created. A successful prediction that merely requires review remains in the separate HumanReview workflow.

## 4. Versioned department mapping

- Keep supportiq-core-1.0.0 as the first approved taxonomy version.
- Persist intent-to-department mapping in a platform-managed taxonomy_department_mappings relation keyed by taxonomy version and intent label. The relation references both intent and department label IDs from the same taxonomy version, has an enabled flag and unique (taxonomy version, intent label) constraint.
- Seed the four approved mappings: billing → billing_finance; technical → technical_support; complaint → customer_relations_escalations; general → general_support.
- Keep mapping deterministic and separate from model output, HumanReview and Assignment. Mapping may return null when disabled, unsupported or not safe. Never infer a mapping from user-provided text or arbitrary tenant configuration.
- Source dataset mappings remain separate; this catalogue decision does not approve or activate weak dataset labels or the current experimental checkpoint.

## 5. Final API and schema conventions

- Public API base: /api/v1; private inference base: /internal/v1. FastAPI route models are the source of truth for OpenAPI. Generate OpenAPI in CI and retain a reviewed snapshot.
- Use Pydantic v2 request/response models with extra fields forbidden, bounded strings, stable enum codes, ISO-8601 UTC datetimes, UUID references, cursor pagination and RFC 9457-style application/problem+json errors.
- Ticket create accepts subject (1–200 characters) and body (1–20,000 characters). It never accepts tenant ID, creator Membership, classification labels, assignee, status or version as authoritative input. The server derives tenant and creator from the active session.
- Ticket create persists the Ticket and ticket_created event before optional inference. Inference must be a bounded internal service call; failure returns a durable Ticket with a safe classification state and, where required, a triage case.
- A successful classification contains exactly one intent and one urgency label under one taxonomy version. Department comes only from the versioned mapping and may be null. Raw scores remain uncalibrated model scores and are never represented as calibrated probabilities without a separate release gate.
- Human review is append-only and references the exact PredictionSnapshot. Assignment is a separate explicit command and cannot be caused by a model prediction or HumanReview.
- Use stable non-enumerating 404s for foreign-tenant resource IDs. Use 409 for invalid state transitions/invariant conflicts and 412 for stale ETags. Never return stack traces, ticket bodies or security secrets in errors.

## 6. Retention implementation mapping

SIQ-RET-001 v0.1.1 is the owner-approved product schedule. Implement retention as an explicit governance service/worker only after the schema has the required clock fields and the operational job is reviewed. The initial code must:
- Store final-close timestamp on Ticket and reset the retention clock on a later final close after reopen.
- Use append-only ticket events with event time; apply the parent Ticket's approved retention outcome to associated classification/review/assignment/history records.
- Separate security/ICT logs from ordinary tenant business audit and ticket data.
- Keep deletion/tombstone processing independent from normal app_runtime privileges. Restore procedures must replay deletion tombstones before tenant traffic is enabled.
- Respect the 30-day export window, 35-day backup expiry, seven-day generated export expiry, 24-hour cache/temp purge and applicable security log retention classes.
- Never enable production retention jobs before counsel validates entity roles, customer instructions, applicable laws, DPA language, processor/subprocessor contracts and the relevant hosting/log jurisdiction.

## 7. Production safety gates

The following are not waived by the Stage 2 coding authorization:
1. Applicable Indian privacy/legal counsel review of SIQ-RET-001, SupportIQ/customer/subprocessor roles, DPA, sectoral duties, data locations and deletion obligations before real customer data.
2. Review of dataset and model rights before commercial/production use. TWCS's non-commercial terms and non-gold annotations mean the existing prototype checkpoint is not an approved commercial production model.
3. A representative, independently adjudicated gold evaluation set, all-class urgency coverage (including critical), calibration, release thresholds, robustness and monitoring before a model may be enabled for real customer ticket classification.
4. Production deployment review: threat model, secrets/KMS, email delivery, rate limits, abuse protection, backup/restore, incident response, security penetration testing and operational recovery runbooks.

## 8. Stage 2 implementation sequence and authorization

The owner authorizes Stage 2 implementation on a new branch, based on the approved Stage 1 branch, with main unchanged:
1. **Foundation:** application configuration, PostgreSQL/SQLAlchemy/Alembic, explicit migration/runtime principals, transaction-scoped tenant context, RLS policies and integration test harness.
2. **Identity and workspace:** global users/verified identities, Argon2id credentials, opaque server-side sessions, CSRF, login/logout/workspace selection, MFA and approval-gated workspace/membership provisioning.
3. **Authorization:** fixed role/permission seeds, server-side RBAC, Owner-lock invariant and tenant-aware access checks.
4. **Ticket workflow:** manual ticket intake, ticket events/versioning, manual triage, classification boundary, HumanReview and explicit Assignment.
5. **Frontend:** authenticated workspace shell, queue, ticket details, review, triage and assignment actions consuming generated OpenAPI types.
6. **Governance/operations:** retention jobs, audit visibility, exports, backup/restore tombstones and deployment controls.

Ship each coherent vertical slice with tests. Do not skip PostgreSQL integration tests or claim a complete SaaS product while any endpoint/workflow remains unimplemented.

**Owner authorization:** The owner explicitly requested on 2026-12-26 that the remaining design work be completed in one pass and coding begin. This authorizes the Stage 1.3 closure choices in this document and the Stage 2 implementation sequence above. It does not authorize changes to main, a production deployment, real customer data, production model activation or bypassing the listed release/legal gates.
