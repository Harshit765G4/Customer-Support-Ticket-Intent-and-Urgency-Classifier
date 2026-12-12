# Legacy Repository Reconciliation

- Date reviewed: 2026-12-12
- Canonical repository: `Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier`
- Legacy repository: `Harshit765G4/ticket-intent-classifier`
- Legacy repository visibility/status at review: private, default branch `main`, 3 KB reported size, not archived.
- Legacy tree revision reviewed: `cd51e12be788cc31489813841618b8bda1d4a112`.

## Preservation decisions

1. `docs/decisions_log.md` (688 bytes; blob `c36b48667f908ea4ca1c3540c03efa3dc6ac0681`) contains original decisions D1-D4 and success targets. These were already copied verbatim into Appendix A of the canonical repository's `docs/decisions.md` on 2026-12-12. No second copy is needed.
2. `docs/project_spec.md` (1,072 bytes; blob `4b128d43af2fec50b6ff5d15e685d11694a81c68`) contains the original brief and a placeholder Clarifications and Extensions section. It was not present in the canonical repository at review time. It is preserved verbatim as `docs/original_project_spec.md`.
3. `src/data/filter_cfpb.py` (400 bytes; blob `a12816adcaef3a17fe07c169f4070c807163af91`) is a short CFPB CSV filtering script. It is not migrated into the canonical runtime: D-014 records CFPB as an unregistered/unverified future source, and the script needs source/terms verification and engineering review before any reuse. The legacy copy remains in the private repository for provenance.

## Other legacy files

| Path | Size | Treatment |
|---|---:|---|
| `.gitignore` | 69 bytes | Legacy scaffold; canonical repository already has its own ignore rules. |
| `README.md` | 0 bytes | Empty; no content to migrate. |
| `data/label_mapping.yaml` | 0 bytes | Empty; no mapping to migrate. |
| `docs/experiment_log.md` | 0 bytes | Empty; canonical experiment log is maintained in the main repository. |
| `notebooks/01_eda.ipynb` | 0 bytes | Empty; no notebook content to migrate. |
| `requirements.txt` | 72 bytes | Early generic dependency list; retained only as legacy provenance. The canonical repository has its own scoped dependency manifests. |

## Archive recommendation and guardrails

- The legacy repository has no remaining project implementation that is needed by the canonical repository after the original brief is preserved; the original D1-D4 decisions are already recorded in the canonical decision log.
- Retain the legacy repository as a **private archived reference** rather than deleting it, after the owner explicitly approves the archival action.
- Do not archive until this preservation change has been reviewed and merged, and the owner confirms no additional local-only work or issues remain in the legacy repository.
- Archiving is not performed by this change. No legacy files, branches, or repository metadata have been deleted.

## Scope limitations

This inventory reflects the legacy repository's `main` tree at the reviewed revision. It does not assert that the legacy repository has no local clones or unpushed local-only work.