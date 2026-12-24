# ADR-0003: PostgreSQL as the primary relational database

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

SupportIQ requires relational integrity among tenants, users, memberships, roles, tickets, model predictions, reviews and audit events. It also needs transactions, constraints and strong row-level access controls.

## Decision

Use **PostgreSQL** as the primary database, **SQLAlchemy** for data access and **Alembic** for versioned schema migrations.

Use explicit foreign keys and unique constraints. Keep business logic in application services rather than embedding it in ad hoc SQL in route handlers. Migrations are reviewed, tested against an empty database and an upgrade path before release.

## Benefits

- Mature relational transactions and referential integrity.
- Constraints can protect tenant relationships.
- PostgreSQL Row-Level Security can add defence in depth.
- SQLAlchemy/Alembic provide a maintainable Python persistence toolchain.

## Costs and risks

- Requires migration discipline and explicit transaction boundaries.
- RLS and connection pooling require careful context handling.
- Database schema must be designed before feature implementation.

## Consequences

No SQLite production target. SQLite may be used only for isolated unit tests if it does not mask PostgreSQL-specific behavior; integration and security tests must run against PostgreSQL.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
