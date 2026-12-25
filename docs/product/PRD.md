# SupportIQ — Product Requirements Document (PRD)

**Document ID:** SIQ-PRD-001  
**Version:** 0.3.0  
**Status:** Approved product baseline — architecture and implementation remain separately gated  
**Stage:** 1.1 — Product Requirements  
**Last updated:** 2026-12-26  
**Repository branch:** `stage1/product-architecture-2026-12-24`

> Original PRD and MVP policy baseline approvals are recorded on 2026-12-25. On 2026-12-26 the owner approved the actual OD-009 catalogue in SIQ-TAX-001 v0.1.0; OD-010's concrete retention schedule and applicable privacy/legal review remain an explicit production-use gate. This document does not authorize implementation or deployment.

## 1. Product summary

SupportIQ is a multi-tenant SaaS application that helps customer-support teams classify incoming support tickets, assess urgency, and identify the department best suited to handle each ticket. It combines a human-facing support operations workspace with an ML-assisted classification service.

The product must be designed for company workspaces with isolated data, company-admin-managed user accounts, role-based and feature-level permissions, human review, and auditable decisions. Model predictions are decision support; they must not be represented as certain or automatically trusted.

## 2. Problem statement

Support teams receive tickets that vary in topic, urgency, and required expertise. Inconsistent manual triage can delay responses, route work to the wrong team, and make workload analysis difficult.

SupportIQ aims to provide a consistent first-pass classification and routing signal while allowing authorized people to inspect, correct, and audit the result. Each company must be able to manage its own users and data without seeing another company's information.

## 3. Product goals

1. Provide a clear company workspace for support-ticket triage.
2. Predict a ticket's intent and urgency and produce a department-routing tag.
3. Make uncertain, unsupported, or high-risk predictions visible for human review.
4. Allow authorized company users to create and manage member accounts.
5. Enforce role presets and feature-level permissions on the server, not only in the UI.
6. Isolate tenant data and files across companies.
7. Record important account, permission, ticket, review, and administrative actions in an audit trail.
8. Present a polished, accessible, responsive product with light and dark themes.

## 4. Non-goals for the initial MVP

Unless the owner explicitly expands scope, the initial MVP will not:

- Replace a company's existing ticketing platform.
- Send replies to customers automatically.
- Make irreversible ticket decisions without an authorized human or an explicitly approved tenant policy.
- Claim production-grade model accuracy before the data, evaluation, calibration, and operational gates are met.
- Train on one tenant's ticket content for another tenant's benefit.
- Expose the existing public prototype or Hugging Face demo as a secure multi-tenant production service.
- Include subscription billing, invoicing, or payment processing.
- Include a full customer-facing help center or chatbot.

## 5. Users and proposed role model

The following are the approved MVP role presets. The detailed permission-to-role matrix remains a Stage 1.3 design deliverable.

| Role | Proposed responsibility | Default access concept |
|---|---|---|
| Owner | Owns the company workspace and its administration | Full workspace control, user and role administration, settings, audit visibility, and ownership transfer |
| Admin | Operates workspace administration | Manage members and workspace configuration, but cannot transfer or remove ownership |
| Supervisor | Oversees support operations | View team queues and reports; review, correct, and reassign tickets within granted scope |
| Agent | Handles assigned support work | View permitted queues, inspect classifications, process tickets, and submit corrections |
| Viewer | Read-only stakeholder | View only the tickets, dashboards, and reports explicitly granted |

### 5.1 Permission principles

- Role names are presets, not the security boundary. Effective permissions must be explicit feature/action permissions.
- The server must authorize every protected operation.
- Deny access by default when a permission is absent.
- A UI control being hidden is not authorization.
- Permission changes must be audited.
- The Owner must not be accidentally locked out by ordinary member-management operations.
- Use a fixed platform permission catalogue and one active preset role per Membership.
- Owner may grant any approved preset, including Owner/Admin. Admin may provision/manage Supervisor, Agent and Viewer, but cannot grant Owner/Admin or alter the platform permission catalogue.
- Custom roles, multiple active roles and per-member allow/deny overrides are out of the MVP.

