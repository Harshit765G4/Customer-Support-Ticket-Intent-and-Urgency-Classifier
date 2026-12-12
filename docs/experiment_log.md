# SupportIQ — Experiment Log

**Document status:** Phase 0 documentation; historical records reconstructed from repository reports  
**Created:** 2026-12-12  
**Canonical repository:** `Harshit765G4/Customer-Support-Ticket-Intent-and-Urgency-Classifier`  
**Project status:** Experimental prototype; mandatory human review remains enabled

> **Interpretation rule:** This log distinguishes exploratory candidate-label experiments, first-pass annotation studies, dataset-build checks, software validation, and learned-model experiments. None of the historical model metrics in this document is a human-gold test result. Missing metadata is written as **not recorded**; it must not be inferred from defaults or neighbouring runs.

## 1. Experiment-recording policy

Every new experiment must have a dated record with:

- Experiment ID and question/hypothesis.
- Git commit SHA and branch at run time.
- Exact command and fully resolved configuration.
- Dataset version, source composition, label provenance, and data hashes.
- Trainer/sampler seed(s); distinguish these from dataset-build or split seeds.
- Environment and dependency versions, device, and hardware.
- Results by source and class, including class support, confusion matrices, and uncertainty where applicable.
- Limitations, failures, deviations from the original project brief, and a verdict.
- Exact paths and hashes of generated artifacts, excluding raw ticket text, private annotation files, credentials, and model weights from Git.

Do not begin an experiment before writing its hypothesis and protocol. Do not change several independent variables in one experiment. For final comparisons, use at least three recorded trainer seeds and report mean ± standard deviation.

### Label and evaluation restrictions

- Banking77 mapped labels are provisional candidates under an unapproved mapping.
- TWCS AI-assisted candidate labels are weak labels, not human gold.
- TWCS first-pass annotations are not adjudicated gold.
- `gold_human` is the only ground-truth label quality, subject to the adjudication and test-set controls in `docs/decisions.md`.
- The current project has no frozen, independent, adjudicated gold test set.
- The official Banking77 test split was not loaded in the runs recorded below.
- A high score against provisional source-mapped labels is not evidence of generalization or operational readiness.
- Report Banking77, TWCS, and mixed results separately. Never use a blended score to conceal source or class limitations.

## 2. Historical experiment index

| ID | Date | Work item | Data / labels | Outcome | Evidence status |
|---|---|---|---|---|---|
| EXP-001 | 2026-12-08 | TF-IDF intent baselines | Banking77, 3 provisional candidate intents | Logistic Regression macro-F1 0.9610; Linear SVM 0.9690 | Exploratory only |
| EXP-002 | 2026-12-08 | Initial callable prediction pipeline | Banking77 candidate-only model plus separate urgency rules | Logistic Regression used for probability output; routing/review logic added | Prototype / software validation |
| EXP-003 | 2026-12-08 | Multi-task dataset V1 smoke build | Banking77 + 109 first-pass TWCS labels | 6,785 train / 1,698 validation; zero recorded text-hash overlap | Dataset-build validation; not V3 |
| EXP-004 | 2026-12-09 (report prepared 2026-12-10) | V3 shared-encoder DistilBERT | 6,676 Banking77 candidates + 79 AI-assisted TWCS candidates | Selected epoch 3; TWCS-only intent macro-F1 0.48 and urgency macro-F1 0.393 | Experimental; no gold evaluation |
| EXP-005 | 2026-12-08 | TWCS annotation reliability pilot | 200 pilot records; 35 valid independently double-labelled pairs | Intent kappa 0.5322; urgency QWK 0.3275 | Annotation-quality diagnostic only |

The records below provide the known details and list the metadata that must be recovered or recorded before exact reproduction.

---

## 3. EXP-001 — Banking77 TF-IDF baselines

**Run date:** 2026-12-08  
**Evidence:** `reports/BASELINE_REPORT_BANKING77_2026-12-08.md`, `reports/INITIAL_PREDICTION_PIPELINE_2026-12-08.md`  
**Experiment type:** Single-label intent classification baseline  
**Status:** Completed; exploratory only

