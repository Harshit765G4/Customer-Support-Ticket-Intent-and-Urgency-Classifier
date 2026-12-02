# Decision Log

## D-001 — Separate silver and gold labels
- Date: 2026-11-23
- Decision: Banking77 examples are exported as `silver_mapped`; manually annotated TWCS examples are `gold_human` only after adjudication.
- Rationale: Mapping 77 banking intents to four coarse labels introduces uncertainty and does not create human-verified labels for our target taxonomy.
- Consequence: Metrics must be reported separately by label source/quality.

## D-002 — No Banking77 complaint mapping
- Date: 2026-11-23
- Decision: No Banking77 label is mapped to `complaint`.
- Rationale: Its source taxonomy represents specific banking query intents, not a complaint/grievance label. Assigning “complaint” from unrelated intents would manufacture labels.
- Consequence: Complaint coverage must come from manual annotation or an additional properly labeled dataset.

## D-003 — Exclude out-of-taxonomy banking intents

- Decision: Exclude four Banking77 source labels.

- Security/fraud-related exclusions:
  - compromised_card
  - lost_or_stolen_card
  - lost_or_stolen_phone

- ATM/card-operations exclusion:
  - card_swallowed

- Rationale:
  The current taxonomy does not contain dedicated
  security/fraud or ATM-operations categories.

- Consequence:
  Do not force these examples into technical,
  complaint, billing or general labels.

  These scenarios require a future explicit
  out-of-scope and human-escalation policy.

## D-004 — TWCS manual download and non-commercial constraint
- Date: 2026-11-23
- Decision: The Kaggle dataset is not downloaded automatically. User obtains it after reviewing its terms; raw data stays outside Git.
- Rationale: Dataset access is subject to Kaggle terms, and the listing specifies CC BY-NC-SA 4.0 and a contact request for commercial applications/full dataset.
- Consequence: Do not publicly deploy or commercially use Twitter-derived model artifacts without an appropriate rights review/permission.

## D-005 — Group-aware split and frozen test protection
- Date: 2026-11-23
- Decision: Gold rows are split by `conversation_id`; the split script refuses to overwrite a non-empty output directory and records SHA-256 hashes.
- Rationale: Messages in the same conversation are correlated and must not cross train/validation/test partitions.
- Consequence: A new annotation dataset version gets a new split directory; test data is used only in final evaluation.

## D-006 — Deterministic routing, no redundant department head
- Date: 2026-11-23
- Decision: Department is mapped from predicted intent via `configs/labels.json`.
- Rationale: Under the current one-intent/one-department policy, a separate trained department head duplicates the intent prediction.
- Consequence: A separate routing model can be reconsidered if departments later become many-to-many or depend on additional operational signals.
