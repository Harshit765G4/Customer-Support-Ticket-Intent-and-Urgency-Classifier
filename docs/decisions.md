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


---

# Phase 0 decision addendum — 2026-12-12

The entries below preserve the original project intent and record implementation decisions and known gaps identified during the Phase 0 handover. They do not retroactively change the historical decisions D-001 through D-008.

## D-009 — Preserve original scaffold decisions and success targets

- Date: 2026-12-12
- Decision: Preserve the original scaffold decisions D1-D4 as historical project requirements and carry the original success metrics forward as pending goals.
- Original decisions:
  - **D1 — Intent task:** multi-class intent classification first; a separate multi-label experiment is required and must be documented.
  - **D2 — Urgency:** a cue-based urgency score was the original first approach; a learned ordinal head was described as a later upgrade.
  - **D3 — Datasets:** Banking77 was selected as the primary dataset and CFPB complaint narratives were proposed for cross-dataset testing.
  - **D4 — Success targets, written before training:**
    - Intent macro-F1 >= 0.85.
    - Critical-urgency recall >= 0.90.
    - Auto-route at least 70% of tickets at >= 95% accuracy.
- Status: These are starting targets, not achieved results. They may be revised only after comparable baseline evidence and a dated rationale are recorded.
- Rationale: The original project brief and early scaffold decisions must remain traceable even where the implementation has evolved.
- Consequence: Do not describe any target as met based on provisional Banking77 mappings, AI-assisted TWCS labels, first-pass annotations, or the 28-row exploratory V3 validation sample.

## D-010 — Primary intent remains single-label; multi-label is a separate experiment

- Date: 2026-12-12
- Decision: The primary intent task remains one-of-four multiclass classification. The V3 architecture is a multi-task, multi-head model: a four-class intent head and a four-class urgency head share an encoder. It is not a multi-label classifier.
- Decision: Preserve a separate multi-label experiment as part of the original learning outcome. The intended design is to collect additional intent information in `secondary_intents` and `secondary_intent_notes`, then compare a multi-label experiment with the primary single-label baseline on a documented subset.
- Implementation status (2026-12-12): Schema 1.2.0 enables pipe-delimited secondary intents in independent annotation workbooks, merged reviewer records, adjudication queues, and validation. Gold export carries adjudicated secondary labels. A gold-only dataset builder, group-aware split, one-vs-rest TF-IDF trainer, inference CLI, and frozen-test evaluator are implemented. Runtime execution and a reviewed multi-label dataset remain pending.
- Rationale: The primary routing task needs one stable actionable intent, while messages can contain secondary issues that are useful for a separate multi-label learning experiment.
- Consequence: Do not claim that the deployed/current model performs multi-label classification. Run the separate research pipeline only after secondary labels are independently reviewed and adjudicated. Keep secondary labels separate from the primary target and primary-task metrics.

## D-011 — Urgency architecture is an open, evidence-led comparison

- Date: 2026-12-12
- Decision: Preserve the original cue-based urgency approach as a required baseline. The V3 learned urgency head is an implementation deviation from the original sequencing, not proof that the cue-based approach has been superseded.
- Evidence: The repository contains a separate linguistic urgency heuristic in the core prediction pipeline. V3 uses a learned four-class urgency head with masked cross-entropy. The current V3 head is categorical; it is not an ordinal-regression implementation despite the ordered urgency taxonomy.
- Decision: In Phase 3, compare cue-only, learned text-only, and hybrid urgency approaches using human-reviewed/adjudicated urgency labels and identical leakage-safe splits. Record the hypothesis before each run and the verdict afterwards.
- Rationale: The original proposal specifies linguistic cues, while the V3 learned head was developed to explore a shared-encoder multi-task architecture. A final selection requires comparable evidence.
- Consequence: Do not call the V3 urgency head calibrated, ordinal, or validated for Critical urgency. Keep human review mandatory. Any change to the final urgency design must be recorded after the planned comparison.

## D-012 — Complaint is an explicit grievance intent; unrecognised transactions default to Billing

- Date: 2026-12-12
- Decision: Use the primary requested support action and explicit text evidence to distinguish Billing, Technical, Complaint, and General.
- Boundary rule:
  - Use **Billing** by default when the customer is asking the provider to investigate, explain, dispute, or resolve an unrecognised payment, charge, cash withdrawal, transfer, refund, or transaction amount.
  - Use **Complaint** when explicit dissatisfaction with service handling, a repeated/unresolved service failure presented as a grievance, a formal complaint, or an escalation request is itself a material part of the primary requested action.
  - Use **Technical** when the primary requested action is to fix a demonstrated software, device, login, access, connectivity, or system malfunction.
  - Use **General** for routine information or administrative help without a specific financial resolution, technical malfunction, or explicit grievance.
