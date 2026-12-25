# SupportIQ — Stage 1.3 Product Decision Proposals

**Document ID:** SIQ-DP-001  
**Version:** 0.2.0  
**Status:** Owner-approved MVP decision baseline — two detailed sub-gates remain open  
**Stage:** 1.3 — Product decision resolution  
**Related documents:** SIQ-PRD-001, SIQ-DEC-001, SIQ-DOM-001, SIQ-DB-001, SIQ-API-001, SIQ-PHYS-001  
**Prepared:** 2026-12-25

> The owner approved all recommendations in version 0.1.0 on 2026-12-25. This version records the accepted MVP decisions. OD-009's actual label catalogue and OD-010's concrete retention schedule remain separate approval gates; this document does not imply values that have not been selected.

## 1. Purpose and current baseline

The owner has approved the PRD baseline, architecture and ADRs, conceptual domain model, logical PostgreSQL design, logical API route inventory, and SIQ-PHYS-001 version 0.1.2 as the physical schema specification baseline.

OD-003 is resolved by ADR-0007: one global User identity with verified, normalized, globally unique email and mobile identifiers.

OD-011 is resolved for the MVP: cross-tenant customer-data training and model improvement are OFF by default.

OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008 and OD-012 are resolved. OD-009 and OD-010 are partially resolved as detailed in the owner approval record below.

## 2. Recommended dispositions

### OD-001 — Company registration and workspace verification

**Approved MVP decision:** Approval-gated company onboarding.

- Allow a company representative to submit a workspace registration request.
- Verify the company and the initial Owner before activating the workspace.
- The first registering user becomes the initial Owner once the workspace is approved.
- Do not allow public member self-signup or automatically activate a workspace solely because an email address was verified.
- Provision additional members through Owner/Admin-controlled invitations.
- Keep pending/rejected/active lifecycle states distinct; the exact verification evidence and support process must be documented.

**Design impact:** Tenant lifecycle and registration state need to be specified. An onboarding-request table remains conditional until this is approved.

### OD-002 — Workspace discovery during login

**Approved MVP decision:** Authenticate first, then select a workspace.

- Authenticate against the global verified email/mobile identity and password.
- If the User has exactly one active Membership, select it automatically.
- If the User has multiple active Memberships, show a workspace selector after authentication.
- Store the selected Tenant and Membership in the opaque server-side session.
- Require a valid active Membership before any tenant-scoped operation.
- Do not require public workspace slugs or tenant-specific login URLs for the MVP.

**Design impact:** Supports the existing nullable active-tenant/session-membership fields and the narrowly scoped own-Membership discovery policy in SIQ-PHYS-001.

### OD-004 — Admin creation and permission administration

**Approved MVP decision:** Keep the accepted one-active-preset-role model and use a fixed permission catalogue.

- Owner may assign any approved preset role, including Admin and Owner.
- Admin may provision and manage non-privileged roles (Supervisor, Agent and Viewer) within the tenant.
- Admin may not grant Owner/Admin, edit the platform permission catalogue, or grant permissions beyond the Admin's own authority.
- Do not include custom tenant roles, multi-role composition or per-member allow/deny overrides in the MVP.
- Enforce every permission server-side with default-deny behavior; the UI is not an authorization boundary.

**Design impact:** Requires a reviewed role-to-permission matrix and a clear policy for whether Admin may alter other Admin accounts. The existing one-role physical design remains the recommended baseline.

### OD-005 — Multiple Owners and ownership transfer

**Approved MVP decision:** Permit multiple active Owners while enforcing at least one active Owner per Tenant.

- A workspace may have more than one active Owner for continuity.
- Only an active Owner may grant or revoke the Owner preset.
- An Owner may not demote, suspend or remove the last active Owner.
- Transfer is an audited operation: grant Owner to the successor and confirm the successor is active before demoting the outgoing Owner.
- Provide a separately audited platform-recovery process for cases where no Owner can access the workspace; this must require strong verification and must not be a normal tenant-user endpoint.
- Use the Tenant-root lock and in-transaction active-Owner re-check specified in SIQ-PHYS-001.

**Design impact:** Keep the cross-row invariant and transaction serialization tests. The exact recovery authority and approval evidence must be documented.

### OD-006 — Account setup and password recovery

**Approved MVP decision:** Use single-use, expiring setup links instead of sending temporary passwords.

- Send an account-setup link to the member's verified email address.
- Use a high-entropy, single-use token; store only its hash.
- Proposed expiry: 24 hours. Resending invalidates previously issued, unused links.
- The recipient sets their own password through the setup flow; never send or display a plaintext temporary password.
- Keep password reset separate from account invitation and apply equivalent token protection.
- For the MVP, email is the setup delivery channel; SMS setup delivery can be added only after provider, cost and abuse controls are separately decided.

**Design impact:** Invitation/setup-token fields and delivery-attempt records remain conditional on the approved flow. Confirm whether email must be mandatory for provisioning even when mobile is also a verified login identity.

### OD-007 — Initial ticket intake

**Approved MVP decision:** Manual single-ticket entry only in the first MVP.

