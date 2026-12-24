# Changelog

All notable project changes are documented here. This file tracks product/repository releases; experiment-specific history remains in `experiments/CHANGELOG.md`.

## [Unreleased]

### Added
- Recorded the Stage 0 repository, Git, environment and data audit.
- Added the root project-state checkpoint for safe hand-offs between sessions.
- Added pinned development tooling for formatting, linting, pre-commit validation and secret detection.

### Added
- Owner-approved SupportIQ Product Requirements Document (SIQ-PRD-001).
- Draft system architecture and eight proposed Architecture Decision Records for Stage 1.2.

### Notes
- Stage 1.1 is approved. Stage 1.2 architecture and ADRs are under review; feature implementation has not started.
- PRD open decisions remain explicit until individually resolved or deferred.

## [0.1.0] - 2026-12-24

### Added
- Completed the repository, Git history, environment, data-governance and prototype-preservation audit.
- Added the project-state checkpoint and detailed Stage 0 audit record.
- Added pinned development tooling, pre-commit hooks and a reviewed `.secrets.baseline`.
- Added GitHub Actions repository-security checks for secret scanning.
- Enabled branch protection on `main`, with required pull-request and CI settings confirmed by the owner.

### Validation
- Local Python suite: 154 tests passed.
- Local frontend dependency installation and production build passed.
- GitHub Actions runs #51, #52 and #54 passed the Python tests, frontend production build and repository security checks.
- Three detect-secrets findings were reviewed and classified as false positives; the reviewed baseline passed the repository-wide scan.

### Release
- Published annotated Git tag `v0.1.0` at commit `063f283fcef5601577bd5129ec23c27085add6ba`.
- Preserved the existing `prototype-final` tag and left `main` unchanged.
- Published a Git tag only; no GitHub Release page was created.
