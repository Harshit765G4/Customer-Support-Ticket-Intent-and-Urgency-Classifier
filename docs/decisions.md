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

## D-007 — Banking77 candidate mapping review v1.0.6
- Date: 2026-12-08
- Decision status: AI-assisted single-reviewer recommendation; project-owner sign-off and training approval are pending.
- Proposed mapping updates:
  - `receiving_money` -> `general` (remains `candidate_provisional`).
  - `top_up_by_cash_or_cheque` -> `general` (remains `candidate_provisional`).
  - `verify_top_up` -> `general` (remains `candidate_provisional`).
  - `direct_debit_payment_not_recognised` -> `needs_review` with no canonical target.
  - `topping_up_by_card` -> `needs_review` with no canonical target.
  - `passcode_forgotten` and `pin_blocked` remain `technical` because the canonical definition includes login and access problems.
- Rationale: category-level review indicates the three general candidates predominantly describe routine information or procedural guidance. The two held categories mix potentially different financial and procedural problems; forcing one broad label would hide that ambiguity.
- Consequence: Banking77 mapping advances to `1.0.6-candidate`, with 64 provisional categories, 9 review categories, and 4 exclusions. Global `activation_status` remains `not_approved_for_training`.
- Experimental use: an explicit export-only flag may populate `intent_experimental_candidate` for exploratory baseline work. It never populates canonical `intent` and never changes `training_eligible`. Results from this column must be marked exploratory and must not be reported as final model performance.
- Provenance: recommendations are AI-assisted and are not represented as independent human adjudication or gold labels.

## D-008 — TWCS pilot is not yet gold-ready
- Date: 2026-12-08
- Decision status: Project process decision; no labels changed.
- Evidence: Annotator 1 completed 137 of 200 pilot rows and marked 63 `needs_context`. The 137 completed labels contain 13 billing, 45 general, 31 technical, and 48 complaint examples; urgency contains 51 low, 69 medium, 17 high, and 0 critical. Across 35 valid independently double-labelled pairs, intent Cohen's kappa is 0.532 and urgency quadratic-weighted kappa is 0.327.
- Decision: Do not promote the pilot to a gold evaluation set or expand immediately to 300 rows. First complete a blind 50-record self-relabel by the same annotator, review disagreement patterns, and revise the annotation guidance if the second pass reveals ambiguity. This measures self-agreement, not inter-annotator agreement.
- Additional blocker: the workflow permits `out_of_scope` as an annotation status, but `validate_annotations.py` and `finalize_annotations.py` currently require both adjudicated intent and urgency for every exported row and have no separate adjudicated scope field. Implement and test an explicit scope outcome before including out-of-scope examples in a gold evaluation set.
- Consequence: the existing pilot remains a labelled pilot / review dataset only. No gold export is created; unresolved rows remain unresolved. Build an evaluation-only set after the self-review, scope-schema fix, and class-coverage review.
