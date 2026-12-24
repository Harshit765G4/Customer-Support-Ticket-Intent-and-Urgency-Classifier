# SupportIQ — Stage 0 Audit Record

**Audit date:** 2026-12-24
**Audit scope:** Remote GitHub repository, remote branch/PR/CI metadata, selected tracked files, and owner-supplied Windows/PowerShell output
**Audited baseline:** `main` at `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`
**Status:** Stage 0 complete and released as annotated tag `v0.1.0`; Stage 1 not yet started.

## 1. Repository identity and safety

| Item | Observed result |
|---|---|
| Repository | `Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier` |
| Visibility | Public |
| Default branch | `main` |
| Archived | No |
| Owner access | Admin, maintain, push and pull reported |
| Main protection | Not enabled at audit time |
| Main HEAD | `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0` |
| Existing remote branches | 9 observed |
| Pull requests | 8 observed; all merged |
| Remote release tags | No prior version tags found before the prototype preservation tag |

The local fetch completed successfully. The local Stage 1 branch remained clean and was four commits behind its remote tracking branch. Local `main` had previously been 31 commits behind remote main. No merge, reset, rebase or force-push was performed.

## 2. Prototype preservation

The owner-supplied Git output confirms that `prototype-final` already exists locally and remotely. The remote annotated tag object is `bf7265f0df3cff03ac4d498aa6c3ff62b1e9d07d`; its peeled commit is `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.

The tag must not be recreated, moved or overwritten. The owner also has a local backup branch `backup/review-safety-multilabel-pre-rebase-245bebf` at `245bebf`; its name indicates WIP status and two failing tests. Preserve it as a reference and do not merge it without a separate review.

A new remote branch, `rebuild/stage0-audit-2026-12-24`, was created from `main` at the audited baseline. No existing branch was deleted or rewritten.

## 3. Local environment

Verified from the owner's PowerShell output:

| Component | Observed |
|---|---|
| OS | Windows 10 |
| Active Python | 3.11.9 |
| Repository Python declaration | 3.11.11 |
| pip | 26.3.1 |
| PyTorch | 2.14.1+cu126 |
| CUDA available | Yes |
| PyTorch CUDA runtime | 12.6 |
| GPU | NVIDIA GeForce GTX 1650 |
| GPU memory | 4 GB |
| Node.js | 22.17.1 |
| npm | 10.9.2 |
| Docker | 29.8.2 |
| Docker Compose | 5.6.0 |
| C: free space | 101,539,254,272 bytes (about 94.5 GiB) |

The GPU is available for memory-constrained experimentation. Training configuration must still be validated against actual model memory use; max sequence length 128, small per-device batches and gradient accumulation remain the initial constraints.

The local Python patch version differs from the repository/CI declaration. Align to 3.11.11 or deliberately update and validate the declared baseline before calling the environment reproducible.

## 4. Repository structure and current product state

The audited `main` tree has 151 entries (132 files) and contains:

- `configs/`: taxonomy and source-label mappings.
- `data/`: raw/interim/processed placeholders and governance guidance.
- `docs/`: data/model cards, annotation guidance, decisions, audits and technical notes.
- `experiments/`: model experiment records and a separate experiment changelog.
- `frontend/`: React + Vite application using JSX and CSS.
- `src/data/`: preparation, annotation and evaluation utilities.
- `src/models/`: TF-IDF, DistilBERT and multi-label experimentation.
- `src/serving/`: prediction and decision logic.
- `src/api/`: local FastAPI inference API.
- `tests/`: Python test suite.
- `.github/workflows/ci.yml`: Python test and frontend build jobs.

Absent from the audited root tree: `PROJECT_STATE.md`, `CHANGELOG.md`, `.pre-commit-config.yaml`, `Dockerfile`, Docker Compose manifests, `alembic.ini`, TypeScript config and Tailwind config.

The currently deployed UI talks directly to a Hugging Face Gradio Space. The README explicitly warns that the Space is public and is not an authenticated multi-tenant service. The local FastAPI path is separate. Neither path provides the requested company workspace authentication and server-side RBAC product.

## 5. CI evidence

The latest observed GitHub Actions run on the audited main commit was run #38:

- Python 3.11.11 job: 154 tests passed in 11.17 seconds.
- Frontend production build: completed successfully.
- One Starlette/httpx deprecation warning was emitted by the Python test job.
- GitHub warned that existing actions were targeting Node.js 20, which is being deprecated by the hosted runner.

These results are remote CI evidence only. They do not prove that the owner's local Windows environment passes the same suite.

## 6. Data, licensing and local artifacts

The owner's local listing shows source and derived files under `artifacts/`: TWCS CSV, pilot/annotation files, Banking77 mapping audit exports, adjudication queues, error-analysis exports and a TF-IDF joblib file.

The owner ran `git ls-files artifacts` and received no tracked paths. `git check-ignore -v artifacts/twcs.csv` confirmed that the root `.gitignore` rule `/artifacts/` excludes that path.

Preserve the local artifacts. Do not copy, commit or publish them as part of the rebuild. Before any reuse, check exact file provenance, licence, privacy, annotation status, data hashes, and whether the artifact is derived from a non-commercial source.

Known project data limitations from tracked documentation:

- TWCS is recorded as CC BY-NC-SA 4.0; commercial reuse/derivative model rights require a specific rights review.
- Banking77 is recorded as CC BY 4.0, but its mapping to SupportIQ's four-intent taxonomy remains provisional; it provides no urgency targets and no dedicated complaint class.
- The existing V3 model combines provisional Banking77 candidate mappings with AI-assisted TWCS training candidates.
- The existing validation subset is not a frozen, independently adjudicated gold test set.
- Critical urgency has no training or validation examples in the documented V3 experiment.
- The existing model is experimental and every prediction is marked for human review; softmax outputs are not calibrated probabilities.

Do not claim production ML readiness or use the old model for commercial deployment based on the current evidence.

## 7. Git and governance gaps

- `main` was not protected at audit time.
- The existing CI has tests/build checks but does not yet install/run the new pre-commit quality configuration.
- Root project-state and release changelog tracking were missing.
- Secret scanning and a reviewed baseline have not yet been executed locally.
- No Docker/Compose or PostgreSQL migration system exists in the audited tree.

Branch protection must require pull requests and successful CI checks once the quality job names are final. Configure this in GitHub repository settings before production development relies on it.

## 8. Stage 0 work recorded in the rebuild branch

- Created `rebuild/stage0-audit-2026-12-24` from audited `main`.
- Added this audit record.
- Added root `PROJECT_STATE.md` and `CHANGELOG.md`.
- Added pinned development tooling and pre-commit hooks.

The initial hook configuration includes whitespace/EOF/YAML/TOML/large-file/private-key checks, Ruff lint/format, and detect-secrets. A full repository scan and reviewed baseline are still required. Do not treat installation of a scanner as proof that the repository is clean.

## 9. Remaining exit gates

- Check out the rebuild branch locally and verify the exact commit ancestry.
- Verify `prototype-final` is an annotated tag and resolves to the audited main commit.
- Install `requirements-dev.txt` and install the Git hooks.
- Run the complete Python test suite and frontend production build locally.
- Run and review secret scanning across the repository; resolve any real findings before creating a baseline.
- Verify no sensitive data/model artifacts are tracked outside ignored paths.
- Add CI enforcement for the validated quality hooks.
- Enable main branch protection and document required checks.
- Update this report with local command evidence.
- Create the annotated Stage 0 release tag `v0.1.0` only after the exit gates pass and the owner approves the stage.

## 10. Audit conclusion

The existing prototype is a substantial and useful research asset, not a clean SaaS foundation. It should be preserved intact. The rebuild branch is based on the latest audited remote main commit, while the old Stage 1 and WIP branches remain available for reference. Stage 0 is **not yet complete** because local rebuild checkout, local tests/build, full secret scan, CI quality enforcement and branch protection verification are pending.

## 11. Follow-up validation record — 2026-12-24

### 11.1 Additional commits

The rebuild branch now contains:

| Commit | Purpose |
|---|---|
| `2af95b2` | Initial Stage 0 audit and development tooling |
| `9506be4` | Reviewed detect-secrets baseline |
| `510694d` | GitHub Actions repository security job |
| `cdf8fcf` | Final validation evidence and audit update |

The branch was pushed successfully to `origin/rebuild/stage0-audit-2026-12-24`.

### 11.2 Secret scanning

The owner reviewed all three findings from the tracked repository scan. All three were classified as false positives (`is_secret: false`):

- `configs/banking77_mapping.json` — Hex High Entropy String.
- `docs/RENDER_DEPLOYMENT.md` — Secret Keyword.
- `reports/twcs_self_relabel_blind_v2.manifest.json` — Hex High Entropy String, corresponding to a SHA-256 source-file hash.

The reviewed results were saved in `.secrets.baseline`. The owner validated the baseline and ran:

`pre-commit run detect-secrets --all-files`

Result: passed.

This records the three reviewed findings only; it does not claim that all possible credential exposure in the repository's entire Git history has been ruled out.

### 11.3 Local validation

Owner-supplied PowerShell output confirms:

- `python -m pytest -ra`: 154 passed in 18.53 seconds.
- Frontend `npm ci`: completed successfully.
- Frontend `npm run build`: completed successfully.
- Pre-commit hooks passed on the applicable files.
- `pre-commit validate-config`: passed.
- `git diff --check`: passed.

A full-repository Ruff run reported 107 legacy findings, and the formatter encountered a Windows source-range crash. No mass auto-fix or repository-wide reformat was applied. Ruff remains useful for changed Python files while legacy findings are handled separately.

### 11.4 GitHub Actions run #51

Commit `510694dbc7033f04f96b24980aa7b4e59e4f3e60` triggered GitHub Actions run #51.

All three jobs completed successfully:

| Job | Result |
|---|---|
| Python tests (3.11) | 154 passed; one Starlette/httpx deprecation warning |
| Frontend production build | Passed |
| Repository security checks | Passed |

Run URL:
https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51563135615

The subsequent documentation commit `cdf8fcf` triggered run #52. Python tests (3.11), Frontend production build, and Repository security checks all completed successfully:
https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51564102227

GitHub also emitted Node.js action-runtime deprecation warnings. They did not fail the workflow.

### 11.5 Current governance status

The owner confirmed that a classic branch-protection rule was added for `main`, requiring pull requests and the three CI checks (`Python tests (3.11)`, `Frontend production build`, and `Repository security checks`), with force pushes and deletion disabled.

GitHub branch metadata now reports `protected: true`. The rulesets API returns an empty list, and the connected integration receives HTTP 403 when reading the detailed classic-protection endpoint. Therefore, the existence of protection is API-confirmed; the exact rule settings are owner-confirmed rather than independently inspected through the API.

### 11.6 Updated conclusion

The rebuild branch has a reviewed secret-scanning baseline, successful local validation, and a successful three-job CI workflow. The owner confirmed main branch protection; GitHub branch metadata reports `protected: true`. The existing `prototype-final` annotated tag was preserved and verified. The owner explicitly approved Stage 0, and the annotated `v0.1.0` tag was subsequently created and pushed.

Stage 0 is closed. Stage 1 is the next milestone and has not started.


## 12. Final closeout verification — 2026-12-24

### 12.1 Rebuild branch

The remote ref `rebuild/stage0-audit-2026-12-24` advanced from validation documentation commit `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982` to a follow-up governance-closeout documentation commit. The remote ref was checked after the update; the owner can see the exact live SHA with `git rev-parse HEAD` after syncing.

### 12.2 Prototype tag

The owner ran `git cat-file -p prototype-final` and `git rev-parse 'prototype-final^{commit}'`. The tag is annotated and resolves to `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`. The remote tag object is `bf7265f0df3cff03ac4d498aa6c3ff62b1e9d07d`. No tag was moved or recreated.

### 12.3 Main protection

The owner confirmed creation of the `main` protection rule with the requested PR, CI status-check, force-push and deletion settings. GitHub branch metadata reports `protected: true`. Detailed classic protection settings remain unreadable to the connected integration (HTTP 403), so exact rule values are owner-confirmed.

### 12.4 Final CI

GitHub Actions run #52 on commit `cdf8fcf01a5aeed02b995bf1b6f865a7e9926982` completed successfully. All three jobs passed: Python tests, frontend production build, and repository security checks.

Run URL: https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51564102227

### 12.5 Release outcome

The owner approved Stage 0. The annotated tag `v0.1.0` was created locally and pushed to `origin`. The tag object is `07d93404c415c7974ad71469d8e1b43b8b4cb16e`, and it points to commit `063f283fcef5601577bd5129ec23c27085add6ba`. The tag is verified locally and remotely.

Stage 0 is closed. The GitHub Release page was not created; only the annotated Git tag was published. Stage 1 has not started.


## 13. Stage 0 release publication — 2026-12-24

### 13.1 Owner approval

The owner explicitly approved closing Stage 0 and creating the annotated release tag `v0.1.0`.

### 13.2 Tag verification

Owner-supplied local Git output and remote GitHub reference checks confirm:

| Property | Verified value |
|---|---|
| Tag | `v0.1.0` |
| Type | Annotated tag (`tag`) |
| Tag object SHA | `07d93404c415c7974ad71469d8e1b43b8b4cb16e` |
| Tagged object type | Commit |
| Tagged commit SHA | `063f283fcef5601577bd5129ec23c27085add6ba` |
| Remote ref | `refs/tags/v0.1.0` |
| Tag message | SupportIQ Stage 0: repository audit and development foundation |

The remote peeled ref `refs/tags/v0.1.0^{}` resolves to `063f283fcef5601577bd5129ec23c27085add6ba`. No force update or replacement was performed.

### 13.3 Preserved references and branch state

- Existing `prototype-final` annotated tag remains at its original tag object and target commit.
- `main` remains at the audited baseline commit `8d9dc3b5d33517349e30ef8fd42dfabc5deb32f0`.
- The `main` branch reports `protected: true`; detailed rule settings are owner-confirmed.
- The Stage 0 release tag points to the rebuild branch snapshot, not `main`.
- Only a Git tag was published; no GitHub Release page was created.

### 13.4 Stage transition

Stage 0 — Repository Audit and Setup — is formally closed as `v0.1.0`.

Next: Stage 1 — Product Requirements, Architecture and Database Design. Stage 1 has not started.
