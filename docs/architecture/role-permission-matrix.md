# SupportIQ — MVP Role and Permission Matrix

**Document ID:** SIQ-RBAC-001  
**Version:** 0.1.0  
**Status:** Owner-approved authorization design baseline — v0.1.0; implementation remains gated  
**Stage:** 1.3.5 — Authorization design  
**Related documents:** SIQ-PRD-001 v0.2.0, SIQ-DEC-001 v0.2.0, SIQ-DOM-001 v0.2.0, SIQ-DB-001 v0.2.0, SIQ-PHYS-001 v0.1.3, SIQ-API-001 v0.2.0  
**Prepared:** 2026-12-25

> This document defines the owner-approved server-side role-to-permission matrix for the five MVP role presets. It does not create database grants or application authorization code. All checks must be enforced by the API; hiding UI controls is not authorization.

## 1. Approved authorization constraints

The following product decisions are fixed by SIQ-DEC-001:

- One active preset role per Membership.
- Fixed platform-managed presets: Owner, Admin, Supervisor, Agent and Viewer.
- No tenant-custom roles, multiple active roles per Membership or per-member allow/deny overrides.
- Owner may grant any approved preset, including Owner/Admin.
- Admin may provision/manage Supervisor, Agent and Viewer only; Admin cannot grant Owner/Admin or change the platform permission catalogue.
- Multiple active Owners are allowed, but every Tenant must retain at least one active Owner.
- Only an active Owner may grant or revoke the Owner preset. Ownership transfer is successor-first and audited.
- Owner/Admin/Supervisor may assign/reassign tickets. Agents work on assigned tickets and cannot assign/reassign.
- Authorization derives from the authenticated User, active Membership, Tenant, role and resource scope. Default deny applies.

## 2. Permission catalogue

This matrix uses the permission identifiers already listed in SIQ-API-001 Section 10. It does not silently add new permission codes.

| Permission | Capability |
|---|---|
| `workspace.read` | Read current workspace profile. |
| `workspace.manage` | Update approved workspace settings. |
| `members.read` | List/read workspace Memberships. |
| `members.create` | Create member invitations/provisioning workflows. |
| `members.update` | Update permitted Membership profile fields. |
| `members.manage` | Suspend/reactivate permitted Memberships. |
| `roles.read` | Read fixed role presets and permission catalogue. |
| `roles.assign` | Assign an allowed preset role to a Membership. |
| `roles.manage` | Manage role definitions/grants; reserved only for a future approved custom-role phase and not granted in MVP. |
| `tickets.create` | Create one ticket manually. |
| `tickets.read` | Read tenant tickets subject to resource scope. |
| `tickets.update` | Update permitted ticket metadata. |
| `tickets.classify` | Request a classification attempt/reclassification. |
| `tickets.review` | Accept/correct/override a prediction through a HumanReview. |
| `tickets.assign` | Create/end/reassign a human Assignment. |
| `tickets.transition` | Apply a permitted ticket lifecycle transition. |
| `classification.read` | Read prediction, attempt and review state. |
| `taxonomy.read` | Read supported platform taxonomy versions/labels. |
| `audit.read` | Read permitted tenant audit events. |
| `reports.read` | Read approved tenant operational summaries. |

## 3. Recommended role-to-permission matrix

Legend: **Yes** = allowed within the role's scope; **Scoped** = allowed only with the restrictions in Section 4; **No** = denied.

| Permission | Owner | Admin | Supervisor | Agent | Viewer |
|---|---:|---:|---:|---:|---:|
| `workspace.read` | Yes | Yes | Yes | Yes | Yes |
| `workspace.manage` | Yes | Yes | No | No | No |
| `members.read` | Yes | Yes | No | No | No |
| `members.create` | Yes | Scoped | No | No | No |
| `members.update` | Yes | Scoped | No | No | No |
| `members.manage` | Yes | Scoped | No | No | No |
| `roles.read` | Yes | Yes | Yes | Yes | Yes |
| `roles.assign` | Yes | Scoped | No | No | No |
| `roles.manage` | No | No | No | No | No |
| `tickets.create` | Yes | Yes | Yes | Yes | No |
| `tickets.read` | Yes | Yes | Yes | Scoped | Yes |
| `tickets.update` | Yes | Yes | Yes | Scoped | No |
| `tickets.classify` | Yes | Yes | Yes | Scoped | No |
| `tickets.review` | Yes | Yes | Yes | No | No |
| `tickets.assign` | Yes | Yes | Yes | No | No |
| `tickets.transition` | Yes | Yes | Yes | Scoped | No |
| `classification.read` | Yes | Yes | Yes | Scoped | Yes |
| `taxonomy.read` | Yes | Yes | Yes | Yes | Yes |
| `audit.read` | Yes | Yes | No | No | No |
| `reports.read` | Yes | Yes | Yes | No | Yes |