### Hypothesis / question

Can conventional sparse-text baselines separate the three available coarse Banking77 candidate intents and provide a reference point before evaluating the DistilBERT path?

### Dataset and provenance

- Mapping version: `1.0.6-candidate`.
- Candidate-only export: 8,346 records.
- Train: 6,676; validation: 1,670.
- Split seed: 42 (the report identifies this as the split random seed).
- Split was stratified by the original 64 Banking77 source categories.
- Validation support: Billing 823, General 766, Technical 81.
- Target field: `intent_experimental_candidate`.
- Target classes: Billing, General, Technical.
- Complaint support: 0.
- Urgency targets: absent.
- Canonical `intent` remained blank in the source export; zero source rows were marked training-eligible.
- Official Banking77 test split: not loaded.

The V1.0.6 candidate export was re-mapped from an already PII-masked and deduplicated v4 export. The original Banking77 raw dataset was not re-downloaded for this run. Therefore the report does not establish a fresh end-to-end raw-source reproduction.

### Models and results

| Model | Accuracy | Macro precision | Macro recall | Macro-F1 |
|---|---:|---:|---:|---:|
| TF-IDF + Logistic Regression | 0.9725 | 0.9530 | 0.9695 | **0.9610** |
| TF-IDF + Linear SVM | 0.9772 | 0.9727 | 0.9655 | **0.9690** |

Per-class F1:

| Model | Billing | General | Technical |
|---|---:|---:|---:|
| Logistic Regression | 0.9770 | 0.9718 | 0.9341 |
| Linear SVM | 0.9800 | 0.9771 | 0.9500 |

Linear SVM was the stronger baseline by the reported validation metrics. Its report records 38 validation errors and identifies source categories for manual error inspection. Those error signals are review leads, not permission to change mappings automatically.

### Reproducibility metadata

| Field | Recorded value |
|---|---|
| Split seed | 42 |
| Trainer/model random seed | Not recorded in the report |
| Git commit SHA at exact run time | Not bound to the run in the report |
| Exact TF-IDF vectorizer parameters | Not recorded in the report |
| Exact Logistic Regression / Linear SVM hyperparameters | Not recorded in the report |
| Python / scikit-learn versions | Not recorded in the report |
| Environment/device | Not recorded in the report |
| Dataset CSV hashes | Not included in this baseline report |

Do not assume library defaults or fill these gaps retrospectively without the original run artifacts.

### Verdict and limitations

- This is a three-class, same-source validation experiment on provisional mapped labels.
- It does not measure complaint classification, urgency, cross-source generalization, or gold-label performance.
- The technical class has only 81 validation examples.
- The reported high scores may reflect source-category wording and mapping regularities.
- Linear SVM had the higher reported macro-F1, while Logistic Regression was selected for the initial CLI because it provides class probabilities. These scores are not calibrated probabilities.
- No model-selection or threshold decision for the final system should be based on this candidate-label validation alone.

**Next action:** When baselines are rerun for Phase 3, use the same approved, leakage-safe four-intent split for majority, rules, TF-IDF + Logistic Regression, Linear SVM, and DistilBERT. Persist the complete vectorizer/classifier configuration, source-slice metrics, seed, commit and data hashes.

---

## 4. EXP-002 — Initial callable prediction pipeline

**Run date:** 2026-12-08  
**Evidence:** `reports/INITIAL_PREDICTION_PIPELINE_2026-12-08.md`, `docs/CORE_PREDICTION_PIPELINE.md`  
**Experiment type:** Prototype integration and software validation  
**Status:** Implemented; not a validated triage system

### Scope

The initial callable workflow combined:

- TF-IDF + Logistic Regression for three-class Banking77 candidate intent prediction.
- A separate linguistic/rule-based urgency heuristic with rule evidence.
- Deterministic department suggestions from the predicted intent.
- Human-review reasons and a JSON CLI response.

The Logistic Regression model was used in the CLI because it exposes class-probability scores. The separate urgency heuristic was not a learned model and its output was not treated as a training label.

### Validation evidence

The report records reproduction of the Banking77 candidate validation metrics:

- Logistic Regression accuracy: 0.9725; macro-F1: 0.9610.
- Linear SVM accuracy: 0.9772; macro-F1: 0.9690.
- Train/validation: 6,676 / 1,670.
- Historical full test suite: 107 passed.
- Python compilation for the new serving modules and baseline trainer: passed.
- CLI smoke prediction: recorded as passed in the 8 December session checkpoint.

### Limitations

- The model supported only Billing, General and Technical.
- No confidence threshold had been calibrated.
- The urgency heuristic was not calibrated and did not create labels.
- Every prediction was flagged for human review because Complaint coverage and validated thresholds were absent.
- Department output was a deterministic mapping, not a separately trained prediction.

**Verdict:** A useful end-to-end prototype milestone. It did not satisfy the original success target for 70% routing coverage at 95% accuracy.

---

## 5. EXP-003 — Multi-task dataset V1 smoke build

**Run date:** 2026-12-08  
**Evidence:** `reports/MULTITASK_DATASET_BUILD_2026-12-08.md`, `docs/SESSION_CHECKPOINT_2026-12-08.md`  
**Experiment type:** Dataset harmonization / builder smoke test  
**Status:** Completed; superseded by the later V3 dataset build

### Dataset composition

| Partition / source | Rows |
|---|---:|
| Banking77 train | 6,676 |
| TWCS train (first-pass completed labels) | 109 |
| **Combined train** | **6,785** |
| Banking77 validation | 1,670 |
| TWCS validation (group-held-out) | 28 |
| **Combined validation** | **1,698** |

The builder reported zero exact/normalized masked-text hash overlaps across train and validation. It removed no duplicate rows in this smoke build.

Training class support:

| Intent | Train |
|---|---:|
| Billing | 3,298 |
| Technical | 350 |
| Complaint | 38 |
| General | 3,099 |

| Urgency | Train |
|---|---:|
| Low | 42 |
| Medium | 54 |
| High | 13 |
| Critical | 0 |

The 63 TWCS records marked `needs_context` were excluded. The 50 overlapping Annotator 2 records were not merged into this dataset. Banking77 urgency values were masked with `urgency_id=-100`.

### Execution status

The dataset builder completed. The DistilBERT model architecture, masked-loss logic, training CLI and inference CLI were implemented and unit-tested. **DistilBERT fine-tuning was not performed as part of this smoke-build report** because Transformers/model checkpoint setup was not available in that environment at that time.

The 8 December session checkpoint records a later suite result of 113 tests passed for that work copy. This is historical test evidence, not a current rerun result.

### Important chronology note

This V1 smoke build used 109 completed first-pass TWCS records and totals 6,785 training rows. It must not be confused with the later V3 dataset build, which used a 79-row AI-assisted TWCS candidate pool and totals 6,755 training rows.

**Verdict:** Dataset-construction and architecture smoke validation only; no learned DistilBERT performance result is attributable to this record.

---

## 6. EXP-004 — SupportIQ V3 shared-encoder DistilBERT

**Training report prepared:** 2026-12-10  
**Training summary last-write time reported:** 2026-12-09 15:31:20 (local time as recorded by the report)  
**Evidence:** `reports/SUPPORTIQ_V3_EXPERIMENT_REPORT.md`, `docs/data_audit.md`  
**Model artifact directory (local/private):** `experiments/multitask_distilbert_v3/`  
**Dataset build ID:** `experimental_multitask_distilbert_v3_twcs_boundary_screened_weak_labels`  
**Experiment type:** Joint intent and urgency classification  
**Status:** Experimental; no gold validation

### Hypothesis / question

Can a shared DistilBERT encoder with separate intent and urgency heads provide an initial joint-learning model while independently masking missing targets?

### Architecture

- Base model: `distilbert-base-uncased`.
- Shared encoder representation: first-token representation.
- Dropout: 0.2 before task heads.
- Intent head: four logits — Billing, Technical, Complaint, General.
- Urgency head: four logits — Low, Medium, High, Critical.
- Task formulation: multi-task, multi-head multiclass classification (one single-label target per head), not multi-label intent classification.
- Loss: separately calculated cross-entropy for the two heads.
- Missing targets: `-100` masked from that head's loss.
- Class weighting: square-root inverse-frequency weights calculated from training partition only.
- Selected checkpoint: epoch 3, using the mean of supported-class validation macro-F1 values for the two tasks on the combined validation partition.

