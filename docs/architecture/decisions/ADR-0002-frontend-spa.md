# ADR-0002: React and TypeScript single-page application

**Status:** Accepted — owner approval recorded 2026-12-25  
**Date:** 2026-12-25  
**Context:** SIQ-ARCH-001

## Context

SupportIQ is an authenticated operational workspace with interactive ticket queues, role-aware navigation, review tools, dashboards and administrative forms. The PRD specifies React, TypeScript, Vite and Tailwind CSS.

## Decision

Use a **React + TypeScript SPA**, built with Vite and styled with Tailwind CSS. Treat the browser as an untrusted client: all tenant and permission enforcement remains in FastAPI.

Use typed API contracts generated or validated from the backend OpenAPI schema. Keep server state, form state and ephemeral UI state separate. Support accessible keyboard navigation, responsive layouts, light/dark themes and reduced-motion preferences.

## Benefits

- Matches the product's interactive workspace.
- TypeScript provides compile-time checks for UI/API data shapes.
- Vite supports fast local iteration and a simple production build.
- The frontend can be deployed independently from the API while retaining same-origin routing.

## Costs and risks

- Client-side navigation and authorization-aware UX need careful handling.
- A SPA must not rely on hidden UI elements for security.
- Same-origin reverse-proxy or equivalent cookie/CORS/CSRF design must be specified.

## Consequences

No credentials or session tokens in localStorage. Authentication is proposed through secure HttpOnly cookies; see ADR-0005.

## Approval record

- **Owner approval:** 2026-12-25.
- **Decision status:** Accepted as the Stage 1.2 architecture baseline.
- **Implementation gate:** This ADR authorizes detailed design only. Concrete schema, API contracts, deployment configuration and implementation tests remain subject to Stage 1.3 review and approval.
