# SupportIQ — Model Card

**Document status:** Draft — technical and evaluation summary
**Last updated:** 10 December 2026
**Model version:** `multitask_distilbert_v3`
**Deployment:** Hugging Face Space `HeyNerd04/supportiq-api`
**Weights repository:** Private Hugging Face repository `HeyNerd04/supportiq-distilbert-v3`

> **Release status: experimental demonstration only.** This model has not been validated for production use. It must not make or execute customer-impacting decisions without a human reviewer. Every prediction is currently marked `review_required=true`.

## 1. Model overview

SupportIQ is a multi-task text classifier for customer-support ticket triage. It produces two predictions from the ticket text:

- **Primary intent:** `billing`, `technical`, `complaint`, or `general`.
- **Urgency:** `low`, `medium`, `high`, or `critical` in the project taxonomy. The current V3 checkpoint has no critical-urgency training examples; the critical output is therefore masked during inference and must not be treated as supported.

A separate deterministic routing layer maps the predicted intent to a suggested support department. Department is not a separately trained model target.

The system is intended to help a support agent review and prioritize synthetic or carefully sanitized demonstration tickets. It is not an autonomous ticket router, a customer-impact decision-maker, or a replacement for support staff.

## 2. Intended and out-of-scope uses

### Intended uses

- Portfolio and research demonstration of multi-task text classification.
- Exploring primary-intent and urgency suggestions on synthetic or non-sensitive sample tickets.
- Human-reviewed triage experiments where the reviewer can inspect and override every result.
- Further model and data-quality research, including error analysis and annotation improvement.

### Out-of-scope uses

Do not use this checkpoint to:

- Automatically assign, close, reject, deprioritize, or escalate real customer tickets without human review.
- Make decisions involving account access, fraud response, payment disputes, financial eligibility, safety, legal rights, or other high-impact outcomes.
- Claim reliable critical-urgency detection. Critical examples were absent from training and validation.
- Process real customer personal data, credentials, payment details, confidential business information, or sensitive support conversations through the public demo.
- Represent its displayed softmax scores as calibrated probabilities or as a measure of expected correctness.
- Claim multilingual, cross-industry, or production generalization from the current evaluation.

The base checkpoint is English `distilbert-base-uncased`. The project has not established multilingual performance. Unsupported or uncertain language should be handled by a human, not treated as a supported prediction.

## 3. Architecture

- **Base encoder:** `distilbert-base-uncased`.
- **Shared representation:** the first-token encoder representation, followed by dropout (`p=0.2`).
- **Intent head:** linear classification layer with four logits.
- **Urgency head:** linear classification layer with four logits.
- **Task formulation:** two separate single-label, multi-class classification tasks trained jointly (multi-task learning); this is not a multi-label intent model.
- **Loss:** cross-entropy per head. Missing targets use `-100` and are excluded from that head's loss.
- **Class weighting:** square-root inverse-frequency weights calculated from the training partition.

Banking77 has no urgency labels, so its examples contribute to intent learning only. The V3 inference service masks the critical urgency logit because critical was absent from the training data. This masking prevents the system from presenting critical as a learned class; it does not establish that high-risk tickets will be detected.

## 4. Training data and provenance

The V3 training run used a source-harmonized experimental dataset:

| Training source | Rows | Label status | Role |
|---|---:|---|---|
| Banking77 candidate training partition | 6,676 | Provisional coarse mapping (`1.0.6-candidate`) | Intent labels only; no urgency labels; no complaint class |
| TWCS V3 candidate pool | 79 | AI-assisted weak-label candidates; human approval was pending in the candidate-pool report | Supplies examples for all four intent labels and supported urgency levels |
| **Total training rows** | **6,755** | **Experimental mixed-provenance labels** | Not an adjudicated gold training set |

The 79 TWCS V3 candidates were retained from a 97-record candidate pool after a boundary audit; 18 candidates were held out. **All 79 retained candidates remained pending human approval** in the V3 manifest. The retained intent candidates were 29 technical, 28 complaint, 13 general, and 9 billing. For urgency, 77 candidates had a weak-label target (21 low, 52 medium, 4 high); 2 urgency targets were masked. There were no critical examples. The V3 manifest records the candidate-pool SHA-256 as `d61338a9e51778992171ec017ab97bf997071f77b7da1856dd1e9b323beb97c6` and reports zero train/validation text-hash overlap.

### Validation data

The recorded validation partition contains 1,698 rows:

- 1,670 Banking77 candidate validation rows.
- 28 group-held-out TWCS first-pass annotated rows.

The V3 manifest records the validation CSV SHA-256 as `e27b60ef33f039baae70e8b9061107de13080bf338e60890336c9badba9a7468`; the training CSV SHA-256 is `28380e80c44ec01311328d2468f1519855bc7bdf93f9808f191e565a89778b80`. The V3 manifest says its validation partition was copied byte-for-byte from V1 and no V3 AI revision candidates were applied to validation.

