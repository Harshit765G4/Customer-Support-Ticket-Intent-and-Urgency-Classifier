# SupportIQ — Project State

**Current stage:** Stage 0 — Audit and setup
**Status:** Technical validation complete; main branch protection enabled; awaiting owner acceptance of Stage 0 before release tagging
**Project owner:** Harshit Garg
**Canonical repository:** https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier

## Current baseline

- Default branch: `main`
- Audited `main` commit: `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`
- Prototype preservation tag: `prototype-final` (already exists locally and remotely; annotated tag resolves to the audited main commit)
- Rebuild branch: `rebuild/stage0-audit-2026-12-24`
- Rebuild branch advanced beyond the validation evidence commit with a governance-closeout documentation update.
- Previous local working branch at audit time: `stage1/label-guidelines-2026-12-24`
- Previous local working tree: clean
- Local Stage 1 branch was four commits behind the refreshed remote branch; local `main` was previously 31 commits behind before fetch.

## Verified environment

- Windows 10
- Python 3.11.9 in the active virtual environment; repository/CI baseline is Python 3.11.11
- PyTorch 2.14.1+cu126
- CUDA available; CUDA runtime reported by PyTorch: 12.6
- NVIDIA GeForce GTX 1650, 4 GB VRAM
- Node.js 22.17.1; npm 10.9.2
- Docker 29.8.2; Docker Compose 5.6.0
- C: drive free space: approximately 101.5 GB

## Repository audit findings

- Existing repository is a public, non-empty prototype with Python data/ML/serving code, a React + Vite frontend, tests, documentation and GitHub Actions CI.
- Latest observed remote CI run on audited `main`: 154 Python tests passed; frontend production build passed.
- These are GitHub Actions results, not a local Windows test run.
- Existing CI reported a Starlette/httpx deprecation warning and GitHub's Node.js 20 action-runtime deprecation warning.
- The deployed frontend currently uses a public Hugging Face Gradio Space. It is not an authenticated multi-tenant application; use synthetic/non-sensitive tickets only.
- FastAPI exists as a separate local-serving path.
- Current frontend is JSX/CSS, not the requested TypeScript/Tailwind application.
- PostgreSQL, SQLAlchemy/Alembic migrations, SaaS authentication, tenant isolation, RBAC and Docker Compose are not yet present in the audited main tree.
- Main branch protection was not enabled at the time of the remote audit.
- Root `PROJECT_STATE.md`, root `CHANGELOG.md`, pre-commit configuration, Dockerfile, Compose file and Alembic configuration were absent from audited main.

## Data and artifact findings

- Local `artifacts/` contains TWCS data, annotation/adjudication workbooks, Banking77 mapping review exports, audit files and a TF-IDF joblib artifact.
- `git ls-files artifacts` returned no tracked paths in the local checkout.
- `artifacts/twcs.csv` is ignored by the repository's `.gitignore`.
- Keep all source datasets, annotation records, local model weights, generated predictions and credentials out of Git.
- TWCS is recorded by the project as CC BY-NC-SA 4.0; no commercial reuse clearance has been established.
- Banking77 is recorded as CC BY 4.0, but its mapping to the SupportIQ taxonomy remains provisional and it has no urgency labels.
- Existing TWCS annotations and model validation examples are not a frozen, independently adjudicated gold test set.
- Critical urgency has no training examples in the documented V3 experiment.

## Decisions recorded

1. Preserve the existing prototype and all history; do not reset or rewrite shared history.
2. Keep `prototype-final`; do not recreate or overwrite the already existing tag.
3. Base the rebuild branch on audited remote `main`, not the stale local Stage 1 checkout.
4. Treat all existing data/model artifacts as reference material until their provenance, licence and quality are re-approved.
5. Do not use the public prototype deployment for real customer data.
6. Continue to Stage 1 only after Stage 0 exit evidence is complete and the owner approves.

## Open Stage 0 actions

- [x] Owner checked out the rebuild branch locally.
- [x] Rebuild branch pushed; remote ref verified after the governance-closeout documentation update.
- [x] Verify `prototype-final` is an annotated tag resolving to `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.
- [x] Run the complete Python test suite locally: 154 passed.
- [x] Run the frontend production build locally with locked dependencies.
- [x] Install and validate pre-commit hooks.
- [x] Review all three detect-secrets findings; establish and validate `.secrets.baseline`.
- [x] Confirm `artifacts/` is ignored and no paths under it are tracked in the local checkout.
- [x] Add CI enforcement for repository secret scanning; all three CI jobs pass.
- [x] Enable protection on `main`; GitHub branch metadata reports `protected: true`. Owner confirms the rule requires PRs and the three CI checks and blocks force pushes/deletion. The detailed protection endpoint is unavailable to the connected integration.
- [x] Commit and push the Stage 0 audit documentation.
- [ ] Obtain explicit owner acceptance of Stage 0.
- [ ] Create and push annotated `v0.1.0` only after owner acceptance.

## Next action

The technical and governance checks are complete. The owner must explicitly approve Stage 0. After approval, create annotated `v0.1.0` on the verified rebuild branch head. Do not merge the branch into `main` automatically.

## Stage 0 validation update — 2026-12-24

**Validation evidence commit:** `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982` (followed by a governance-closeout documentation update)

### Completed verification

- Local Python test suite: 154 passed in 18.53 seconds.
- Local frontend: `npm ci` and `npm run build` completed successfully.
- Pre-commit configuration validation passed.
- Repository-wide detect-secrets scan passed using `.secrets.baseline`.
- Three reviewed findings were classified as false positives:
  - `configs/banking77_mapping.json`
  - `docs/RENDER_DEPLOYMENT.md`
  - `reports/twcs_self_relabel_blind_v2.manifest.json`
- GitHub Actions run #51 completed successfully on commit `510694d`:
  - Python tests (3.11): 154 passed, one deprecation warning.
  - Frontend production build: passed.
  - Repository security checks: passed.
- GitHub Actions run #52 completed successfully on the final documentation commit `cdf8fcf`; all three jobs passed.

### Ruff legacy baseline

A full repository Ruff check reported 107 existing findings. The Windows formatter also encountered a source-range error. Do not mass-apply Ruff fixes or formatting to legacy files. Continue enforcing checks on changed Python files and address existing findings incrementally.

### Remaining Stage 0 exit gates

- [x] Verify `main` is protected; owner confirms the required pull-request and CI settings.
- [x] Verify the existing annotated `prototype-final` tag locally and remotely.
- [x] Commit and push the Stage 0 documentation and governance closeout.
- [ ] Obtain explicit owner acceptance of the completed Stage 0 report.
- [ ] Create annotated `v0.1.0` only after owner acceptance.

GitHub Actions run #51: https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51563135615

GitHub Actions run #52 (all three jobs passed): https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51564102227

The rebuild branch remains separate from `main`. No existing prototype history or tag has been rewritten.

## Stage 0 governance closeout — 2026-12-24

- GitHub branch metadata for `main` reports `protected: true`.
- The owner confirmed the classic protection rule was configured to require pull requests and the three CI checks (`Python tests (3.11)`, `Frontend production build`, and `Repository security checks`), with force pushes and deletion disabled.
- The connected integration cannot read detailed classic protection settings (HTTP 403); the boolean protection flag and owner confirmation are the available evidence.
- The remote `prototype-final` annotated tag and local `git cat-file` output both resolve to `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.
- Validation documentation commit: `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982`; run #52 passed all three jobs. A subsequent documentation commit records this governance closeout.
- Stage 0 is ready for owner acceptance. The annotated `v0.1.0` release tag has not been created.
