# SupportIQ — Ticket Lifecycle, Review and Assignment State Model

**Document ID:** SIQ-TICKET-001  
**Version:** 0.1.0  
**Status:** Owner-approved workflow design baseline — v0.1.0; implementation remains gated  
**Stage:** 1.3.6 — Ticket workflow design  
**Related documents:** SIQ-PRD-001 v0.2.0, SIQ-DEC-001 v0.2.0, SIQ-DOM-001 v0.2.0, SIQ-PHYS-001 v0.1.3, SIQ-API-001 v0.2.0, SIQ-RBAC-001 v0.1.0  
**Prepared:** 2026-12-25

> This document defines the owner-approved MVP ticket, classification, human-review and assignment state model. The product-approved rules remain: manual single-ticket intake, AI recommendation-only, human review distinct from assignment, explicit human assignment, and no automatic model-driven assignment/reassignment. Implementation-level persistence and API details remain separately gated.

## 1. Workflow boundaries

Keep four lifecycles distinct:

1. **Ticket lifecycle:** operational work state (open/in progress/resolved/closed).
2. **Classification lifecycle:** one or more attempts to obtain a model recommendation.
3. **Human-review lifecycle:** immutable decisions about a specific PredictionSnapshot.
4. **Assignment lifecycle:** immutable assignment history with at most one current assignment.

A classification failure must not lose or close a ticket. A HumanReview must never mutate its PredictionSnapshot. A HumanReview must not silently create or change an Assignment. A model output must never create or change an Assignment.

## 2. Proposed Ticket status vocabulary

| Status | Meaning |
|---|---|
| `open` | Ticket is recorded and awaits work/triage. |
| `in_progress` | An authorized member is actively working the ticket. |
| `resolved` | The reported issue/request is considered addressed by the workspace. |
| `closed` | Workspace has explicitly closed the resolved ticket; no ordinary work remains. |

These are ticket work states only. Classification state such as pending, succeeded, failed or needs-review is not a Ticket status.

## 3. Proposed ticket transition table

| Current status | Next status | Permitted actor (recommendation) | Conditions |
|---|---|---|---|
| New ticket | `open` | System, after durable ticket creation | Always; inference may still be pending. |
| `open` | `in_progress` | Assigned Agent, Supervisor, Admin, Owner | Actor must have transition permission and correct ticket scope; Agent must be the active assignee. |
| `open` | `resolved` | Supervisor, Admin, Owner | Direct resolution should require a reason; Agent may resolve only an assigned ticket from in-progress under this proposal. |
| `in_progress` | `open` | Supervisor, Admin, Owner | Used to return work to the queue; end current Assignment in the same transaction if unassigned. |
| `in_progress` | `resolved` | Assigned Agent, Supervisor, Admin, Owner | Actor must have transition permission; Agent must be current assignee. |
| `resolved` | `in_progress` | Supervisor, Admin, Owner | Reopen with a reason; preserve prior resolution event. |
| `resolved` | `closed` | Supervisor, Admin, Owner | Explicit close action; record actor and timestamp. |
| `closed` | `open` | Admin, Owner | Exceptional reopen with mandatory reason and audit event. |

No other transition is valid by default. Reject illegal transitions with a stable conflict/validation error. The final matrix must be reconciled with SIQ-RBAC-001 before the API contract is frozen.

## 4. Ticket creation and inference sequence

1. Authenticated active Membership submits a single manual ticket.
2. Validate subject/body length and allowed content; derive Tenant/creator from the session, never the request's tenant_id.
3. Persist the Ticket in `open` state before invoking inference.
4. Create a ClassificationAttempt with a positive attempt number and status `pending`.
5. Invoke the internal inference service using the bounded synchronous call in ADR-0006.
6. If inference returns valid supported output, commit exactly one PredictionSnapshot and the required intent and urgency labels. Department output may be absent if there is no approved mapping.
7. If inference times out, fails or returns invalid output, mark the attempt with a safe error code and keep the Ticket available in `open` for human handling. Do not fabricate a PredictionSnapshot.
8. Return the Ticket and its classification outcome separately. The API must never imply that creation failed just because inference failed.

A subsequent explicit reclassification creates a new ClassificationAttempt and, only on valid success, a new immutable PredictionSnapshot. A failed newer attempt does not erase or overwrite an earlier successful snapshot.

## 5. Human review model

### 5.1 Decisions

A HumanReview references one Ticket, one immutable PredictionSnapshot, the exact taxonomy version used by that prediction, and the acting reviewer Membership.

Recommended decisions:
- `accept`: reviewer accepts the prediction labels as shown.
- `correct`: reviewer changes one or more supported labels.
- `override`: reviewer explicitly replaces the recommendation with a human-selected outcome.

### 5.2 Rules

- HumanReview is append-only from the normal API runtime perspective.
- Every review references a PredictionSnapshot belonging to the same Tenant and Ticket.
- Review labels must belong to the PredictionSnapshot's taxonomy version and correct label family.
- The initial single-label design permits at most one label per family in a review.
- A later review of the same snapshot creates a new HumanReview; it does not update an earlier review.
- Keep model output, raw score semantics, taxonomy version and reviewer outcome distinct.
- Do not promote human review data into training automatically. OD-011 remains cross-tenant training OFF by default.

