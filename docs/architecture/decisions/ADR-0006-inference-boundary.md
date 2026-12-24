# ADR-0006: Separate internal inference service

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The ML runtime has different packages, memory use, startup behavior and scaling needs from user, permission and ticket-management requests. Model failures must not corrupt or lose tickets.

## Decision

Run inference in a **separate internal Python service/container** with a versioned request/response contract. The FastAPI application remains responsible for authentication, tenant authorization, ticket persistence, prediction persistence and human-review state. The inference service is not directly reachable from the browser and does not make tenant authorization decisions.

For one-ticket triage, begin with a bounded synchronous call. On timeout, service failure or invalid output, preserve the ticket and mark classification pending/needs-review. Revisit asynchronous inference for bulk intake or sustained latency in a separate ADR.

## Benefits

- Isolates model dependencies and model memory from account/ticket API.
- Allows CPU/GPU deployment choices independent of the core API.
- Supports independent model versioning and controlled rollout.
- Preserves a clear boundary between model output and human decision.

## Costs and risks

- Adds an internal network hop and service contract.
- Requires timeout, retry, health and compatibility design.
- Adds one deployable service to local and production environments.

## Consequences

Store immutable prediction snapshots with model version and taxonomy version. Never call the public prototype demo for real customer data. The existing model is not production-approved until its data, licensing, evaluation and calibration gates pass.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