- D-002 remains in force: no Banking77 source category may be automatically mapped to Complaint. A human annotator may assign Complaint to an individual message only when the message itself meets the explicit Complaint definition.
- Rationale: A transaction not recognised by the customer is first a financial investigation request unless the message provides evidence of a separate grievance/escalation intent. Anger or negative sentiment alone is not sufficient for Complaint.
- Consequence: The 168 `card_payment_not_recognised` workbook records currently labelled Complaint require independent re-review under this boundary rule. Do not bulk-relabel them automatically. The same rule must be applied consistently to cash-withdrawal and wallet/payment examples.

## D-013 — Gold labels require recorded human adjudication and provenance

- Date: 2026-12-12
- Decision: `gold_human` is the only ground-truth label quality. Source mappings, AI-assisted candidates, model predictions, first-pass human annotations, and a workbook status of `approved` are not by themselves gold.
- Gold promotion requires:
  - A complete record identity and preserved source/text provenance.
  - An explicit `adjudicated_scope` decision.
  - `in_scope` status for inclusion in the four-class target taxonomy.
  - A supported final adjudicated intent and urgency, with reviewer/adjudicator provenance and a documented rationale.
  - Resolution of disagreements or doubts under the applicable versioned annotation guidance.
  - Export through the validated gold-finalization workflow.
- Records marked `out_of_scope` or `needs_context` are not included in the gold export. They retain their original annotations and notes for audit.
- Implementation constraint: The current validator/finalizer requires both adjudicated intent and adjudicated urgency for an `in_scope` gold-export row. The v2 draft's allowance for urgency to remain masked is not yet supported for an otherwise in-scope gold export. Do not bypass this validator. If intent-only gold with masked urgency is required, update the schema, validator, finalizer and tests under a separately reviewed change before using that policy.
- Rationale: Ground truth must be traceable to resolved human decisions; an approval flag or a single unchallenged annotation does not demonstrate adjudication.
- Consequence: Preserve each annotation stage separately. Never overwrite first-pass labels with adjudicated labels or erase disagreement history.

## D-014 — Domain scope and CFPB status

- Date: 2026-12-12
- Decision: The intended application domain is customer-support triage for financial-services and account/payment workflows, including cards, payments, transfers, refunds, cash withdrawals, balances, and related account support.
- Source policy:
  - Banking77 is the primary financial-services intent source, subject to its candidate-mapping and out-of-taxonomy restrictions.
  - TWCS is an auxiliary customer-support conversation source, not a financial-services-only dataset. Include only records whose text passes the project's explicit scope rules; do not describe all TWCS records as financial-services examples.
  - CFPB complaint narratives are not currently registered as an available project source in `docs/data_sources.md`. The original CFPB cross-dataset-test intention is preserved as a future option, not a completed or currently runnable experiment.
- D-003 remains in force: `compromised_card`, `lost_or_stolen_card`, `lost_or_stolen_phone`, and `card_swallowed` must not be forced into the four current intents. They require a separately approved out-of-scope and human-escalation policy before any taxonomy change.
- CFPB may be considered only after the actual dataset artifact and source terms are verified, data fields and privacy treatment are reviewed, and a source-specific evaluation protocol is documented. Do not assume the data is locally available or silently add it to training.
- Rationale: The dataset register currently identifies Banking77 and TWCS; it does not register a CFPB narrative artifact. TWCS contains general customer-support messages and therefore needs record-level scope screening.
- Consequence: Report results by source. Do not represent TWCS as a pure financial-services benchmark or claim CFPB cross-dataset evaluation has been completed.

## D-015 — Limit dominance by any one fine-grained source intent

- Date: 2026-12-12
- Decision: For each canonical intent class, no single fine-grained source-intent category may contribute more than 25% of that class in a training or evaluation partition.
- Interpretation: The cap applies to a source category such as `card_payment_not_recognised` within a canonical target class, not to the entire dataset/source name. The report must show the contributing source categories and their share of each canonical class.
- Rationale: A model must not obtain apparently strong class performance by learning one narrow source category that dominates the canonical class.
- Consequence: Add an explicit per-split source-category concentration audit to the versioned dataset build and fail validation when the cap is exceeded. The current V3 audit does not establish compliance with this rule; do not assume V3 satisfies it. Any exception requires a documented decision and a clear limitation in reported results.

## D-016 — Retain four urgency levels; Critical requires genuine evidence

