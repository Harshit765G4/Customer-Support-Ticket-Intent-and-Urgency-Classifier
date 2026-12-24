# ADR-0004: Shared-schema tenant isolation with PostgreSQL RLS

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

Every company must be isolated from all other companies. The initial deployment should remain operable without one database per customer, while protecting against missing filters, identifier substitution and cross-tenant relationships.

## Decision

Use a **shared PostgreSQL database and shared schema** for the initial release. Every tenant-owned table has a non-null `tenant_id`. Combine:

1. Server-derived tenant context in the authenticated request.
2. Tenant-scoped repository/query APIs.
3. Composite foreign keys and tenant-aware uniqueness.
4. PostgreSQL Row-Level Security on tenant-owned tables.
5. Negative isolation tests, including tests with pooled connections.

Set the active tenant with transaction-local database context (for example, transaction-local `set_config`) and reset automatically at transaction end. The application DB role must not be a superuser or bypass RLS. Migration/owner roles are separate from the runtime role.

## Benefits

- Lower operational overhead than database-per-tenant.
- Defence in depth against application query mistakes.
- Referential integrity can prohibit cross-tenant links.
- Supports future tenant migration or sharding if needed.

## Costs and risks

- A missing or incorrectly scoped transaction context can deny valid work or cause a security bug if implemented incorrectly.
- Connection pooling and background workers need explicit tenant context.
- RLS policies increase migration and test complexity.

## Consequences

No tenant-owned table may be added without a tenant-ownership decision and corresponding isolation test. App-layer scoping alone is insufficient. RLS is not a replacement for RBAC or object-level authorization.

## Alternatives considered

- Database per tenant: stronger physical separation but greater provisioning/migration/operations overhead for the initial product.
- Schema per tenant: still creates migration and operational complexity and is not selected for the MVP.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
