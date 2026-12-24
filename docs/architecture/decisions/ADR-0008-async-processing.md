# ADR-0008: Defer a message broker and worker platform

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

The MVP needs reliable ticket writes and a bounded single-ticket inference request. Introducing Kafka, Redis, Celery or a separate event platform adds operational burden and failure modes. Bulk imports, large exports and batch classification may later require asynchronous work.

## Decision

Do not introduce a general-purpose message broker or worker platform in the first architecture slice. Keep request handlers short and bounded. Use a separate inference container for model execution. Add a worker/queue only when a specific user-facing operation cannot safely complete within the request lifecycle or requires durable retries.

When asynchronous jobs are introduced, define tenant context propagation, idempotency, retry/dead-letter behavior, job authorization, audit events and operational monitoring in a new ADR.

## Benefits

- Smaller local and production footprint.
- Less infrastructure to secure and monitor.
- Avoids premature commitment to Kafka/Redis/Celery.

## Costs and risks

- Future bulk workflows will need a deliberate queue/worker design.
- Must not let synchronous requests become long-running or unbounded.

## Consequences

No Kafka, Redis or Celery in the MVP merely for architecture fashion. Revisit this decision before building bulk imports, batch processing, scheduled reports or durable long-running tasks.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
