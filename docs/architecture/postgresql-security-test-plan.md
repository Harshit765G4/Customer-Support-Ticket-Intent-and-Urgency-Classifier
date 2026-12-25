# SupportIQ — PostgreSQL Tenant Isolation and Security Integration Test Plan

**Document ID:** SIQ-TEST-001  
**Version:** 0.1.0  
**Status:** Owner-approved security integration-test design baseline — v0.1.0; test implementation remains gated  
**Stage:** 1.3.7 — Security and integration-test design  
**Related documents:** SIQ-ARCH-001, SIQ-DEC-001 v0.2.0, SIQ-DB-001 v0.2.0, SIQ-PHYS-001 v0.1.3, SIQ-API-001 v0.2.0, SIQ-RBAC-001 v0.1.0, SIQ-TICKET-001 v0.1.0  
**Prepared:** 2026-12-25

> This plan defines the owner-approved minimum PostgreSQL integration/security test coverage required for the MVP design. It is a test design, not code. SQLite mocks or unit tests alone cannot validate PostgreSQL RLS, composite foreign keys, role privileges, transaction-local settings, row locks or concurrent invariants.

## 1. Test environment and principles

- Run integration tests against a real PostgreSQL instance using the same supported major version and relevant extensions/configuration as the deployment target.
- Use isolated disposable databases/schemas for CI; do not connect test suites to production or developer customer data.
- Create separate principals for schema/migration ownership and `app_runtime`. Run application-path tests as `app_runtime`, not as a superuser or table owner.
- Seed at least two Tenants, two Users with memberships across tenants, Owner/Admin/Supervisor/Agent/Viewer memberships, and tickets/classification/review/assignment rows in both tenants.
- Use deterministic factories and transactions with rollback/cleanup; include independent concurrent connections for lock/race tests.
- Tests must verify externally observable behavior and database enforcement, not merely inspect helper functions.

## 2. Database principal and privilege tests

| ID | Scenario | Expected result |
|---|---|---|
| DB-001 | Inspect `app_runtime` role attributes | Not superuser, not BYPASSRLS, not table owner; no membership in privileged migration/backup roles. |
| DB-002 | Attempt DDL, TRUNCATE, ownership/role changes as `app_runtime` | Permission denied. |
| DB-003 | Attempt unauthorized UPDATE/DELETE on append-only predictions, reviews and audit rows | Permission denied. |
| DB-004 | Connect using migration owner in the API runtime path | Deployment/configuration test must detect and reject this misconfiguration. |
| DB-005 | Test restricted security/backup principals | Access only via separately approved procedures; never through ordinary tenant API credentials. |

## 3. RLS and tenant-isolation tests

Run each scenario against every tenant-owned table in SIQ-PHYS-001 v0.1.3.

| ID | Scenario | Expected result |
|---|---|---|
| RLS-001 | Query a tenant-owned table with no tenant context | No rows visible; writes rejected. |
| RLS-002 | Set Tenant A transaction context and read Tenant A rows | Only Tenant A rows visible. |
| RLS-003 | Under Tenant A context, query Tenant B IDs directly | No Tenant B data returned. |
| RLS-004 | Attempt INSERT with Tenant B tenant_id while Tenant A context is active | Rejected by RLS. |
| RLS-005 | Attempt UPDATE moving a Tenant A row to Tenant B | Rejected by WITH CHECK/RLS and tenant-aware constraints. |
| RLS-006 | Attempt DELETE using another Tenant's identifier | No cross-tenant row is changed. |
| RLS-007 | Join Ticket, Membership, Assignment, PredictionSnapshot, HumanReview and Audit rows across tenants | No cross-Tenant references can be created; unauthorized rows remain invisible. |
| RLS-008 | Combine multiple Membership policies | Pre-tenant own-membership policy does not widen any other tenant table's visibility. |
| RLS-009 | Change authenticated-user GUC to another User in an application-level test | Test documents that application-supplied GUC is not independent identity proof; SQL execution under compromised app_runtime is outside RLS-only protection. |

RLS-009 is a threat-model boundary, not a claim that a custom PostgreSQL GUC protects against arbitrary SQL execution. The architecture must continue to document this limitation.

