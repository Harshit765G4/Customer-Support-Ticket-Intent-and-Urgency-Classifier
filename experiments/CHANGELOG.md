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