The TWCS subset contains all four intent classes and low, medium, and high urgency examples, but it is very small. Its labels are first-pass pilot annotations, not adjudicated gold. The 63 pilot records marked `needs_context` were not assigned replacement labels. The 50 overlapping second-annotator records were not merged into this model's training set.

The official Banking77 test split was not loaded. There is no frozen, adjudicated, independent gold test set for this model. The reported metrics below are validation diagnostics only.

## 5. Training procedure

The recorded training implementation uses:

| Setting | Value |
|---|---|
| Base checkpoint | `distilbert-base-uncased` |
| Epochs requested / recorded | 3 / 3 |
| Batch size | 2 |
| Maximum sequence length | 128 tokens |
| Optimizer | AdamW |
| Learning rate | `2e-5` |
| Gradient accumulation | 8 steps |
| Training device | CUDA |
| Selected checkpoint | Epoch 3 |
| Model-selection score at selected epoch | `0.6462` (mean task macro-F1 used for checkpoint selection; **not** a standalone test score) |
| Training seed | Not recorded in `training_summary.json`; the V3 dataset manifest records seed `42` for dataset construction |

The training summary records 6,755 training rows, 1,698 validation rows, three completed epochs, and `critical` as missing from training. The training implementation's default seed is 42, but the run summary does not persist the actual training seed; this card therefore does not assert that the trainer was invoked with that default. The summary records `dataset_manifest_sha256` as `256a9de0f72d13f0ef488445a2e36720e2115bb53f8a1e0dd7300210f148d39b`.

The training script applies independent masked losses: records without an urgency label do not contribute to urgency loss. The training summary and exact V3 dataset manifest should be retained with the model artifact.

## 6. Evaluation results

### V3 TWCS source-specific validation

The following results are from 28 first-pass annotated TWCS validation tickets. They are not gold-standard or production metrics.

| Task | Support | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Intent (four classes) | 28 | 0.61 | 0.48 |
| Urgency (classes with validation support: low, medium, high) | 28 | 0.607 | 0.393 |

**Intent per-class results**

| Intent | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Billing | 0.00 | 0.00 | 0.00 | 3 |
| Technical | 0.50 | 0.83 | 0.62 | 6 |
| Complaint | 0.67 | 0.80 | 0.73 | 10 |
| General | 0.80 | 0.44 | 0.57 | 9 |

**Urgency per-class results**

| Urgency | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Low | 0.75 | 0.33 | 0.46 | 9 |
| Medium | 0.58 | 0.93 | 0.72 | 15 |
| High | 0.00 | 0.00 | 0.00 | 4 |
| Critical | Not measurable | Not measurable | Not measurable | 0 |

### Interpretation

- The intent score varies substantially by class. Billing had zero correct predictions on three validation examples; the small support makes this result highly uncertain, but it is an important failure signal.
- High urgency recall was 0.00 on four validation examples. The current model therefore provides no evidence that it can identify high-urgency tickets reliably.
- Critical urgency was absent from both training and validation. The model does not learn or evaluate this category.
- Twenty-eight validation tickets are far too few to establish reliable performance. These results should not be advertised as a benchmark or customer outcome.
- Banking77 validation results from the separate TF-IDF baseline must not be conflated with these V3 DistilBERT results. Those baseline metrics concern a three-class provisional mapping within Banking77, not the four-intent / urgency task.

## 7. Annotation reliability and data-quality risks

The 200-record TWCS pilot review found 137 first-pass completed records and 63 `needs_context` records. Among 35 valid paired examples in the 50-ticket annotator overlap:

- Intent Cohen's kappa: `0.5322` (raw agreement `0.6857`).
- Urgency quadratic-weighted kappa: `0.3275` (raw agreement `0.5143`).

This is a small early reliability check, not a population-level estimate. It signals that the annotation guidelines and urgency judgments need further review before any pilot records can be promoted to gold labels. A blind self-relabel exercise by the same annotator measures intra-annotator consistency only; it is not a substitute for independent review.

Other material data risks:

- Banking77 is a banking-specific taxonomy mapped into broader project categories. Some source intents do not align naturally with the four project intents.
- Banking77 supplies neither complaint labels nor urgency labels.
- TWCS is historical, public social-media data with platform and brand selection bias.
- The training sources have different label provenance and language styles; combined metrics can conceal source-specific failure.
- PII masking is best-effort and is not guaranteed anonymization.

## 8. Fairness, robustness, and safety considerations

No formal fairness, subgroup, adversarial, out-of-domain, multilingual, or robustness evaluation has been completed. Performance may vary by language, writing style, product domain, customer group, ticket length, source platform, and the prevalence of each class. The project has not measured these differences.

