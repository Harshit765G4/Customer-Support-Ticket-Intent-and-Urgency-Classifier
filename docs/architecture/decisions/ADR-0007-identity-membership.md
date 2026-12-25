# ADR-0007: Global user identity with tenant-scoped memberships

**Status:** Accepted — resolves PRD OD-003 and OD-002  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The PRD requires login by email or mobile number and also requires isolation across multiple companies. A person may need to belong to more than one company. A login identifier alone may therefore not uniquely identify the active tenant membership.

## Decision

Separate:

- **Global User:** person/account principal and credential lifecycle.
- **Verified Identity:** normalized email and/or phone identifiers attached to the global user.
- **Tenant Membership:** link between the global user and one tenant, with membership status and tenant-scoped role.

A User can have multiple tenant memberships but one global credential. The approved OD-002 flow authenticates the global User first, automatically selects the only active Membership, or presents a workspace selector containing only that User's active Memberships when several exist. The pre-tenant session is restricted to account-security and workspace-selection routes. An active tenant Membership must be established before tenant-scoped operations, and the active tenant context is stored in the server-side session.

Email and phone identifiers are globally unique after normalization and verification in this proposal. If product policy requires the same email/phone to represent separate people in separate companies, select tenant-scoped identities instead and accept the need for a workspace selector at login.

## Benefits

- One person can work with multiple company workspaces without duplicate credentials.
- Login identity and tenant authorization remain separate.
- Membership suspension in one company need not disable a user's other company membership.

## Costs and risks

- Requires a careful workspace selection/discovery UX.
- Email/phone verification and account recovery become global identity concerns.
- Global identifier uniqueness may not fit all B2B customer directories.

## Consequences

No request is authorized merely because the global user authenticated. Every operation requires an active tenant membership and permissions in that tenant. This accepted ADR resolves PRD OD-003 by selecting a global identity with globally unique, normalized and verified email/phone identifiers. The owner separately resolved OD-002 on 2026-12-25 through SIQ-DP-001: authenticate first, then select from only the User's active Memberships.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.


## OD-002 product-decision update — 2026-12-25

Owner-approved Stage 1.3 disposition: authenticate the global User first, auto-select one active Membership or require workspace selection when multiple active Memberships exist; do not require a public workspace slug/login URL for MVP. This updates the detailed interaction without changing ADR-0007's global identity decision.
