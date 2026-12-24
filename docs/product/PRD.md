# SupportIQ — Product Requirements Document (PRD)

**Document ID:** SIQ-PRD-001  
**Version:** 0.1.0  
**Status:** Approved product baseline — architecture and implementation remain separately gated  
**Stage:** 1.1 — Product Requirements  
**Last updated:** 2026-12-25  
**Repository branch:** `stage1/product-architecture-2026-12-24`

> Owner approval recorded on 2026-12-25. This PRD is the approved product baseline for architecture work. Approval does not silently close the open decisions in Section 14, approve architecture/implementation, or authorize feature coding.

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

The following roles are proposed defaults and need approval as part of the permission matrix.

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
- The exact permission catalog, role defaults, user-level overrides, and whether custom roles are allowed remain architecture decisions for review in Stage 1.2.

## 6. Core user journeys

### 6.1 Company registration and first Owner

1. A company representative registers a workspace.
2. The registration flow captures the minimum company and initial Owner information.
3. The system creates a tenant/workspace and associates the registering user with the Owner role.
4. The Owner completes any required verification and account-security steps.
5. The Owner reaches the workspace dashboard.

The first registered user becoming Owner is an established product requirement. Whether public self-service registration is enabled, invitation-only, or approval-gated is still open.

### 6.2 Owner provisions a member

1. An Owner or suitably permissioned Admin opens user management.
2. The administrator enters the member's name, email address, mobile number, role, and temporary password.
3. The system validates the fields and confirms that the administrator may create that role.
4. The account is created within the current tenant only.
5. The member signs in using their email address or mobile number plus password.
6. On first login, the member must change the temporary password before accessing normal workspace features.
7. The account creation and first-login security events are audited.

Temporary passwords must never be stored in plaintext, written to logs, or exposed again after creation. The secure delivery and reset mechanism requires a Stage 1.2 decision.

### 6.3 Member login

- Members can identify themselves using email or mobile number and a password.
- Authentication must resolve the correct tenant and account unambiguously.
- A member with a first-login password-change requirement must be restricted to the password-change flow until completion.
- Disabled, suspended, or removed accounts must not authenticate.
- Authentication errors must not disclose whether an email, phone number, or company exists.

**Important unresolved issue:** email/phone login across multiple tenants needs an unambiguous workspace-discovery strategy (for example, workspace slug/code, tenant-aware login URL, or globally unique identity). This must be decided before authentication implementation.

### 6.4 Ticket classification and triage

1. An authorized user submits or opens a ticket through an approved intake method.
2. The system validates and records the ticket under the active tenant.
3. The classification service returns the supported intent, urgency, confidence information, and department-routing tag.
4. The UI clearly presents the prediction and its limitations.
5. Unsupported, low-confidence, or policy-defined critical cases are marked for human review.
6. An authorized user can accept, correct, or override the prediction.
7. The final decision, actor, timestamp, and permitted reason are recorded.
8. The system retains the model/version metadata needed to reproduce and audit the decision.

Ticket intake methods (manual entry, CSV import, API, or integrations) and whether routing is a recommendation or an automatic assignment are open MVP-scope decisions. The initial safe default is to display a routing recommendation and require human confirmation.

### 6.5 User, role, and permission administration

- Authorized administrators can list, create, disable, and update members within their tenant.
- Administrators cannot grant permissions beyond their own administrative authority.
- The Owner can assign approved role presets and manage permitted feature-level exceptions.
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

### 8.1 Initial taxonomy

The current product concept uses these intent classes:

- Billing
- Technical
- Complaint
- General

The current urgency taxonomy is:

- Low
- Medium
- High
- Critical

A department-routing tag must be derived from an approved and versioned mapping. The exact department list and mapping rules must be approved before model/API contracts are frozen.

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
  "department": "billing_support",
  "confidence": {
    "intent": null,
    "urgency": null
  },
  "review_required": true,
  "model_version": "pending"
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
- [x] Intent and urgency taxonomy baseline plus department-routing requirement (mapping and routing behavior remain OD-008 and OD-009).
- [x] Human-review, correction, and audit expectations.
- [x] Privacy, tenant-isolation, and model-readiness constraints.
- [x] MVP versus later-phase scope.

Approval of this PRD does not approve the detailed architecture, database schema, threat model, model release, or production deployment. Those remain separate Stage 1 deliverables.

## 14. Open decisions for Stage 1.2 review

| ID | Decision | Why it matters | Current safe default |
|---|---|---|---|
| OD-001 | Public self-service company registration or invitation/approval-gated registration? | Abuse prevention and onboarding | Registration creates a tenant only after minimum verification; no public member signup |
| OD-002 | How does a member select a tenant when logging in with email or phone? | Identity ambiguity across companies | Workspace slug/code or tenant-specific login URL |
| OD-003 | Are email and phone unique globally or only within a tenant? | Account lookup and account lifecycle | Tenant-scoped membership identity plus an explicit login resolver |
| OD-004 | Who may create Admins and edit permissions? | Privilege escalation prevention | Owner only for Owner/Admin role grants; Admin scope limited by Owner policy |
| OD-005 | Can a tenant have more than one Owner, and how is ownership transferred? | Recovery and continuity | One designated primary Owner with audited transfer; co-owners require explicit design |
| OD-006 | How are temporary passwords delivered? | Credential security | One-time setup/reset link preferred; never display or log plaintext credentials |
| OD-007 | What is the initial ticket intake method? | Determines UI, schema, and API | Manual single-ticket entry first; CSV/API intake only if approved |
| OD-008 | Is department routing a recommendation, manual assignment, or automatic assignment? | Prevents unintended work reassignment | Recommendation plus human confirmation |
| OD-009 | What department list and taxonomy version are authoritative? | Training labels and API/UI consistency | Versioned centrally managed taxonomy |
| OD-010 | What ticket/PII retention and deletion policy applies? | Privacy, compliance, and storage design | Data minimization; retention period must be approved before production |
| OD-011 | Can customers opt in to using their data for model improvement? | Cross-tenant data governance | No cross-tenant training by default |
| OD-012 | Is there a need for SSO, MFA, or enterprise identity providers in the first release? | Auth architecture and customer expectations | Secure password login first; MFA/SSO scope decided before auth implementation |

## 15. Stage 1.1 approval outcome

The owner approved this PRD on **2026-12-25**. Stage 1.1 is complete and this document is the approved product baseline.

The open decisions in Section 14 remain explicitly unresolved. They are not implicitly accepted by approval of the overall PRD. Stage 1.2 must present recommended technical/product resolutions for owner review. Decisions affecting identity, login, intake, permissions, and routing must be closed or explicitly deferred before Stage 1.3 freezes database and API contracts.

Feature implementation remains gated by architecture and database/API design approval.

## 16. Approval record

| Field | Value |
|---|---|
| Document | SIQ-PRD-001 |
| Approved version | 0.1.0 |
| Approval status | Approved product baseline |
| Owner approval date | 2026-12-25 |
| Next stage | Stage 1.2 — System Architecture and ADR review |
| Implementation authorization | Not granted by this PRD approval |

The approved PRD defines what SupportIQ should achieve. It does not by itself approve the architecture, detailed database schema, threat model, model release, or production deployment.
