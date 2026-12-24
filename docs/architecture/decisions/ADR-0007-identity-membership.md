# ADR-0007: Global user identity with tenant-scoped memberships

**Status:** Accepted — resolves PRD OD-003; OD-002 explicitly deferred to Stage 1.3  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The PRD requires login by email or mobile number and also requires isolation across multiple companies. A person may need to belong to more than one company. A login identifier alone may therefore not uniquely identify the active tenant membership.

## Decision

Separate:

- **Global User:** person/account principal and credential lifecycle.
- **Verified Identity:** normalized email and/or phone identifiers attached to the global user.
- **Tenant Membership:** link between the global user and one tenant, with membership status and tenant-scoped role.

A user can have multiple tenant memberships but one global credential. The exact login-discovery interaction (workspace selection before credentials versus authentication followed by selection from authorized memberships) remains PRD OD-002 and is deferred to Stage 1.3. Regardless of the chosen interaction, an active tenant membership must be established before tenant-scoped operations, and the active tenant context is stored in the server-side session.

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

No request is authorized merely because the global user authenticated. Every operation requires an active tenant membership and permissions in that tenant. This accepted ADR resolves PRD OD-003 by selecting a global identity with globally unique, normalized and verified email/phone identifiers. PRD OD-002 remains deferred: Stage 1.3 must choose the exact workspace-discovery interaction.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