### 5.3 Review-required/failure cases

When a successful prediction requires human review, preserve the Ticket in its current work state and surface a separate review-required flag/state. If inference produced no PredictionSnapshot, the workflow must support a recorded manual triage decision before assignment; the exact event/entity used to represent manual triage is an open design detail.

## 6. Proposed Assignment lifecycle

Assignment is a separate explicit action and follows human triage/review.

- Eligible assignees are active Supervisor or Agent Memberships in the same Tenant. Owner/Admin are not default assignees; enabling privileged-role assignment would require a later explicit policy revision.
- Only Owner/Admin/Supervisor may create, end or replace an Assignment.
- Agent cannot assign themselves, another Agent or any other Membership.
- At most one Assignment is current for a Ticket. A current Assignment has `ended_at IS NULL`.
- Reassignment is one transaction: lock the Ticket row, end the previous current Assignment, create the new Assignment, record the actor/reason, then commit.
- Unassignment ends the current Assignment without creating a replacement; a reason is required.
- A historical Assignment is never overwritten or deleted by normal runtime operations.
- Assignment is not inferred from department, prediction label, model score or reviewer action.

**Index proposal:** partial unique index on `(tenant_id, ticket_id) WHERE ended_at IS NULL` after confirming the final state model. Use a row lock/transaction to serialize competing assignments. All assignment references must use tenant-aware composite foreign keys.

## 7. Status history and optimistic concurrency

The physical schema currently lists `ticket_status_events` as conditional. Recommended direction:

- Retain a dedicated append-only `ticket_status_events` (or a single clearly typed `ticket_events`) table if the API needs ticket timeline queries, transition validation or operational audit beyond generic TenantAuditEvent.
- Each status event records Ticket, Tenant, previous/new status, actor Membership (nullable only for system events), timestamp, safe reason code and request correlation.
- Do not store full ticket content or credentials in event metadata.
- Add a monotonically increasing Ticket version (or a documented equivalent) for compare-and-swap updates.
- Require an expected version/ETag for conflicting status or assignment changes; stale requests return a conflict and do not silently overwrite newer state.

Whether a dedicated event table and Ticket version column are required is a physical/API design decision to be approved before DDL.

## 8. Cross-workflow invariants

- Ticket is durable before inference.
- Ticket status is independent of ClassificationAttempt status.
- PredictionSnapshot is immutable and at most one is committed per successful ClassificationAttempt.
- Successful output includes one intent and one urgency label; department can be missing.
- HumanReview references the same Ticket/Tenant/PredictionSnapshot/taxonomy version.
- Assignment requires an explicit authorized human command; model output/review cannot create it implicitly.
- At most one current Assignment exists; historical assignments are append-only.
- Agent scope is assigned-ticket only; Agent cannot assign/reassign.
- Every transition/assignment/review writes the required tenant audit event.
- Tenant isolation applies to all lookups, parent references and history.
- On any database/inference failure, preserve the Ticket and return a safe, recoverable state.

## 9. Required tests

- Ticket persists when inference returns valid output, timeout, service error, invalid output or connection failure.
- Every valid transition succeeds for an authorized actor; every invalid transition is rejected.
- Agent cannot operate on another Agent's ticket or change assignment.
- Viewer cannot mutate tickets or assignments.
- Concurrent assignment attempts cannot leave two current assignments.
- Reassignment ends the prior Assignment and creates a new row atomically.
- Stale version/ETag requests fail without changing the current state.
- Review labels must match the prediction's taxonomy version and family.
- PredictionSnapshot, HumanReview and event history cannot be edited/deleted by ordinary runtime operations.
- Reclassification failure does not erase the last successful PredictionSnapshot.
- Cross-Tenant ID substitution is rejected by both application checks and database constraints.

## 10. Approval boundary

The owner approved SIQ-TICKET-001 v0.1.0 on 2026-12-26. The status vocabulary, transition table, role restrictions, Supervisor/Agent assignee set, assignment uniqueness and optimistic-concurrency direction are the approved MVP workflow design baseline. The precise persistence choice for ticket history and the event/entity representation for manual triage must be finalized in the physical/API detail pass before DDL. This approval does not authorize endpoint implementation, DDL or migrations.


## Owner approval record — 2026-12-26

- **Owner response:** “approved”.
- **Approved document:** SIQ-TICKET-001 v0.1.0.
- **Approved scope:** Separation of Ticket, ClassificationAttempt, PredictionSnapshot, HumanReview and Assignment lifecycles; the proposed Ticket status vocabulary and transition permissions; explicit-human-assignment rule; one-current-assignment invariant; Agent assigned-ticket-only behavior; and optimistic-concurrency direction.
- **Assignee rule:** Active Supervisor and Agent Memberships are eligible by default. Owner/Admin are excluded from the default assignee pool unless a later explicit policy revision enables them.
- **Remaining detail:** Select the exact event/history persistence representation and manual-triage record representation during the final physical/API design pass. These are not permission to create DDL now.
- **Not authorized:** Ticket endpoints, migrations, ORM implementation, frontend workflow or live database changes.