## 6. Core user journeys

### 6.1 Company registration and first Owner

1. A company representative registers a workspace.
2. The registration flow captures the minimum company and initial Owner information.
3. The system creates a tenant/workspace and associates the registering user with the Owner role.
4. The Owner completes any required verification and account-security steps.
5. The Owner reaches the workspace dashboard.

The first approved registrant becomes the initial Owner after the company and initial Owner are verified. A company representative submits a workspace registration request; the workspace is not activated solely because an email address was verified. Public member self-signup is not supported. Additional members are invited by an authorized Owner/Admin.

### 6.2 Owner provisions a member

1. An Owner or authorized Admin opens member management.
2. The administrator enters the member's name, verified email, optional mobile, and approved preset role.
3. Owner may assign any preset; Admin may assign only Supervisor, Agent or Viewer.
4. A single-use account-setup link is sent to the verified email address; email is mandatory for provisioning in the MVP.
5. The setup link expires after 24 hours. Resending invalidates prior unused links. The recipient sets their own password.
6. Setup/reset tokens are high-entropy, single-use and stored only as hashes; plaintext credentials and tokens are never logged.
7. Account creation, invitation and first-login security events are audited.

### 6.3 Member login

- Members can identify themselves using email or mobile number and a password.
- Authentication must resolve the correct tenant and account unambiguously.
- A member with a first-login password-change requirement must be restricted to the password-change flow until completion.
- Disabled, suspended, or removed accounts must not authenticate.
- Authentication errors must not disclose whether an email, phone number, or company exists.

**Approved workspace-discovery flow:** authenticate the global User first. Automatically select the only active Membership, or present a selector containing only that User's active workspaces when multiple memberships exist. Until selection, the session is restricted to account-security and workspace-selection routes. No public workspace slug or tenant-specific login URL is required for MVP.

### 6.4 Ticket classification and triage

1. An authorized user submits or opens a ticket through an approved intake method.
2. The system validates and records the ticket under the active tenant.
3. The classification service returns the supported intent, urgency, confidence information, and department-routing tag.
4. The UI clearly presents the prediction and its limitations.
5. Unsupported, low-confidence, or policy-defined critical cases are marked for human review.
6. An authorized user can accept, correct, or override the prediction.
7. The final decision, actor, timestamp, and permitted reason are recorded.
8. The system retains the model/version metadata needed to reproduce and audit the decision.

The MVP accepts manual single-ticket entry from an authenticated workspace member only. CSV/bulk intake, public email ingestion, external integrations and customer-facing intake are out of scope. AI provides a recommendation only; an authorized human reviews it, and assignment is a separate explicit action after review. The model must never create or change an assignment automatically.

### 6.5 User, role, and permission administration

- Authorized administrators can list, create, disable, and update members within their tenant.
- Administrators cannot grant permissions beyond their own administrative authority.
- Only an active Owner can grant or revoke the Owner preset. Multiple active Owners are allowed, but at least one active Owner must remain. The successor is granted and confirmed as an active Owner before the outgoing Owner is demoted.
- Owner may grant all approved presets; Admin may manage only Supervisor/Agent/Viewer. Admin cannot grant Owner/Admin, change platform permission definitions or bypass their own authority.
- No custom roles, multiple active roles or per-member permission overrides are included in the MVP.
- Changes to roles, permissions, account status, and ownership are audited.
- Cross-tenant user enumeration and administration are prohibited.

### 6.6 Review and correction feedback

- Authorized reviewers can inspect the model result and provide a corrected intent, urgency, or department tag.
- Original prediction and human-corrected outcome must remain distinguishable.
- Review feedback must not silently become training data.
- Training-data promotion requires a documented data-governance and quality process.

## 7. Functional requirements