- Date: 2026-12-12
- Decision: Retain the four-level ordinal urgency taxonomy: `low`, `medium`, `high`, and `critical`. Do not collapse it to three levels to compensate for missing examples.
- Decision: Critical labels must come from genuine, in-scope examples reviewed by humans under the versioned urgency definitions. Do not create synthetic Critical tickets, infer Critical from intent, or promote AI suggestions/predictions to Critical ground truth.
- Current evidence: V3 has no Critical training or validation examples. The 1,017-row Banking77 review workbook has no urgency field. Critical-urgency recall is therefore not currently measurable on a valid gold test set.
- Consequence: Keep Critical unavailable/masked in model outputs when there is no supported training class. Report Critical recall as **not measurable** until an independent, adjudicated gold test slice contains genuine Critical examples with adequate support. The original >= 0.90 target remains pending, not achieved.

## D-017 — Preserve the 1,017-row Banking77 human-review workbook as a separate, immutable source

- Date: 2026-12-12
- Decision: Preserve the original workbook as immutable input. All cleanup, second review, adjudication, mapping reconciliation, and exports must operate on versioned copies. Never overwrite the original workbook or commit it to Git.
- Recorded provenance:
  - Local private artifact: `data/raw/human_review/harshit[complete] .xlsx`.
  - SHA-256: `C6D15769F99125719187921F017E9A8BED53C6E60C09DC315FCD7230193E0F38`.
  - 1,017 Banking77 records, four reviewers, and no shared overlap between reviewer assignments.
  - No urgency-label field is present.
  - 151 reviewer-note caution flags were observed, including 92 explicit doubts about the intent label.
  - 168 `card_payment_not_recognised` rows are labelled Complaint in the workbook and require re-review under D-012.
  - The workbook records mapping version `1.0.5-candidate`; the current Banking77 mapping is `1.0.6-candidate`. Preserve both values and reconcile through a documented comparison; do not rewrite the original workbook's metadata.
- Guideline provenance limitation: The workbook does not record which annotation-guideline version each reviewer used. The repository contains `docs/annotation_guidelines.md` v1.0 and a newer `docs/annotation_guidelines_v2_draft.md`; the v2 draft still needs an explicit version/effective-date line. Do not claim that the historical workbook was annotated under v2 unless reviewer confirmation or other evidence establishes that.
- Status: Human-reviewed intent annotations only; not an adjudicated gold dataset and not an urgency dataset.
- Consequence: Build one consolidated, blind second-review/adjudication workflow from a derived copy. Include all flagged rows, the 168 Complaint-boundary rows, and a fixed-seed random sample of unflagged rows as specified in Phase 1. Keep reviewer identities and private source text out of public repository artifacts.

## D-018 — Freeze the gold test set only after Phase 1 quality gates

- Date: 2026-12-12
- Decision: Do not designate any current V3 partition or the 1,017-row workbook as the frozen gold test set.
- Decision: After Phase 1 produces enough adjudicated gold records, define a source-aware, conversation-grouped test set with class support documented for each source. Hash the exact exported file, record the split manifest, and maintain an access log containing date, purpose, and commit for every test-set access.
- Protection: The frozen test set must never be used for training, feature/model selection, calibration, threshold selection, or iterative error-driven tuning. Evaluate the selected final model once under the pre-registered protocol.
- Rationale: The current V3 validation data contains provisional Banking77 labels and first-pass TWCS labels, not independent adjudicated gold. The available gold composition and source-specific support are not yet known.
- Consequence: The exact split sizes and per-source composition remain open until the Phase 1 gold inventory is available. Until then, all current evaluations remain exploratory.

---

## D-019 - Security and fraud intents, escalation, and Critical urgency (clarifies D-003)
- Date: 2026-12-12
- Decision status: Open; owner decision required.
- Issue: D-003 excludes compromised_card, lost_or_stolen_card, lost_or_stolen_phone and card_swallowed from the taxonomy. These are the most likely sources of genuine High and Critical urgency, and under schema 1.1.0 out_of_scope rows carry no intent or urgency labels. The model therefore cannot learn Critical from them, and a real fraud ticket could be routed as an ordinary class.
- Options: (A) keep D-003 and use only in-scope unrecognised-transaction intents plus TWCS as the Critical sampling frame, accepting that Critical may stay unmeasurable; (B) add an explicit out-of-scope escalation route that forces human review for security-like text; (C) add a security/fraud category (a taxonomy change needing a logged spec deviation).
- Interim rule: Option A, plus a conservative safety net so out-of-scope-like or security-like text is never auto-routed. No option permits fabricated Critical examples.

