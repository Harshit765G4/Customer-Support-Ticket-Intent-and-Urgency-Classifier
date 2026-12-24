# SupportIQ — Project State

**Current stage:** Stage 0 — Audit and setup
**Status:** Validation passed; final governance review and owner acceptance pending
**Project owner:** Harshit Garg
**Canonical repository:** https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier

## Current baseline

- Default branch: `main`
- Audited `main` commit: `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`
- Prototype preservation tag: `prototype-final` (already exists locally and remotely; annotated tag resolves to the audited main commit)
- Rebuild branch: `rebuild/stage0-audit-2026-12-24`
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

- [ ] Owner checks out the rebuild branch locally.
- [ ] Confirm local branch points to the expected remote commit and the working tree is clean.
- [ ] Confirm tag object type and target commit locally.
- [ ] Run the Python test suite on Windows/Python 3.11.9 and record results.
- [ ] Run the frontend production build locally with locked dependencies.
- [ ] Install and validate pre-commit hooks.
- [ ] Run a repository secret scan; review findings before establishing any baseline.
- [ ] Confirm dataset/artifact ignore rules and inspect whether any sensitive files are tracked outside `artifacts/`.
- [ ] Add/update Stage 0 CI quality checks after measuring the legacy baseline.
- [ ] Document how to enable branch protection for `main`.
- [ ] Produce final Stage 0 report and annotated `v0.1.0` tag only after all exit criteria pass.

## Next action

Fetch and check out `rebuild/stage0-audit-2026-12-24` locally, then run the prescribed validation commands. Do not start Stage 1 until the owner approves Stage 0.

## Stage 0 validation update — 2026-12-24

**Latest pushed commit:** `510694dbc7033f04f96b24980aa7b4e59e4f3e60`

### Completed verification

- Local Python test suite: 154 passed in 18.53 seconds.
- Local frontend: `npm ci` and `npm run build` completed successfully.
- Pre-commit configuration validation passed.
- Repository-wide detect-secrets scan passed using `.secrets.baseline`.
- Three reviewed findings were classified as false positives:
  - `configs/banking77_mapping.json`
  - `docs/RENDER_DEPLOYMENT.md`
  - `reports/twcs_self_relabel_blind_v2.manifest.json`
- GitHub Actions run #51 completed successfully:
  - Python tests (3.11): 154 passed, one deprecation warning.
  - Frontend production build: passed.
  - Repository security checks: passed.

### Ruff legacy baseline

A full repository Ruff check reported 107 existing findings. The Windows formatter also encountered a source-range error. Do not mass-apply Ruff fixes or formatting to legacy files. Continue enforcing checks on changed Python files and address existing findings incrementally.

### Remaining Stage 0 exit gates

- [ ] Verify current `main` branch protection in GitHub settings.
- [ ] Verify the existing `prototype-final` tag locally.
- [ ] Commit and push the final Stage 0 documentation.
- [ ] Obtain owner approval of the completed Stage 0 report.
- [ ] Create annotated `v0.1.0` only after all gates and approval.

GitHub Actions run: https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51563135615

The rebuild branch remains separate from `main`. No existing prototype history or tag has been rewritten.