Urgency is especially sensitive to context. Anger, punctuation, capitalization, and negative sentiment are not reliable substitutes for actual impact or time sensitivity. A model prediction must not be used to deprioritize a ticket or override a customer's stated risk.

The deployed Space is a public demo endpoint, and the browser connects to it directly. The demo is not an authenticated multi-tenant service with production privacy, retention, audit, or abuse controls. Use synthetic or non-sensitive test text only.

## 9. Confidence and human oversight

The service returns softmax scores for each head. These scores have not been calibrated, and no validation-derived confidence threshold is configured. They must not be interpreted as calibrated probabilities.

Every inference response is marked for human review. This is an intentional safety invariant, not a temporary UI preference. A reviewer must independently inspect the ticket and may reject or correct both predictions and the department suggestion. The department suggestion is a deterministic mapping from intent, not evidence of a correct routing decision.

## 10. Reproducibility artifact status

The repository report `reports/MULTITASK_DATASET_BUILD_2026-12-08.md` documents the earlier V1 source-harmonization smoke build (6,785 training rows), not the exact V3 training revision described above (6,755 rows). The V3 manifest identifies the candidate pool, row counts, source counts, label provenance, split hashes, and the V1 validation-manifest lineage. The training summary records its dataset-manifest hash and the completed epoch history.

At the time this card was prepared, the user’s local V3 output directory contained the encoder, tokenizer files, `multitask_model.pt` (265,510,943 bytes), labels, and training summary. The V3 dataset manifests also existed locally under `data/processed/`. These local files were not shown in the public repository listing. The model weights are stored separately in the private Hugging Face model repository. Therefore the public GitHub repository alone does not contain all artifacts needed to reproduce the exact checkpoint.

Before claiming exact reproducibility, archive a sanitized, text-free/PII-free copy of the V3 manifest, training summary, candidate-pool aggregate report, exact training command/configuration, and code commit identifier. Do not commit ticket text, raw annotations, private weights, or secrets.

## 11. Deployment and artifacts

- **Dashboard:** https://supportiq-steel.vercel.app
- **Inference API:** https://huggingface.co/spaces/HeyNerd04/supportiq-api
- **Weights location:** private Hugging Face repository `HeyNerd04/supportiq-distilbert-v3`
- **Repository implementation:** `src/models/multitask_distilbert.py`, `src/models/train_multitask_distilbert.py`, and `src/serving/model_service.py`

The currently deployed dashboard uses the Gradio Space through `@gradio/client`. The repository also contains a separate local FastAPI implementation; it is not the API currently called by the deployed dashboard.

## 12. Licensing and commercial-use restrictions

The training corpus includes Banking77 and TWCS-derived material. The project data card records Banking77 as CC BY 4.0 and TWCS as CC BY-NC-SA 4.0; the TWCS Kaggle listing also asks users to contact the dataset creator for full-dataset or commercial applications. These terms require careful review. Do not assume that code, model weights, or a deployed service trained on this data are cleared for commercial use. Obtain written permission where required and qualified legal review before commercial distribution or use. This model card is not a legal opinion.

## 13. Required work before any production or commercial claim

1. Obtain a sufficiently large, independently reviewed, adjudicated gold set covering all intents, urgency levels (including critical), and out-of-scope/context-dependent examples.
2. Fix the annotation schema so out-of-scope status is represented separately from the four intent classes.
3. Improve independent annotator agreement, document adjudication, and retain unresolved tickets as unresolved.
4. Build a frozen, leakage-audited, conversation-group-aware test set that is not used for model selection.
5. Re-run source-specific and class-specific evaluation with confidence intervals, confusion matrices, error analysis, calibration, and coverage-versus-risk analysis.
6. Establish meaningful high- and critical-urgency recall before considering any urgency-based automation.
7. Review data rights, privacy, retention, security, and deployment terms before handling customer data or commercializing the model.
8. Add authenticated API access, rate limiting, abuse controls, logging redaction, tenant isolation, monitoring, and an operational human-review workflow.

Until these gates are met, SupportIQ V3 should remain an experimental, human-reviewed demonstration.

## 14. References within this repository

- [`docs/data_card.md`](data_card.md) — source provenance, preprocessing, licensing notes, and known data risks.
- [`docs/annotation_guidelines.md`](annotation_guidelines.md) — intent and urgency definitions and annotation process.
- [`reports/TWCS_PILOT_READINESS_2026-12-08.md`](../reports/TWCS_PILOT_READINESS_2026-12-08.md) — pilot coverage and inter-annotator agreement.
- [`reports/MULTITASK_DATASET_BUILD_2026-12-08.md`](../reports/MULTITASK_DATASET_BUILD_2026-12-08.md) — original harmonized data build report; read alongside the later V3 candidate-pool report.