### Dataset composition and lineage

| Source | Train | Validation | Label provenance |
|---|---:|---:|---|
| Banking77 | 6,676 | 1,670 | Provisional mapping v1.0.6-candidate |
| TWCS | 79 | 28 | AI-assisted weak candidates in train; first-pass human annotations in validation |
| **Total** | **6,755** | **1,698** | **Mixed experimental provenance** |

The 79 TWCS V3 training candidates were retained from 97 candidates after a text-only boundary audit held 18. All 79 retained candidates remained pending human approval. The 28 TWCS validation examples were first-pass annotations, not adjudicated gold.

Training intent distribution:

| Intent | Rows |
|---|---:|
| Billing | 3,297 |
| Technical | 354 |
| Complaint | 28 |
| General | 3,076 |
| **Total** | **6,755** |

Observed urgency targets:

| Urgency | Rows |
|---|---:|
| Low | 21 |
| Medium | 52 |
| High | 4 |
| Critical | 0 |
| **Observed targets** | **77** |

Banking77 contributed intent candidates only. No Banking77 urgency labels were fabricated. Two of the 79 TWCS urgency values were masked.

Recorded dataset integrity:

- Dataset-construction seed: 42 (this is not the model trainer seed).
- Train/validation normalized text-hash overlaps: 0.
- Official Banking77 test split loaded: false.
- Validation partition was copied byte-for-byte from V1; V3 candidate revisions were not applied to validation.
- Dataset manifest SHA-256: `256a9de0f72d13f0ef488445a2e36720e2115bb53f8a1e0dd7300210f148d39b`.
- Training CSV SHA-256: `28380e80c44ec01311328d2468f1519855bc7bdf93f9808f191e565a89778b80`.
- Validation CSV SHA-256: `e27b60ef33f039ba70e8b9061107de13080bf338e60890336c9badba9a7468`.

### Training configuration

| Setting | Value recorded in V3 report |
|---|---|
| Base model | `distilbert-base-uncased` |
| Requested / recorded epochs | 3 / 3 |
| Batch size | 2 |
| Maximum sequence length | 128 |
| Optimizer | AdamW |
| Learning rate | 2e-5 |
| Gradient accumulation | 8 |
| Device | CUDA |
| Selected epoch | 3 |
| Combined-validation checkpoint-selection score | 0.6461950316153422 |
| Trainer seed | **Not recorded** |
| Exact command line | Not recorded in the training summary |
| Exact source commit used for training | Not established |

The V3 report records the source-file commit SHAs it inspected, but those commits have later timestamps than the reported training-summary timestamp. The evidence does not prove that these exact source revisions were used for the run. The model trainer seed is absent from `training_summary.json`; do not infer it from the dataset-build seed 42 or the trainer's default argument.

### Epoch history

| Epoch | Mean training loss | Combined-validation selection score |
|---:|---:|---:|
| 1 | 0.3076223826 | 0.5056526716 |
| 2 | 0.1024634061 | 0.5466480738 |
| 3 | 0.0503955148 | 0.6461950316 |

The selection score was used for checkpoint selection. It is not a test score, not an independent gold score, and not equivalent to accuracy.

### Evaluation — TWCS-only validation slice

The following results are for 28 first-pass annotated TWCS validation examples only:

| Task | Support | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Intent | 28 | 0.61 | 0.48 |
| Urgency (classes represented in validation) | 28 | 0.607 | 0.393 |

Intent class metrics:

| Intent | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Billing | 0.00 | 0.00 | 0.00 | 3 |
| Technical | 0.50 | 0.83 | 0.62 | 6 |
| Complaint | 0.67 | 0.80 | 0.73 | 10 |
| General | 0.80 | 0.44 | 0.57 | 9 |

Urgency class metrics:

