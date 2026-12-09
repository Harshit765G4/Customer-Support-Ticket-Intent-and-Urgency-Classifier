# Phase 1 Audit Report — Initial implementation

> Historical snapshot dated 2026-11-23. It records the repository state at that time and is superseded for current Banking77 mapping status by `configs/source_label_mapping.yaml` and `docs/PHASE1_NEXT_STEPS.md`.

**Audit date:** 2026-11-23  
**Status:** Scaffold and source-metadata audit complete; raw-data audit pending local dataset access.  
**Model training:** Not started.  
**Test data:** Not accessed or evaluated.

## Decisions accepted for this implementation

- Data sources: BANKING77 + Customer Support on Twitter.
- Development: local Windows/PowerShell workflow.
- Annotation mode: assisted human annotation with optional AI suggestions in separate columns.
- Initial task: single primary intent + ordinal urgency.
- Later multi-label track: capture additional intent notes without contaminating the initial single-label target.

## Verified source metadata

| Source | Published metadata | Project decision |
|---|---|---|
| BANKING77 | 13,083 banking queries; 77 fine-grained labels; published train/test sizes 10,003/3,080; CC BY 4.0 | Use only the pinned training split for silver mapping; do not load upstream test in Phase 1 |
| TWCS | Over 3 million public customer/support tweets and replies; inbound flag and conversation parent links; CC BY-NC-SA 4.0 on Kaggle | Manual download, inbound-only local sample, PII masking, human annotation; no redistribution or commercial use without rights review |

## Label taxonomy audit

- The project's four labels are not equivalent to the source Banking77 labels.
- No source Banking77 intent is labeled `complaint`; therefore no Banking77 source label is mapped to complaint.
- The Banking77 mapping is marked provisional and should be reviewed using representative raw examples before use as training data.
- Four source intent types are excluded: `compromised_card`, `lost_or_stolen_card`, `lost_or_stolen_phone`, and `card_swallowed`. Among the remaining 73 source intent types, the provisional mapping assigns 40 to billing, 28 to general, and only 5 to technical (these are counts of source label types, not example rows). The current target schema has no distinct security/fraud/ATM-operations department.
- Urgency is absent from Banking77 and stays blank in its exported rows.
- Department is deterministic from intent for the current scope; no separate department prediction head is planned.

## Implemented controls

- Pinned BANKING77 revision in config; preparation script requests only `train`.
- TWCS script requires user-supplied CSV and checks all expected columns. Banking77 export also masks PII patterns and skips exact duplicate text within its train split.
- TWCS preparation is inbound-only and uses deterministic reservoir sampling.
- Exact duplicate detection uses normalized hashes within each source; a cross-source exact/near-duplicate audit utility flags candidate overlap for manual review. Raw text is not written to the SQLite duplicate store.
- Conversation parent links are stored temporarily in SQLite and used to compute conversation IDs.
- Common PII patterns are masked; output uses hashed ticket and conversation IDs, not source tweet/author IDs.
- Annotation hints are review flags only; labels remain blank until humans assign them.
- AI assistance has separate columns; those columns are omitted from the canonical `gold_human` export.
- Annotation validation reports class distributions and intent/urgency inter-rater agreement where paired independent annotations exist.
- Gold export requires adjudicated intent and urgency.
- Frozen splitting is conversation-group-aware, requires `gold_human`, writes SHA-256 checksums, and refuses to overwrite a non-empty split directory.

## Verification performed in the implementation environment

- Unit tests: **11 passed**.
- Python source compilation: passed.
- TWCS preparation tested against a synthetic CSV fixture (inbound filtering, duplicate removal, masking, conversation grouping, blank labels).
- Gold finalization tested against synthetic annotation fixtures.
- Group split tested against synthetic data for disjoint conversation groups and write-once protection.

## Not yet verified

- No real TWCS raw CSV was provided or scanned in this environment.
- The Hugging Face `datasets` package was not installed in the implementation environment, so BANKING77 was not downloaded or exported here.
- The BANKING77 mapping has not yet been checked against actual randomly selected text examples.
- No annotation pilot exists yet; no real class balance, inter-annotator agreement, or urgency distribution has been measured.
- No final gold split has been created. The test set does not exist yet.

## Required next actions within Phase 1

1. Set up the local virtual environment and run the test suite on the user's machine.
2. Execute BANKING77 training-only export and inspect its `.audit.json`.
3. Manually download TWCS after reviewing its terms, place `twcs.csv` under `data/raw/`, and generate a 200-row pilot queue.
4. Manually inspect masked examples and review flags; annotate the pilot using the rubric.
5. Review difficult cases and mapping quality; update the mapping/guidelines only with a changelog entry.
6. Annotate the full gold candidate only after the pilot rules are stable.
7. Finalize and freeze the group-aware split. Keep the test file unopened until final evaluation.

**Phase 1 is not accepted as complete until the real local dataset audits, annotation pilot, and gold split criteria are satisfied.**