## D-020 - Rights status of Twitter-derived artifacts and the public demo (clarifies D-004)
- Date: 2026-12-12
- Decision status: Open; owner decision required. This is not legal advice.
- Issue: D-004 records that TWCS is CC BY-NC-SA 4.0 and that Twitter-derived model artifacts should not be publicly deployed or commercially used without a rights review. The V3 model trained on 79 TWCS rows and is served by a public demo (Vercel frontend plus Hugging Face Space) from a private model repository.
- Options: (A) complete and record a rights review; (B) retrain a public-facing model without TWCS and keep the TWCS-trained model internal; (C) keep the demo as a clearly labelled non-commercial research prototype with attribution and licence notes in the README and model card.
- Consequence: Until decided, README and model card must state the TWCS licence and the non-commercial constraint.

## D-021 - D-008 scope blocker resolved; pilot remains non-gold
- Date: 2026-12-12
- Decision status: Recorded.
- Decision: The out_of_scope blocker named in D-008 was resolved by schema 1.1.0 (commit 1d1d603), which adds in_scope, out_of_scope and needs_context outcomes and exports only adjudicated in_scope rows as gold_human. D-008 is otherwise unchanged: the 200-row TWCS pilot is a review dataset, not gold.
- Consequence: The 50-record self-relabel measures intra-rater repeatability only. Independent second-reviewer agreement, with a shared blind overlap set, is still required before scaling.

## D-022 - Mapping version reconciliation
- Date: 2026-12-12
- Decision status: Recorded; source-version comparison completed.
- Version namespace: the workbook's `mapping_version` field refers to the Banking77-specific `sources.banking77.mapping_version`. In the current `configs/source_label_mapping.yaml`, the top-level global `mapping_version` is `0.1.0-candidate`, while the nested Banking77 source mapping is `1.0.6-candidate`. These are different version scopes and must not be conflated.
- Historical comparison: Banking77 mapping `1.0.5-candidate` is present at commit `2c89a87f8a9ca7bf689d975cdb4cef14f89f52de`. Mapping `1.0.6-candidate` is present at commit `a3cf5b53225c7fbfeb445f5607125b6f08bf3f6a` (2026-12-09), whose parent is the v1.0.5 commit. The mapping diff changes these five source categories:
  - `direct_debit_payment_not_recognised`: Billing / `candidate_provisional` -> no canonical intent / `needs_review`.
  - `receiving_money`: Billing / `candidate_provisional` -> General / `candidate_provisional`.
  - `top_up_by_cash_or_cheque`: Billing / `candidate_provisional` -> General / `candidate_provisional`.
  - `topping_up_by_card`: Billing / `candidate_provisional` -> no canonical intent / `needs_review`.
  - `verify_top_up`: Billing / `candidate_provisional` -> General / `candidate_provisional`.
- Workbook comparison: the immutable 1,017-row workbook has SHA-256 `C6D15769F99125719187921F017E9A8BED53C6E60C09DC315FCD7230193E0F38`; every row carries `1.0.5-candidate`. Its seven source-label groups are `card_payment_not_recognised` (168), `declined_card_payment` (153), `transfer_timing` (128), `failed_transfer` (137), `top_up_failed` (145), `cash_withdrawal_not_recognised` (160), and `apple_pay_or_google_pay` (126). None of the five source labels changed in v1.0.6 occurs in this workbook; therefore **zero of these 1,017 rows are affected by the v1.0.5-to-v1.0.6 mapping diff**.
- Data-quality exception: in the same workbook, 267 nonblank `current_candidate_intent` values are not canonical intents. They repeat source-category names: `cash_withdrawal_not_recognised` (141 rows) and `apple_pay_or_google_pay` (126 rows). The remaining 750 values are blank. Treat the noncanonical values as invalid candidate-field content, not labels. The workbook also has no urgency or adjudicated-scope fields.
- Decision: Preserve the workbook unchanged and preserve `1.0.5-candidate` on every original row. Do not bulk-update the version stamp, do not migrate human labels, and do not use `current_candidate_intent` as a training target. Any cleanup must be made in a versioned derived copy with a row-level audit trail; the human-reviewed intent values remain separate and are not gold until adjudication.
- Consequence: No mapping-version-based row exclusion or remapping is needed for this workbook. Its flagged human labels, Complaint boundary cases and invalid candidate-field values still require the separate Phase 1 review queue. The global mapping activation status remains `not_approved_for_training`.

---


## D-023 — 24 December master build prompt is the authoritative project scope