| Urgency | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Low | 0.75 | 0.33 | 0.46 | 9 |
| Medium | 0.58 | 0.93 | 0.72 | 15 |
| High | 0.00 | 0.00 | 0.00 | 4 |
| Critical | Not measurable | Not measurable | Not measurable | 0 |

The report includes confusion matrices. The recorded signals requiring investigation include zero correct Billing predictions among three examples and zero High-urgency recall among four examples. Critical has zero training and validation support and is masked at inference.

### Artifact evidence

- Local checkpoint file: `multitask_model.pt`.
- Reported checkpoint SHA-256: `A58C47A248BD8DC8C8C50F85A9319C1D3AED33E3B4ED31C6BE5262E3C4E0C9D0`.
- The report identifies a private Hugging Face model repository as the model-weight location.
- Do not commit the checkpoint, tokenizer/model weights, private text data, or credentials to the public repository.

### Verdict and limitations

The experiment demonstrates that the V3 multi-task training path ran and produced a checkpoint. It does **not** demonstrate reliable customer-support classification:

- Training labels mix provisional Banking77 mapped candidates and AI-assisted TWCS weak candidates.
- Validation includes provisional Banking77 labels and only 28 TWCS first-pass annotations.
- Critical urgency is absent and not learned or evaluated.
- High urgency recall on the 4-example TWCS slice is 0.00.
- The trainer seed and exact run commit are not recorded.
- There is no frozen independent gold test set, calibration, or validated auto-routing threshold.
- The urgency head uses categorical cross-entropy despite the ordinal urgency taxonomy; cue-based and hybrid alternatives still need controlled comparison.

**Verdict:** Experimental checkpoint only. Every prediction must continue to require human review. Do not present the checkpoint-selection score or exploratory TWCS metrics as final performance.

### Reproducibility requirements for the next DistilBERT run

Before training, write a versioned config and record:

1. Exact Git commit SHA and clean/dirty worktree state.
2. Exact command-line arguments and resolved configuration.
3. Actual trainer seed (and all data/split seeds separately).
4. Python, PyTorch, Transformers, Tokenizers, CUDA and driver versions.
5. GPU name and available memory.
6. Dataset manifest SHA-256 and source-specific class/urgency counts.
7. Model/tokenizer revision, checkpoint identifier and weight hashes.
8. Per-epoch per-source metrics, per-class support, confusion matrices and selected-checkpoint rule.

For final comparisons, run at least three trainer seeds and report mean ± standard deviation. Do not tune against the frozen gold test set.

---

## 7. EXP-005 — TWCS annotation reliability pilot

**Report date:** 2026-12-08  
**Evidence:** `reports/TWCS_PILOT_READINESS_2026-12-08.md`  
**Experiment type:** Annotation quality / inter-annotator agreement diagnostic  
**Status:** Completed as a pilot diagnostic; not gold-ready

### Pilot

- Total sampled records: 200.
- Annotator 1 completed: 137.
- Annotator 1 marked `needs_context`: 63.
- Independently overlapping records: 50.
- Valid pairs with labels from both annotators for both targets: 35.

Completed Annotator 1 intent counts:

| Intent | Rows |
|---|---:|
| Billing | 13 |
| Technical | 31 |
| General | 45 |
| Complaint | 48 |
| **Total** | **137** |

Completed Annotator 1 urgency counts:

| Urgency | Rows |
|---|---:|
| Low | 51 |
| Medium | 69 |
| High | 17 |
| Critical | 0 |
| **Total observed urgency** | **137** |

### Agreement results

| Measure | Result |
|---|---:|
| Intent raw agreement | 0.6857 |
| Intent Cohen's kappa | 0.5322 |
| Urgency raw agreement | 0.5143 |
| Urgency quadratic-weighted kappa | 0.3275 |

### Interpretation

The overlap is small and is an early warning, particularly for urgency guideline consistency. It is not a stable population-level estimate. One invalid Annotator 2 row used `critical` as an intent; it was excluded from valid paired agreement rather than guessed or silently corrected.