Priority meanings: **P0** = required for the first usable MVP; **P1** = important, can follow the first MVP slice; **TBD** = needs scope decision.

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | Create a company workspace with a tenant boundary | P0 |
| FR-002 | Assign the registering first user the Owner role | P0 |
| FR-003 | Authenticate members using email or mobile number and password | P0 |
| FR-004 | Resolve the tenant unambiguously during login | P0 |
| FR-005 | Require a password change on first login when a temporary password is used | P0 |
| FR-006 | Allow authorized Owner/Admin users to provision members with name, email, mobile, role, and temporary credential setup | P0 |
| FR-007 | Support Owner, Admin, Supervisor, Agent, and Viewer role presets | P0 |
| FR-008 | Enforce feature-level permissions server-side | P0 |
| FR-009 | Prevent members from accessing another tenant's records, users, files, or model outputs | P0 |
| FR-010 | Record security-sensitive and business-critical administrative actions in an audit trail | P0 |
| FR-011 | Accept a support ticket through at least one approved intake method | P0; method TBD |
| FR-012 | Return a supported intent classification | P0, subject to model-readiness gate |
| FR-013 | Return a supported urgency classification | P0, subject to model-readiness gate |
| FR-014 | Attach a department-routing tag or recommendation | P0 |
| FR-015 | Display uncertainty and a human-review state rather than implying certainty | P0 |
| FR-016 | Allow authorized users to accept, correct, or override a prediction | P0 |
| FR-017 | Preserve original prediction, corrected result, actor, timestamp, and model version | P0 |
| FR-018 | Provide a tenant-scoped queue and basic operational dashboard | P1 |
| FR-019 | Filter and search tickets within authorized tenant/team scope | P1 |
| FR-020 | Provide tenant-scoped operational reports and export | P1; export controls TBD |
| FR-021 | Support light/dark theme and responsive layouts | P1 |
| FR-022 | Provide an optional snowfall visual effect that respects reduced-motion preferences and never blocks interaction | P1 / visual enhancement |

## 8. ML classification requirements and constraints

### 8.1 Approved MVP taxonomy

The owner approved the canonical, centrally managed catalogue SIQ-TAX-001 v0.1.0 on 2026-12-26. The initial catalogue identifier is `supportiq-core-1.0.0`. Tenant-defined labels and department overrides are not supported in MVP.

**Primary intent labels** (exactly one for a successful classification):

| Stable code | Display name | Definition |
|---|---|---|
| `billing` | Billing | Primary resolution concerns a payment, charge, invoice, refund, transfer, balance, fee or transaction amount. |
| `technical` | Technical Support | Primary resolution requires diagnosing or fixing a software, hardware, application, device, access, connectivity or service malfunction. |
| `complaint` | Complaint | Primary action is formal grievance handling or escalation over prior service or an unresolved service failure. Anger alone is insufficient. |
| `general` | General Support | Routine information, how-to, policy, account-administration or other support not covered by the other intents. Never use as an unknown/ambiguous fallback. |

Choose the primary action the customer expects support to take. Complaint takes precedence only when grievance/escalation handling is the main requested action; otherwise financial resolution maps to Billing, malfunction resolution maps to Technical, and routine guidance maps to General. Unknown, mixed or unsupported content remains needs-review/unable-to-classify rather than being guessed.

**Urgency labels** (exactly one for a successful classification; business ordinal 1–4):

| Stable code | Display name | Ordinal | Definition |
|---|---|---:|---|
| `low` | Low | 1 | Routine request or minor inconvenience without significant immediate impact. |
| `medium` | Medium | 2 | Noticeable inconvenience or partial functionality loss where a reasonable workaround exists. |
| `high` | High | 3 | Significant disruption, broad loss of an important function or time-sensitive issue requiring prompt support. |
| `critical` | Critical | 4 | Active financial harm, account compromise, serious security threat or exceptionally severe ongoing service impact requiring immediate human attention. |