## 4. Pre-tenant membership discovery tests

| ID | Scenario | Expected result |
|---|---|---|
| BOOT-001 | Authenticated global session with no active Tenant lists workspaces | Only the authenticated User's active Membership directory fields are returned. |
| BOOT-002 | User has memberships in multiple Tenants | Only those memberships are returned; selection by Membership reference activates exactly one. |
| BOOT-003 | Attempt to enumerate another User's memberships | No rows disclosed. |
| BOOT-004 | Before workspace selection, query tickets, role grants, invitations or audit events | Denied/empty; no tenant data path is available. |
| BOOT-005 | Missing/empty authenticated-user context | No membership discovery rows are visible. |
| BOOT-006 | Invalid, suspended or removed Membership selected | Activation fails and session remains restricted. |

## 5. Relational integrity and tenant-aware foreign-key tests

- Every tenant-owned row must reference its Tenant root.
- Every child-to-tenant-owned-parent relationship must use the required composite key and reject mismatched Tenant IDs.
- Session active Membership must belong to the session User and selected Tenant.
- Session rotation must reference a prior session for the same User.
- Workspace registration's verified identity must belong to the initial Owner User and be a verified email matching the submitted normalized address.
- MFA recovery code's factor must belong to the same User as the recovery code.
- HumanReview must reference a PredictionSnapshot for the same Tenant/Ticket and the same taxonomy version.
- PredictionOutputLabel and HumanReviewLabel must reference a label from the correct taxonomy version and label family.
- Assignment assignee and assigning Memberships must belong to the Ticket Tenant.
- Invalid combinations must fail at the database constraint boundary even when application validation is bypassed.

## 6. Authentication, token and MFA tests

| ID | Scenario | Expected result |
|---|---|---|
| AUTH-001 | Create a browser session | Only token hash is persisted; raw opaque token is not in DB/logs. |
| AUTH-002 | Login with invalid credentials | Generic error; do not reveal whether email/mobile/User exists. |
| AUTH-003 | Consume an invitation/setup link twice | First permitted consume succeeds; second is rejected. |
| AUTH-004 | Resend invitation/setup link | Previous unused token is revoked and cannot be consumed. |
| AUTH-005 | Consume an expired setup/reset token | Rejected; no credential or membership state change. |
| AUTH-006 | Inspect password reset records | Hash-only token; reset lifecycle separate from invitation token. |
| AUTH-007 | Inspect TOTP factor storage | Secret encrypted at rest; no plaintext secret in DB/logs/analytics. |
| AUTH-008 | Replay the same accepted TOTP time-step | Rejected; last accepted time-step cannot be reused. |
| AUTH-009 | Consume an MFA recovery code twice | Exactly one consumption succeeds. |
| AUTH-010 | Select Owner/Admin Membership without satisfying MFA | Session remains restricted; tenant-scoped endpoints are denied. |
| AUTH-011 | Select Supervisor/Agent/Viewer Membership | MFA may be optional under approved MVP policy; session follows configured assurance state. |
| AUTH-012 | Revoke/change credentials or disable account | Relevant sessions are invalidated/revoked according to the session design. |
| AUTH-013 | Remove the final enrolled factor from Owner/Admin | Must not create a path that bypasses mandatory MFA; require reviewed recovery/reauthentication flow. |

## 7. RBAC and API authorization tests

Use the owner-approved SIQ-RBAC-001 v0.1.0 as the expected role/permission matrix.

- Exercise each role/permission combination through HTTP/API requests, including direct identifier substitution.
- Verify Admin cannot invite, assign, suspend or demote Owner/Admin Memberships.
- Verify only Owner may grant/revoke Owner and that the platform permission catalogue cannot be edited through tenant APIs.
- Verify Agent can access only assigned tickets, cannot create/reassign Assignment, and cannot access another Agent's ticket by guessing its ID.
- Verify Viewer is read-only.
- Verify default-deny for missing role/permission, inactive Membership, revoked session and invalid Tenant context.
- Verify tenant API routes reject browser-provided Tenant IDs as authority.
- Verify CSRF protections on state-changing cookie-authenticated routes.