A blind 50-record self-relabel sample was prepared using seed 42. The report states that the labels were hidden, but does not record a completed second-pass result. If completed, it measures intra-annotator consistency only and cannot substitute for independent second-review agreement.

**Verdict:** The pilot did not meet the gold-set readiness gate. Improve guideline clarity, add independent overlap, adjudicate disagreements, and preserve all first-pass labels. Do not promote the pilot to gold based on this agreement report.

---

## 8. Known unlogged or incomplete experiment details

The repository reports do not provide all metadata needed for exact reproduction of historical runs.

| Gap | Affected work | Required action |
|---|---|---|
| Exact TF-IDF parameters and library versions | EXP-001 | Recover from local run artifacts if retained; otherwise mark unavailable and rerun with a committed config |
| Trainer seed | EXP-004 V3 | Not recoverable from report; new runs must record explicitly |
| Exact Git commit used during V3 training | EXP-004 | Not established; new runs must save commit at run start |
| Complete dependency/environment snapshot | EXP-001 / EXP-004 | Capture versions and hardware details in next run |
| Exact V3 invocation command | EXP-004 | Recover only from retained local transcript; otherwise do not invent |
| Completed same-annotator blind relabel result | EXP-005 | Locate and audit the returned workbook if it exists; do not assume completion |
| Approved four-intent gold baseline | Future | Wait until Phase 1 produces an adjudicated gold development set |
| Cue-based vs learned vs hybrid urgency comparison | Future | Phase 3 controlled experiment on human-reviewed/adjudicated urgency labels |
| Multi-label intent experiment | Future | Requires schema/exporter/validator support for `secondary_intents` and a documented subset |
| Imbalance strategy comparison | Future | Compare one change at a time on training data only |

## 9. Next planned experiments (not yet run)

These are planned, not completed. Each must receive its own record before execution.

### EXP-NEXT-A — Four-class intent baselines

Compare majority baseline, keyword/rule baseline, TF-IDF + Logistic Regression, Linear SVM and DistilBERT on the same four-class data split with human-adjudicated labels. Report source slices, class support, per-class precision/recall/F1, macro-F1, confusion matrices and bootstrap confidence intervals for evaluation sets under 500 records.

### EXP-NEXT-B — Urgency architecture comparison

Compare:
- Cue-only urgency score, following the original brief.
- Learned text-only urgency head.
- Hybrid cue + text approach.

Use only human-reviewed/adjudicated urgency labels. Keep the four-level ordinal taxonomy. Critical recall is **not measurable** until a valid gold test slice contains genuine Critical examples.

### EXP-NEXT-C — Imbalance strategy

Compare class weights, focal loss, resampling and (only where justified) augmentation, one change per experiment. Evaluate on the same split and prioritize macro-F1 and per-class support rather than accuracy alone.

### EXP-NEXT-D — Multi-label intent experiment

Enable and validate `secondary_intents` end-to-end before training. Compare the primary multiclass baseline with a multilabel approach on a documented subset. Do not describe the current V3 head as multilabel.

### EXP-NEXT-E — Multi-seed final candidate

After the dataset, gold development set and model-selection policy are frozen, run at least three recorded seeds for the selected configuration. Report mean ± standard deviation and retain failed runs in the log.

---

## 10. Current experiment status

| Area | Current status |
|---|---|
| TF-IDF baseline | Completed; provisional three-class Banking77 only |
| Callable prediction pipeline | Implemented; experimental, human review always required |
| Multi-task data builder | Implemented; V1 smoke build and later V3 build documented separately |
| V3 DistilBERT | Trained; experimental, no gold benchmark |
| Annotation reliability | Pilot completed; agreement below proposed Phase 1 thresholds |
| Gold development/test set | Not available |
| Calibration and threshold selection | Not completed |
| Auto-routing performance target | Not measured |
| Multi-label experiment | Not completed; schema support currently disabled |
| Three-seed final comparison | Not completed |

**Overall conclusion:** SupportIQ has a working experimental pipeline and documented exploratory experiments. It has not yet met the original model-performance, gold-evaluation, Critical-urgency, confidence-calibration, or auto-routing targets. Continue to describe it as an experimental portfolio prototype with mandatory human review.