Urgency is independent of intent and sentiment. Ordinals are business severity; model-internal class indices are implementation details. No response-time SLA is implied.

**Department catalogue** (zero or one recommendation; not an assignment):

| Stable code | Display name |
|---|---|
| `billing_finance` | Billing & Finance |
| `technical_support` | Technical Support |
| `customer_relations_escalations` | Customer Relations & Escalations |
| `general_support` | General Support |

The approved deterministic intent-to-department mapping is: `billing` → `billing_finance`; `technical` → `technical_support`; `complaint` → `customer_relations_escalations`; `general` → `general_support`. Department is a routing recommendation, not an independently predicted label and not an Assignment.

Where no safe approved route exists (including the identified security-sensitive/out-of-scope cases), department may be null and the ticket remains available for human triage. Do not force such cases into General, Technical or Complaint merely to populate a department. Account Security/Fraud is not added as an MVP department.

### 8.2 ML readiness and truthful presentation

The existing prototype is an experimental reference, not an approved production model. Current known limitations include provisional Banking77 label mappings, AI-assisted TWCS candidates, lack of a frozen independently adjudicated gold test set, no documented critical-urgency training/validation examples in the referenced V3 experiment, and uncalibrated softmax scores.

Therefore:

- Do not label raw softmax values as calibrated probabilities.
- Do not present an unvalidated model as production-ready.
- The UI must support "needs review" or "unable to classify" states.
- A model release must include dataset provenance/licensing review, label-quality review, per-class metrics, calibration/threshold evaluation, error analysis, and a documented approval.
- Model outputs must carry a model/version identifier.
- No tenant's private ticket data may enter shared training without explicit, documented authorization and governance.

### 8.3 Proposed inference response (conceptual only)

The following is a conceptual response shape, not an approved API contract:

```json
{
  "intent": "billing",
  "urgency": "medium",
  "department": "billing_finance",
  "confidence": {
    "intent": null,
    "urgency": null
  },
  "review_required": true,
  "model_version": "pending",
  "taxonomy_version": "supportiq-core-1.0.0"
}
```

Confidence fields remain null until a calibration strategy and score semantics are approved.

## 9. Security, privacy, and audit requirements

1. Tenant identity must come from the authenticated server-side context; clients must not be trusted to choose arbitrary tenant IDs.
2. Tenant scoping must be applied to every database query, object/file operation, search, export, background job, and audit lookup.
3. Every record containing company business data must have a deliberate tenant-ownership strategy.
4. Passwords must be stored only as secure password hashes using an approved password-hashing scheme.
5. Temporary credentials and reset tokens must be protected, time-limited where appropriate, and excluded from logs.
6. Session lifecycle, logout, password reset, account disablement, and administrative credential changes must be defined in the security design.
7. Sensitive ticket content and personal information must not be written to ordinary application logs.
8. Data encryption in transit and at rest is required; exact implementation and key-management design are Stage 1.2 decisions.
9. Audit records must be tenant-aware, access-controlled, tamper-resistant by design, and must not contain plaintext passwords or secrets.
10. Administrative and support access must be least-privilege and auditable.

## 10. UX and accessibility requirements

- Provide a consistent product shell with clear navigation, page hierarchy, loading, empty, success, and error states.
- Support desktop, tablet, and mobile layouts.
- Support light and dark themes with adequate contrast.
- Forms must provide labels, validation feedback, keyboard operation, and accessible focus states.
- Classification uncertainty and review-required states must be visible in text, not conveyed by color alone.
- Any decorative snowfall effect must be optional, low-cost, non-interactive, and disabled when reduced motion is requested.
- Decorative animation must never delay input, obscure ticket text, or interfere with screen readers.

## 11. Non-functional requirements