This matrix is conservative for privileged actions. The owner should explicitly review whether Agents should be allowed to submit HumanReviews, whether Supervisors should read member directories/audit events, and whether Viewers should read full ticket content or only redacted/read-only views. OD-010's PII/retention schedule may constrain Viewer ticket visibility.

## 4. Mandatory scope restrictions

### 4.1 Owner

- May exercise all MVP tenant capabilities.
- May assign any of the five preset roles, including Owner/Admin.
- May grant/revoke Owner only while an active Owner remains.
- Cannot use a tenant route to perform platform-level recovery.
- Cannot bypass tenant isolation, audit or retention controls.

### 4.2 Admin

- May manage workspace settings and non-privileged Memberships.
- `members.create`, `members.update` and `members.manage` must reject target Memberships with Owner or Admin roles.
- May invite/assign Supervisor, Agent or Viewer; cannot grant Owner/Admin, including by changing a request payload directly.
- Cannot edit platform permission definitions or grant `roles.manage`.
- Cannot perform platform recovery or bypass mandatory Owner/Admin MFA.

### 4.3 Supervisor

- May read and manage tickets within the active Tenant.
- May review predictions and perform explicit assignment/reassignment.
- Cannot create/suspend Memberships or assign privileged roles by default.
- Cannot read tenant audit data by default; the owner may expand this only through an explicit matrix revision.

### 4.4 Agent

- May create tickets and work on tickets assigned to their active Membership.
- Ticket reads, updates, classification requests and transitions are restricted to assigned tickets, except separately approved shared queues.
- Cannot create/end/reassign Assignment records.
- Cannot accept/correct/override model outputs under this conservative recommendation; can request Supervisor review through an approved workflow if one is later added.
- Cannot read member directories or audit records.

### 4.5 Viewer

- Read-only workspace/ticket/report access; no mutation permissions.
- Ticket body visibility remains subject to the approved PII/data-retention policy and may be narrowed to redacted views.
- Cannot see member directories, audit logs or platform security events.

## 5. Authorization evaluation algorithm

For every protected request, the API must:

1. Validate the opaque server-side session and global User status.
2. Require selected active Tenant and Membership unless the route is explicitly part of the restricted global-auth/workspace-selection flow.
3. Confirm the Membership belongs to the session User and active Tenant.
4. Confirm Membership and Tenant are active.
5. Resolve the one active preset role and its platform permission grants.
6. Evaluate the required permission and resource-level restriction (for example, Agent may access only assigned tickets).
7. Apply tenant scope in application queries and PostgreSQL transaction-local RLS context.
8. Record required business/security audit events without logging credentials, tokens or full ticket bodies.
9. Fail closed when role, session, tenant context or permission resolution is missing/ambiguous.

The client may request actions but cannot supply authoritative role, permission, Tenant or Membership values.

## 6. Role administration invariants

- One active preset role exists per Membership.
- An actor cannot grant a role above their allowed grant set.
- Admin cannot grant Owner/Admin or modify platform role/permission catalogue entries.
- Owner grant/revocation and ownership transfer are serialized on the Tenant root row.
- Every demotion/suspension/removal/transfer of an Owner re-checks the at-least-one-active-Owner invariant while holding the Tenant lock.
- Role changes are audited with actor Membership, target Membership, old/new role, timestamp and request correlation identifier.
- Permission changes are not supported as tenant-customizable operations in MVP.

## 7. Required authorization test scenarios

- Exercise every permission/role cell in the matrix through the API, not just helper functions.
- Verify Agent access is restricted to assigned tickets, including direct ID substitution.
- Verify Viewer cannot mutate tickets, memberships, role assignments or assignments.
- Verify Admin cannot grant Owner/Admin or change a privileged Membership's status.
- Verify only Owner may grant/revoke Owner and last-Owner removal fails under concurrent requests.
- Verify `roles.manage` is denied for all five MVP roles.
- Verify role changes invalidate relevant authorization caches/sessions before they can be used.
- Verify missing/ambiguous role or membership data results in default deny.
- Verify all checks still hold when requests bypass the frontend and call the API directly.

## 8. Approval boundary

The owner approved SIQ-RBAC-001 v0.1.0 on 2026-12-26. This matrix is the approved MVP authorization design baseline; permission seeding, database grants, endpoint code, frontend controls and runtime authorization remain separately gated.


## Owner approval record — 2026-12-26

- **Owner response:** “approved”.
- **Approved document:** SIQ-RBAC-001 v0.1.0.
- **Approved scope:** Five-role permission matrix, fixed-catalogue/default-deny model, Owner/Admin privilege boundaries, Supervisor ticket-review/assignment authority, Agent assigned-ticket scope and Viewer read-only scope.
- **Consistency clarification while recording approval:** `tickets.create` is denied to Viewer. Section 4.5 defines Viewer as read-only; the permission matrix now agrees with that rule.
- **Remaining detail:** Platform-level Owner recovery authority/evidence remains a separate design item. This matrix does not grant tenant roles platform-recovery authority.
- **Not authorized:** Permission seed data, database grants, endpoint/frontend implementation or runtime authorization changes.
