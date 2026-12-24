# ADR-0005: Opaque server-side browser sessions in secure cookies

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The first-party web client requires authenticated browser access. The product must support logout, session revocation, account disablement, password changes, first-login restrictions and tenant-aware membership context.

## Decision

Use opaque, high-entropy session tokens delivered in **Secure, HttpOnly, SameSite cookies**. Store only a cryptographic hash of the session token in a server-side session table. Validate session, account status, membership and permissions on each request (or via a deliberately short, invalidatable cache).

Use CSRF protection for state-changing cookie-authenticated requests. Rotate sessions after login and security-sensitive events; revoke on logout, password change, credential reset and account suspension. Prefer same-origin browser/API routing.

Password storage decision: Argon2id using a maintained library and reviewed parameters. Temporary account activation should use a one-time, expiring setup flow; exact delivery method remains OD-006.

## Benefits

- No bearer token in browser localStorage.
- Server can revoke sessions immediately.
- Works naturally with first-party browser sessions and same-origin routing.
- Session lifetime and account state remain centrally controlled.

## Costs and risks

- Requires CSRF protection.
- Requires server-side session storage and cleanup.
- Cross-origin deployments need careful cookie policy and CORS design.

## Consequences

Do not store passwords, session tokens or reset tokens in browser localStorage or logs. MFA/SSO remains an open product scope decision.

## Alternatives considered

- JWT in localStorage: not selected because long-lived browser bearer tokens are difficult to revoke and exposed to script access.
- Stateless JWT-only session: not selected for the MVP because immediate session revocation and membership changes are requirements.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