| Area | Requirement |
|---|---|
| Security | Enforce least privilege, tenant isolation, secure password handling, and server-side authorization |
| Privacy | Minimize collected data; avoid unnecessary retention and sensitive log content |
| Reliability | Failed model inference must not corrupt or lose a ticket; expose a recoverable review state |
| Auditability | Record relevant identity, permission, ticket-review, and model-version events |
| Performance | Define and load-test latency/throughput targets before production release; targets are TBD |
| Scalability | Separate API, inference, and background processing concerns so model load does not block unrelated administration operations |
| Accessibility | Keyboard-accessible workflows, semantic markup, contrast, and reduced-motion support |
| Maintainability | Typed frontend contracts, versioned API schemas, database migrations, automated tests, and documented architecture decisions |
| Observability | Structured operational logs, metrics, error correlation, and privacy-conscious tracing |
| Portability | Reproducible local development and deployment through documented environment configuration |

## 12. Proposed MVP boundary

**Proposed P0 MVP:** one company can create a workspace, manage its members, authenticate with tenant-aware login, use role/feature permissions, submit tickets through one approved intake method, view intent/urgency/department suggestions, review or correct results, and inspect an auditable tenant-scoped history.

**Candidate P1:** richer dashboards, reporting/export, bulk intake, team workload management, configurable routing automation, external ticketing integrations, and advanced analytics.

The owner must approve the intake method and routing behavior before Stage 1.2 locks API and database contracts.

## 13. PRD approval checklist

The owner approved the PRD baseline on 2026-12-25. All items below are accepted as product requirements or scope boundaries. Checking an item means the requirement is captured and approved; it does **not** mean that its implementation choice is finalized. The unresolved implementation/product choices remain in Section 14.

- [x] Product goals, non-goals, and target users.
- [x] Company registration and first-Owner workflow requirements (registration policy remains OD-001).
- [x] Member provisioning fields and first-login password-change requirement.
- [x] Login identity and tenant-resolution requirements (mechanism remains OD-002 and OD-003).
- [x] Role presets and permission principles (detailed grants/customization remain OD-004 and OD-005).
- [x] Ticket-intake requirement for the first MVP (method remains OD-007).
- [x] Approved intent/urgency/department catalogue and deterministic department-routing requirement (SIQ-TAX-001 v0.1.0; workflow separation remains OD-008).
- [x] Human-review, correction, and audit expectations.
- [x] Privacy, tenant-isolation, and model-readiness constraints.
- [x] MVP versus later-phase scope.

Approval of this PRD does not approve the detailed architecture, database schema, threat model, model release, or production deployment. Those remain separate Stage 1 deliverables.

## 14. Product decision register and remaining sub-gates

