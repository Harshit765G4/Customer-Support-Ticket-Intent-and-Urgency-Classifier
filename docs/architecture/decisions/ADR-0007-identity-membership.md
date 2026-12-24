# ADR-0007: Global user identity with tenant-scoped memberships

**Status:** Proposed — resolves PRD OD-002 and OD-003 if accepted  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The PRD requires login by email or mobile number and also requires isolation across multiple companies. A person may need to belong to more than one company. A login identifier alone may therefore not uniquely identify the active tenant membership.

## Decision proposal

Separate:

- **Global User:** person/account principal and credential lifecycle.
- **Verified Identity:** normalized email and/or phone identifiers attached to the global user.
- **Tenant Membership:** link between the global user and one tenant, with membership status and tenant-scoped role.

A user can have multiple tenant memberships but one global credential. Login either starts from a tenant-specific URL/workspace slug or authenticates the global user and presents only that user's authorized workspace memberships. The active tenant is selected explicitly and stored in a server-side session context.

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

No request is authorized merely because the global user authenticated. Every operation requires an active tenant membership and permissions in that tenant. This ADR proposes a resolution; it is not accepted yet.

## Review questions

- Approve global identity plus tenant-scoped memberships?
- Should email and phone be globally unique, or unique only within a tenant?
- Should workspace selection happen before login or after credential verification?