- An authorized workspace member creates one ticket through the authenticated application.
- Do not include CSV import, bulk upload, public email ingestion, external integrations or customer-facing ticket intake in the initial release.
- Keep the API route limited to the approved manual creation journey.
- Defer attachments and external-source identifiers until a concrete workflow and retention design are approved.

**Design impact:** Keeps intake-source, external-ID, requester/contact and import-idempotency fields out of the initial physical schema.

### OD-008 — AI recommendation and assignment behavior

**Approved MVP decision:** Human confirmation for classification decisions and separate explicit assignment.

- AI output is a recommendation, never an assignment command.
- An authorized reviewer may accept, correct or override the prediction.
- Assignment is a separate, explicit human action after review; preserve assignment history.
- No automatic assignment or reassignment based solely on a model result.
- A review decision must not itself silently create an assignment.
- Use a dedicated permission such as `tickets.assign`; recommend Owner, Admin and Supervisor as initial holders, with Agent restricted to work assigned to them unless separately approved.

**Design impact:** Finalize ticket/review/assignment state transitions and permission mapping before API schemas or assignment indexes are frozen.

### OD-009 — Canonical intent, urgency and department taxonomy

**Approved MVP decision:** Centrally managed, versioned taxonomy with no tenant overrides in the MVP.

- Keep intent, urgency and department as separate label families.
- Require one intent and one urgency label for a successful classification result.
- Department is a routing recommendation and may be absent when no approved mapping exists; do not fabricate a department.
- A platform-managed taxonomy version defines stable codes and display names.
- Do not allow tenants to add or rename labels in the MVP.
- Approve the actual label catalogue in a separate taxonomy review. Department names must reflect the intended support operations; this proposal does not invent the authoritative department list.

**Design impact:** The physical structure can remain versioned and centrally managed, but label values, mappings, ownership and department requiredness remain conditional.

### OD-010 — Ticket/PII retention and deletion

**Approved MVP decision:** Approve a data-class retention schedule before production use; do not invent a universal retention period.

The schedule must separately address:
- User identity and authentication/session records.
- Ticket subject/body and any future attachments.
- Classification attempts, predictions and human-review history.
- Tenant audit events.
- Platform security events.
- Backups, exports and tenant termination.

For each class, specify retention duration or the event that starts the retention clock, deletion/anonymization behavior, export handling, legal-hold exceptions, and which audit/security evidence may be retained after account or tenant deletion.

**Gate:** This remains unresolved until the owner approves concrete periods and the applicable legal/privacy review is complete. Use synthetic/non-sensitive tickets only in public prototypes and do not use real customer data in production until this decision is resolved.

**Design impact:** FK delete behavior, anonymization fields, retention metadata and purge workflows remain conditional. No retention duration is assumed in SIQ-PHYS-001.

### OD-012 — MFA and SSO scope

**Approved MVP decision:** Password plus server-side sessions for all users; require MFA for privileged roles; defer SSO.

- Require a second factor for Owner and Admin accounts before production use.
- Recommend TOTP authenticator-app MFA for the first implementation; store recovery codes only as protected hashes and audit factor enrollment, removal and recovery.
- Make MFA available to other roles, but do not make it mandatory for all MVP users unless customer requirements change.
- Defer enterprise SSO/SAML/OIDC provisioning and identity-provider lifecycle to a later phase.
- Avoid treating email verification as a substitute for MFA.

**Design impact:** Authenticator-factor and recovery-code storage, enrollment/recovery routes and session assurance requirements must be specified before authentication implementation.

## 3. Cross-decision dependencies

| Dependency | Decisions |
|---|---|
| Tenant creation, initial Owner and member provisioning | OD-001, OD-004, OD-005, OD-006 |
| Authentication, workspace selection and session context | OD-002, OD-003, OD-006, OD-012 |
| Ticket schema, ticket creation and assignment lifecycle | OD-007, OD-008 |
| Classification output and taxonomy references | OD-008, OD-009 |
| Deletion, FK behavior, audit and security evidence | OD-001, OD-005, OD-006, OD-007, OD-009, OD-010, OD-012 |

## 4. Owner approval record

- **Owner response:** “All Approved”.
- **Approval date:** 2026-12-25.
- **Approved decisions:** OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008 and OD-012 as written in version 0.1.0.
- **OD-009 qualification:** Central versioned taxonomy with no tenant overrides and separate label families is approved; the actual label list, department catalogue/mappings and effective catalogue version are not specified here and require a separate review.
- **OD-010 qualification:** A data-class retention schedule is mandatory before production and must cover the listed data classes; exact periods/triggers and privacy/legal review are not specified here and remain a production-use blocker.
- **Implementation boundary:** Approval authorizes design updates only. It does not authorize DDL, migrations, ORM models, endpoints, frontend work, deployment or real customer-data ingestion.

## 5. Approval boundary

This approved decision baseline authorizes updating the PRD, decision log and dependent conceptual/logical/physical/API designs. It does not authorize executable DDL, Alembic migrations, SQLAlchemy models, API implementation, frontend features, production data ingestion or deployment.

Stage 1.3 remains open until its exit criteria and final design package are explicitly approved.
