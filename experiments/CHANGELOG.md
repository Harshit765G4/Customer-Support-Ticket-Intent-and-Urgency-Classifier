## 2026-11-25 — TWCS Data Preparation v0.2

### Changes
- Implemented typed PII placeholders.
- Changed duplicate detection to original-text SHA-256.
- Corrected PII incidence counting.
- Improved deterministic conversation-root resolution.
- Added data-quality regression tests.

### Results
- Input records: 2,811,774
- Inbound records: 1,537,843
- Exact duplicates removed: 26,067
- Unique inbound records: 1,511,776
- Sample size: 200
- Random seed: 42
- Automated tests: 19 passed

### Decision
Use exact original-text deduplication
for annotation queue construction.

### Outstanding checks
- Manual PII inspection.
- Conversation grouping validation.
- Annotation pilot review.
## 2026-11-25 — TWCS Pilot v0.3

### Dataset
- Source: Customer Support on Twitter
- Sample size: 200
- Sampling seed: 42

### Structural validation
- Unique ticket IDs: 200
- Unique conversations: 200
- Annotation status: 200 unlabelled
- Annotation fields: Empty

### PII masking
- Social handle placeholders: 253
- URL placeholders: 26
- Phone placeholders: 3
- Residual email patterns: 0
- Residual URL patterns: 0
- Residual social handles: 0

### Text quality
- Minimum length: 19
- Median length: 110
- Maximum length: 292

### Decisions
- Preserve hashtags.
- Preserve informal customer language.
- Continue masking social handles.
- Perform numeric PII verification.
- Keep AI suggestions separate from human labels.

### Status
Initial pilot structural validation passed.
Full annotation and privacy validation pending.

## 2026-12-24 — Annotation Guidelines v2.0.0 and Stage 1 implementation

### Policy
- Published `docs/annotation_guidelines.md` v2.0.0 as the authoritative policy for primary intent, secondary intents, urgency, scope, safety escalation, blind review and gold eligibility.
- Marked the older v2 draft as superseded and retained it for provenance.
- Clarified that urgency words such as "urgent" and "ASAP" alone do not increase urgency.
- Clarified that Critical requires explicit active/ongoing compromise or financial harm; a reported unrecognised transaction or lost card alone is not automatically Critical.
- Retained the four-class primary taxonomy; secondary intents remain a separate multi-label task.
- Consolidated the duplicate D-023 entry and recorded D-024.

### Implementation
- New annotation workbooks record guideline version 2.0.0.
- Merge, adjudication-queue and gold-finalization workflows preserve per-annotator guideline provenance. Legacy records remain marked `not_recorded_legacy`; historical annotations are not retroactively assigned v2.0.0.
- v2 completed annotations require a primary rationale; secondary labels require their own rationale.
- Cue-based urgency now returns a 0–100 heuristic severity index and matched cue identifiers. The score is not a probability or calibrated confidence.
- Expanded security/fraud human-escalation cue coverage and added urgency/negation and provenance regression tests.

### Verification
- GitHub Actions run: 154 tests passed; frontend production build passed.
- CI run: https://github.com/Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier/actions/runs/51427574433
- The 50-record blind human calibration exercise has not yet been performed. Model/data quality thresholds remain unverified until genuine records are independently double-labelled and agreement is measured.

## 2026-12-24 — Fresh 50-ticket blind guideline calibration tooling

### Method
- Added a builder for two independent annotator workbooks from a fresh, unlabelled TWCS candidate pool prepared by the existing inbound-only preparation pipeline.
- Excludes ticket IDs, conversation IDs and normalized text duplicates present in the prior 200-row pilot.
- Restricts the sample to one message per conversation and uses a reproducible random seed.
- Applies the shared PII masker plus the documented role-linked name and vehicle-identifier patterns.
- Exports the same 50 tickets to separately shuffled Reviewer 1 and Reviewer 2 workbooks under annotation guideline v2.0.0.
- Keeps the canonical admin master and selection manifest separate from the reviewer folders.
- Rejects candidate pools containing any pre-existing human labels or AI suggestions and refuses to overwrite output directories.

### Important limitation
- The repository does not contain the raw TWCS data or the prior 200-row pilot files. The builder is committed, but no actual 50-record workbooks have been generated in this repository session.
- The user must run the workflow locally with the licensed raw file and actual previous pilot path, manually inspect residual PII, and distribute reviewer folders separately.
- The historical 50-row overlap and same-annotator self-relabel remain historical evidence only; neither is substituted for the new two-rater v2.0.0 calibration.