## 8. Owner invariant and concurrency tests

- Create a Tenant with two active Owners. Concurrently demote/remove both using separate connections; at most one transaction may commit, and the Tenant must retain at least one active Owner.
- Transfer ownership with the successor grant and confirmation in the same approved sequence before demoting the outgoing Owner.
- Attempt concurrent transfer, suspension and removal from competing transactions; verify every path uses the Tenant-root lock and a consistent lock order.
- Attempt Owner grant/revoke as Admin; reject.
- Verify every ownership event records the actor, target, action and timestamp.
- Test transaction rollback after lock acquisition; no partial Owner state may persist.

## 9. Ticket, classification and assignment tests

Use the owner-approved SIQ-TICKET-001 v0.1.0 workflow model.

- Ticket remains persisted when inference succeeds, fails, times out or returns invalid output.
- Successful ClassificationAttempt has exactly one PredictionSnapshot, one intent label and one urgency label; department may be absent.
- Failed attempts do not create invalid PredictionSnapshots and do not erase an earlier successful snapshot.
- PredictionSnapshot, HumanReview and audit history are immutable to normal runtime operations.
- HumanReview cannot refer to a PredictionSnapshot from another Tenant/Ticket/taxonomy version.
- HumanReview does not create Assignment implicitly.
- Concurrent assignment/reassignment cannot leave more than one current Assignment.
- Stale ticket version/ETag updates fail without silently overwriting concurrent changes.
- Invalid status transitions are rejected and every accepted transition is recorded.

## 10. Connection-pool and transaction-context tests

- Set Tenant A context, complete the transaction and reuse the same pooled connection for a Tenant B request; Tenant A context must not remain.
- Repeat with explicit rollback, exception, cancellation and nested service failure.
- Missing context must fail closed.
- Verify context is transaction-local and never set at session/connection scope.
- Verify tenant query predicates are still present alongside RLS (defense in depth).

## 11. Audit, privacy and safe-error tests

- Required administrative, ownership, auth, MFA, review and assignment events are recorded with actor/target/time.
- No raw password, session/setup/reset token, TOTP secret, recovery code or full ticket body appears in application logs, errors or audit metadata.
- Tenant users cannot read platform security events.
- Error responses do not disclose whether a global identity, company registration or another Tenant exists.
- Data retention/deletion tests must be added once OD-010 durations, legal holds, anonymization, backup/export and tenant termination rules are approved. Production-data use remains blocked until then.

## 12. CI and execution strategy

- Keep fast unit tests separate from PostgreSQL integration tests, but require both in CI before implementation can pass.
- Start a disposable PostgreSQL service/container for integration jobs; run migrations under the migration principal and the application tests under `app_runtime`.
- Collect per-table RLS coverage and report skipped/untested tenant-owned tables as failures.
- Run concurrency tests repeatedly with deterministic synchronization barriers, not arbitrary sleeps.
- Keep all test fixtures synthetic. Never load the TWCS, Banking77 or customer datasets into security integration fixtures.
- Require a passing test run against the actual PostgreSQL major version before any production schema approval is considered implementation-ready.

## 13. Approval boundary

The owner approved SIQ-TEST-001 v0.1.0 on 2026-12-26. The coverage, expected outcomes and CI strategy in this document are the approved security integration-test design baseline. The test suite, disposable PostgreSQL service, migrations, roles and live database remain implementation work and require separate authorization.


## Owner approval record — 2026-12-26

- **Owner response:** “approved”.
- **Approved document:** SIQ-TEST-001 v0.1.0.
- **Approved scope:** PostgreSQL runtime-role privilege checks, per-table RLS and cross-tenant checks, pre-tenant membership discovery, composite FK integrity, auth/setup/reset/MFA tests, RBAC API tests, last-Owner concurrency, ticket/classification/review/assignment tests, connection-pool context cleanup, audit/privacy/logging checks and CI strategy.
- **Dependencies:** SIQ-RBAC-001 v0.1.0 and SIQ-TICKET-001 v0.1.0 are owner-approved design baselines.
- **Not authorized:** Test implementation, creation of a PostgreSQL service/database, migrations, DB grants or production data use.