- Date: 2026-12-24
- Decision status: Recorded from the project owner's SupportIQ master build prompt.
- Source of truth: The original requirement table in the 24 December 2026 master build prompt takes precedence over the temporary SRS v1.1 draft and any older document wording that conflicts with it.
- Task formulation:
  - One primary intent is a four-class multi-class task and remains the routing target.
  - Secondary intents are a separate multi-label task. The end-to-end annotation/export/validation/dataset path and a comparison against multi-class intent are required; both experiments must use the same leakage-safe data splits for a fair comparison.
- Urgency:
  - Linguistic-cue scoring is the primary urgency approach and must return the level, score, and matched cues.
  - Learned urgency is a comparison, not a replacement. A change of primary method requires comparable evidence on adjudicated labels and explicit project-owner approval.
  - Retain low, medium, high, and critical. Never create synthetic Critical tickets or promote AI suggestions/model predictions to gold labels.
- Security and fraud:
  - Security/fraud-like tickets must always reach a human.
  - Do not force out-of-taxonomy security/fraud cases into billing, technical, complaint, or general merely to obtain a model label.
  - Implement a human-review escalation path independent of the predicted primary intent. This resolves the open safety-policy choice in D-019 in favour of a mandatory human route; it does not create a fifth intent class.
- Consequences:
  - D-010 remains compatible and is made mandatory end-to-end by the master prompt.
  - D-011 is clarified: cue-based urgency remains primary; learned and hybrid methods may be compared but may not silently replace it.
  - D-019's interim no-auto-route safety rule remains in force and must be represented explicitly in serving/API tests.
  - Critical recall and confidence-based auto-routing goals remain unachieved until supported by genuine adjudicated gold data.
  - Existing dataset licensing, privacy, provenance, and frozen-test restrictions remain in force.

# Appendix A - Original decisions D1-D4
Verbatim copy from Harshit765G4/ticket-intent-classifier, docs/decisions_log.md (undated in source), copied 2026-12-12. Do not edit.

## D1: Intent task
Multi-class first; multi-label as a documented experiment.
Reason: clean baseline; the "complaint" overlap justifies the experiment.

## D2: Urgency
Cue-based score first; learned ordinal head as an upgrade.
Reason: closest to original spec; avoids labeling before a baseline exists.

## D3: Datasets
Primary: Banking77. Cross-dataset test: CFPB complaints.
Reason: clean benchmark plus realistic, imbalanced, noisy text.

## D4: Success metrics (written BEFORE training)
- Intent macro-F1 >= 0.85
- Critical-urgency recall >= 0.90
- Auto-route >= 70% of tickets at >= 95% accuracy
These are starting targets, to be revised only after baselines, with the reason logged.

## D-023 — 24 December master build prompt is the authoritative project scope

- Date: 2026-12-24
- Decision status: Recorded from the project owner's SupportIQ master build prompt.
- Source of truth: The original requirement table in the 24 December 2026 master build prompt takes precedence over the temporary SRS v1.1 draft and any older document wording that conflicts with it.
- Task formulation:
  - One primary intent is a four-class multi-class task and remains the routing target.
  - Secondary intents are a separate multi-label task. The annotation/export/validation/dataset path and a comparison against multi-class intent are required; both experiments must use the same leakage-safe data splits for a fair comparison.
  - Existing work on the `review/safety-multilabel` branch is retained and must be audited against this acceptance criterion; do not assume that a baseline implementation alone satisfies the requested DistilBERT comparison.
- Urgency:
  - Linguistic-cue scoring is the primary urgency approach and must return the level, score, and matched cues.
  - Learned urgency is a comparison, not a replacement. A change of primary method requires comparable evidence on adjudicated labels and explicit project-owner approval.
  - Retain low, medium, high, and critical. Never create synthetic Critical tickets or promote AI suggestions/model predictions to gold labels.
- Security and fraud:
  - Security/fraud-like tickets must always reach a human.
  - Do not force out-of-taxonomy security/fraud cases into billing, technical, complaint, or general merely to obtain a model label.
  - Implement a human-review escalation path independent of the predicted primary intent. This clarifies the open safety-policy choice in D-019; it does not create a fifth intent class.
- Consequences:
  - D-010 remains compatible and is made mandatory end-to-end by the master prompt.
  - D-011 is clarified: cue-based urgency remains primary; learned and hybrid methods may be compared but may not silently replace it.
  - D-019's interim no-auto-route safety rule remains in force and must be represented explicitly in serving/API tests.
  - Critical recall and confidence-based auto-routing goals remain unachieved until supported by genuine adjudicated gold data.
  - Existing dataset licensing, privacy, provenance, and frozen-test restrictions remain in force.