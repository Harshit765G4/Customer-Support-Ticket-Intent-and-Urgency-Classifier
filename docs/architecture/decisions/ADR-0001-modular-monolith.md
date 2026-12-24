# ADR-0001: Modular monolith for the core application API

**Status:** Proposed — owner review required  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The first SupportIQ release requires tightly related operations for tenant membership, authorization, ticket workflows, reviews and audit records. These workflows require transactional consistency and frequent cross-domain checks. The team needs a maintainable starting point without taking on premature distributed-systems complexity.

## Decision proposal

Build the core FastAPI application as a **modular monolith**. Keep clear internal modules (identity, tenancy, authorization, tickets, classification orchestration, review, audit and reporting) with explicit service/repository boundaries. Deploy the API as one application unit initially.

The ML inference runtime remains a separately deployable internal service under ADR-0006.

## Benefits

- One transactional boundary for core business changes.
- Easier local development, testing, debugging and deployment.
- Lower infrastructure and operational overhead.
- Domain boundaries can be tested and extracted later if justified.

## Costs and risks

- Requires discipline to prevent cross-module coupling.
- API scaling scales all modules together initially.
- Long-running work must not block request handlers.

## Consequences

No microservice-per-domain deployment in the MVP. Extraction requires measured scaling, reliability or team-ownership evidence and a new ADR.

## Review questions

- Are the proposed module boundaries appropriate?
- Should any domain be deployed independently in the first MVP?
