# SupportIQ Requirements Register

**Version:** 1.0.0  
**Date:** 2026-12-24  
**Status:** Baseline for Stage 0 review  
**Source:** SupportIQ master build prompt, Section 2 (original request) and Sections 3, 6 and 7 (interpretation, staged delivery and traceability).

## Scope

SupportIQ addresses delays caused when support teams manually read and route customer tickets, particularly when ticket volume spikes. It is an experimental decision-support system; human review remains mandatory until the confidence and safety gates are validated.

The original requirement table in the 24 December 2026 master build prompt is authoritative where the temporary SRS v1.1 draft differs.

## Functional requirements

| ID | Requirement | Acceptance evidence | Stage |
|---|---|---|---|
| REQ-001 | Classify each in-scope ticket into exactly one primary intent: `billing`, `technical`, `complaint`, or `general`. The primary intent drives routing. | Per-class precision, recall and F1; macro-F1; confusion matrix on approved, leakage-safe data. | 1–6 |
| REQ-002 | Fine-tune DistilBERT for primary multi-class intent classification using a softmax head and cross-entropy loss. | Reproducible training run and evaluation report on the approved splits. | 6 |
| REQ-003 | Support a separate multi-label intent experiment for secondary intents, including the ability to represent more than one intent for a ticket. Compare it with primary multi-class classification on the same data splits. | Versioned annotation/export/validation/dataset schema; sigmoid head, binary cross-entropy, positive-class weights and per-label thresholds; report macro-F1, micro-F1, Hamming loss, exact-match accuracy and the number of multi-intent tickets. | 1, 3, 6 |
| REQ-004 | Provide a text-cleaning pipeline that normalises Unicode and whitespace, strips HTML, repairs broken encoding, masks personal data, and replaces URLs and handles with placeholders. Preserve an appropriately masked copy for linguistic urgency cues. | Unit tests for every cleaning step; identical cleaning implementation in training and serving. | 4 |
| REQ-005 | Address class imbalance using training-split-only comparisons of no balancing, class weights, random oversampling and majority downsampling. | Validation comparison with per-class precision, recall, F1, macro-F1 and confusion matrices. | 5 |
| REQ-006 | Score urgency primarily from linguistic cues and return one of `low`, `medium`, `high` or `critical`, together with a score and matched cues. | Tests for cue coverage, negation and output contract; comparison against adjudicated urgency labels. | 7 |
| REQ-007 | Compare cue-only urgency with learned and hybrid urgency methods. A learned method must not replace cue-based scoring without supporting evidence and project-owner approval. | Comparable evaluation on the same adjudicated data and documented decision. | 7 |
| REQ-008 | Map primary intent to a department using the canonical label configuration. | Routing tests for every intent and unsupported/out-of-scope cases. | 8–10 |
| REQ-009 | Flag uncertain or unsafe predictions for human review. Confidence must be calibrated on validation data; low-confidence, Critical, security/fraud, unsupported-language and out-of-scope cases must not be silently auto-routed. | Calibration and coverage-versus-accuracy report; tests for every review reason. Keep all tickets in review until thresholds are validated on gold labels. | 8 |
| REQ-010 | Expose ticket prediction through a FastAPI service, including health, metadata, single-prediction and batch-prediction endpoints. An invalid batch item must not fail the entire batch, and ticket text must not be logged. | API contract tests and measured CPU response times. | 9 |
| REQ-011 | Provide a dashboard that displays the API result fields and supports CSV batch upload, urgency-sorted review queues, department/review filters and CSV export. | Browser tests or documented end-to-end smoke tests, including error states. | 10 |
| REQ-012 | Deploy the API and frontend with configuration supplied through environment variables, then perform a one-time final evaluation on the frozen gold test set. | Public smoke test, latency figures, frozen-test report, and completed README/model card/data card/limitations/demo/learning-outcomes documentation. | 11 |
| REQ-013 | Demonstrate the learning outcomes: multi-class versus multi-label classification, handling class imbalance in text data, and deploying NLP classifiers. | Written project explanation and reproducible demonstrations tied to the implemented stages. | 5–11 |

## Quality, safety and data-governance constraints

1. Do not invent results, data, labels or metrics. Use **not measurable** when evidence or class support is insufficient.
2. Do not create synthetic Critical tickets. Made-up text is permitted only in unit tests.
3. AI suggestions, model predictions, provisional source mappings and first-pass annotations are not gold labels.
4. Preserve provenance, dataset hashes, group-aware splits and the frozen-test boundary.
5. Check dataset licences and relevant terms before use or release. Keep private data, annotation workbooks, secrets and credentials out of Git.
6. Security and fraud tickets must always reach a human. Do not force out-of-taxonomy security/fraud examples into the four-intent taxonomy.
7. Do not enable automatic routing until the confidence threshold has been validated on adjudicated gold data.
8. Keep prediction and routing in a separate service layer. Accounts, multi-tenancy, billing, a production database, helpdesk integrations and automatic replies are out of scope for now.

## Non-negotiable success goals

| Goal | Target | Measurement condition |
|---|---:|---|
| Primary intent classification | Macro-F1 >= 0.85 | Approved, leakage-safe evaluation data with all four intents represented. |
| Critical urgency | Recall >= 0.90 | Genuine, independently adjudicated Critical examples in a valid gold test set. Otherwise report **not measurable**. |
| Confidence-based auto-routing | At least 70% coverage at >= 95% accuracy | Calibrated confidence and a threshold selected on validation data, then confirmed once on the frozen test set. |

These are goals, not achieved results. All reports must identify missing class support and any unmet target.