| ID | Decision | Approved MVP disposition | Status / remaining gate |
|---|---|---|---|
| OD-001 | Company registration and workspace verification | Approval-gated workspace registration request; verify company and initial Owner before activation. First approved registrant becomes Owner. No public member self-signup; additional members by invitation. | Resolved; verification evidence and operations detail during design. |
| OD-002 | Workspace discovery during login | Authenticate globally first; auto-select one active Membership or present a selector for multiple active Memberships. Pre-tenant session is restricted. No public workspace slug/login URL required. | Resolved; API/session contracts to be finalized. |
| OD-003 | Global versus tenant-scoped identity | One global User; verified normalized email/mobile identifiers globally unique. | Resolved by ADR-0007. |
| OD-004 | Admin creation and permission administration | Fixed platform permission catalogue, one active preset role per Membership. Owner grants any preset. Admin manages Supervisor/Agent/Viewer only and cannot grant Owner/Admin or edit platform permissions. No custom roles or per-member overrides. | Resolved; detailed role-permission grants remain a design artifact. |
| OD-005 | Multiple Owners and ownership transfer | Multiple active Owners permitted; at least one active Owner always remains. Only Owner grants/revokes Owner. Transfer grants successor first, then demotes outgoing Owner. Platform recovery is separate and audited. | Resolved; recovery authority/evidence and concurrency tests remain design details. |
| OD-006 | Account setup and password recovery | Verified email required for provisioning. Single-use high-entropy setup link, 24-hour expiry, hash-only storage, resend invalidates prior unused link; recipient sets password. Separate password-reset flow. SMS setup delivery excluded. | Resolved; provider, rate limits and operational recovery detail remain. |
| OD-007 | Initial ticket intake | Authenticated manual single-ticket entry only. No CSV/bulk import, public email ingestion, external integration or customer-facing intake in MVP. | Resolved. |
| OD-008 | Recommendation and assignment | AI output is recommendation-only. Human review and explicit assignment are separate. No automatic model-driven assignment/reassignment. Owner/Admin/Supervisor assign; Agent works assigned tickets. | Resolved; detailed transitions and permission matrix remain design items. |
| OD-009 | Canonical intent/urgency/department taxonomy | Centrally managed, versioned catalogue `supportiq-core-1.0.0`; intents `billing`, `technical`, `complaint`, `general`; urgency `low`, `medium`, `high`, `critical` (ordinal 1–4); departments `billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`. One intent and urgency required; department is deterministic from intent and may be absent if unmapped. Unknown/ambiguous cases are not defaulted to General. | Resolved on 2026-12-26 by approval of SIQ-TAX-001 v0.1.0. Source-to-canonical dataset mappings remain separate ML/data gates. |
| OD-010 | Ticket/PII retention and deletion | A data-class retention/deletion schedule is mandatory before production; no universal duration assumed. Must cover identity/auth, tickets, predictions/reviews, tenant/platform audit, backups/exports and tenant termination. | Partially resolved; concrete periods/triggers and privacy/legal review are a production blocker. |
| OD-011 | Cross-tenant model improvement | Cross-tenant customer-data training/model improvement OFF by default; future opt-in requires explicit consent and new review. | Resolved for MVP. |
| OD-012 | MFA and SSO scope | Password + server-side sessions; Owner/Admin must use MFA before production, TOTP is MVP default; recovery codes hash-only and security actions audited. MFA optional for other roles. Enterprise SSO deferred. | Resolved; enrollment/recovery/session-assurance contracts remain. |

## 15. Stage 1.1 approval outcome

The owner approved this PRD on **2026-12-25**. Stage 1.1 is complete and this document is the approved product baseline.

The original PRD baseline approval did not close product choices. On 2026-12-25, the owner separately approved the SIQ-DP-001 MVP dispositions. On 2026-12-26, the owner approved the actual OD-009 catalogue through SIQ-TAX-001. Section 14 records the resolved product decisions; OD-010 concrete retention periods and privacy/legal review remain the production-use sub-gate.

Feature implementation remains gated by architecture and database/API design approval.

## 16. Approval record

| Field | Value |
|---|---|
| Document | SIQ-PRD-001 |
| Original baseline version | 0.1.0 |
| Current decision-updated version | 0.3.0 |
| Approval status | Approved product baseline |
| Owner approval date | 2026-12-25 |
| Next stage | Stage 1.2 — System Architecture and ADR review |
| Implementation authorization | Not granted by this PRD approval |

The approved PRD defines what SupportIQ should achieve. It does not by itself approve the architecture, detailed database schema, threat model, model release, or production deployment.


## 17. Stage 1.3 MVP product-decision approval

The owner approved all recommendations in SIQ-DP-001 version 0.1.0 on 2026-12-25. OD-001, OD-002, OD-004, OD-005, OD-006, OD-007, OD-008 and OD-012 are resolved for the MVP as described in Section 14. On 2026-12-26, the owner approved the actual OD-009 taxonomy catalogue through SIQ-TAX-001 v0.1.0. OD-010 is resolved at the governance-process level, but concrete retention periods and applicable privacy/legal review remain mandatory before production data use.

This approval updates product direction and authorizes detailed design updates only. It does not authorize executable SQL, Alembic migrations, ORM implementation, application endpoints, frontend features, production deployment or processing of real customer data.