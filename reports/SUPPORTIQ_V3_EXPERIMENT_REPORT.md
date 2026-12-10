# SupportIQ V3 — Experiment and Reproducibility Report

**Report status:** Experimental run record; not a production validation report
**Prepared:** 10 December 2026
**Model artifact directory:** `experiments/multitask_distilbert_v3/`
**Dataset build:** `experimental_multitask_distilbert_v3_twcs_boundary_screened_weak_labels`

> **Interpretation warning:** This report documents the current V3 checkpoint. Training used provisional Banking77 mappings and AI-assisted TWCS candidates whose human approval was pending. The TWCS validation subset contains only 28 first-pass annotated examples. Results are exploratory diagnostics, not gold-standard benchmark results or evidence of production readiness.

## 1. Executive summary

SupportIQ V3 is a shared-encoder, multi-task DistilBERT experiment with separate four-class intent and four-class urgency heads. It used 6,755 training rows and 1,698 validation rows. Training consisted of 6,676 provisionally mapped Banking77 examples and 79 AI-assisted TWCS weak-label candidates. Validation contained 1,670 Banking77 candidate examples and 28 first-pass annotated TWCS examples.

The selected checkpoint was from epoch 3. Its recorded combined-validation checkpoint-selection score was **0.646195** (the mean of the supported-class macro-F1 values for the two tasks). This is a model-selection score, not a test score.

On the 28-example TWCS validation subset, recorded intent accuracy was **0.61** and macro-F1 was **0.48**. Urgency accuracy was **0.607** and macro-F1 across classes represented in validation was **0.393**. High-urgency recall was **0.00** on four examples. Critical urgency had no training or validation examples and was masked during inference.

## 2. Architecture and implementation

- Base encoder: `distilbert-base-uncased`.
- Shared representation: first-token encoder representation.
- Dropout: `0.2` before the task heads.
- Intent head: linear layer with four logits (`billing`, `technical`, `complaint`, `general`).
- Urgency head: linear layer with four logits (`low`, `medium`, `high`, `critical`).
- Task type: two single-label multi-class tasks trained jointly; not a multi-label intent classifier.
- Loss: cross-entropy independently calculated for each head.
- Missing targets: `-100` labels are masked from that head's loss. Banking77 rows therefore train the intent head without fabricated urgency labels.
- Class weighting: square-root inverse-frequency weights calculated from the training partition.
- Inference safety: critical urgency is masked because it is absent from training; all predictions are marked for human review; confidence scores are uncalibrated.

Relevant implementation paths:

- `src/models/multitask_distilbert.py`
- `src/models/train_multitask_distilbert.py`
- `src/data/build_multitask_dataset.py`
- `src/serving/model_service.py`

## 3. Dataset lineage and composition

### 3.1 Dataset manifest

The local V3 manifest is `data/processed/multitask_distilbert_v3/manifest.json`. Its SHA-256 matched the `dataset_manifest_sha256` value recorded in `training_summary.json`.

| Item | Value |
|---|---|
| Dataset manifest SHA-256 | `256a9de0f72d13f0ef488445a2e36720e2115bb53f8a1e0dd7300210f148d39b` |
| Dataset construction seed | `42` |
| Train rows | `6,755` |
| Validation rows | `1,698` |
| Train/validation text-hash overlaps | `0` |
| Official Banking77 test split loaded | `False` |

The seed above is the **dataset construction seed**. The trainer's actual random seed was not recorded in `training_summary.json`; it is not asserted here.

### 3.2 Training sources

| Source | Rows | Provenance | Target use |
|---|---:|---|---|
| Banking77 candidate train partition | 6,676 | Provisional coarse mapping `1.0.6-candidate` | Intent only; no urgency labels or complaint class |
| TWCS V3 candidate pool | 79 | AI-assisted boundary-screened weak-label candidates; human approval pending for every row | Intent and available weak urgency labels |
| **Total** | **6,755** | **Experimental mixed-provenance data** | **Not human-adjudicated gold data** |

The TWCS V3 pool was formed from 97 candidates. The boundary audit held 18 and retained 79. All 79 retained candidates had human approval status `pending`; the audit was not human adjudication. Retained intent counts were 29 technical, 28 complaint, 13 general, and 9 billing. Of the 79 rows, 77 had weak urgency targets (21 low, 52 medium, 4 high); two urgency targets were masked. There were no critical examples.

The V3 builder omitted 30 original V1 TWCS training rows: 18 held after the boundary audit and 12 not present in the original 97-row candidate pool.

### 3.3 Training label counts

| Intent | Training rows |
|---|---:|
| Billing | 3,297 |
| Technical | 354 |
| Complaint | 28 |
| General | 3,076 |
| **Total** | **6,755** |

| Urgency | Training rows with observed label |
|---|---:|
| Low | 21 |
| Medium | 52 |
| High | 4 |
| Critical | 0 |
| **Observed urgency targets** | **77** |

Banking77 supplies neither the project's complaint class nor urgency labels. Complaint and urgency supervision therefore depends on the small TWCS candidate pool.

### 3.4 Validation composition

| Source | Rows | Label status |
|---|---:|---|
| Banking77 candidate validation partition | 1,670 | Provisional coarse mapping |
| TWCS group-held-out validation subset | 28 | First-pass pilot annotations; not adjudicated gold |
| **Total** | **1,698** | **Mixed provenance** |

The V3 manifest states that validation was copied byte-for-byte from V1, its SHA-256 matched V1, and no V3 AI revision candidates were applied to validation. The TWCS subset is therefore the 28 first-pass annotated examples, not a human-adjudicated test set.

### 3.5 Dataset file checksums

| File | SHA-256 |
|---|---|
| V3 `train.csv` | `28380e80c44ec01311328d2468f1519855bc7bdf93f9808f191e565a89778b80` |
| V3 `validation.csv` | `e27b60ef33f039baae70e8b9061107de13080bf338e60890336c9badba9a7468` |
| TWCS V3 candidate pool | `d61338a9e51778992171ec017ab97bf997071f77b7da1856dd1e9b323beb97c6` |
| V3 manifest | `256a9de0f72d13f0ef488445a2e36720e2115bb53f8a1e0dd7300210f148d39b` |

These hashes identify local experiment inputs. Ticket text and annotation rows are not reproduced in this report.

## 4. Training configuration and run record

Values below were read from the local V3 `training_summary.json`.

| Setting | Recorded value |
|---|---|
| Base model | `distilbert-base-uncased` |
| Epochs requested / recorded | `3 / 3` |
| Batch size | `2` |
| Maximum sequence length | `128` |
| Optimizer | AdamW |
| Learning rate | `2e-5` |
| Gradient accumulation | `8` steps |
| Device | `cuda` |
| Selected epoch | `3` |
| Best checkpoint selection score | `0.6461950316153422` |
| Training rows | `6,755` |
| Validation rows | `1,698` |
| Missing urgency classes in training | `critical` |
| Experimental-only flag | `True` |

### 4.1 Epoch history

| Epoch | Mean training loss | Combined-validation selection score |
|---:|---:|---:|
| 1 | 0.3076223826 | 0.5056526716 |
| 2 | 0.1024634061 | 0.5466480738 |
| 3 | 0.0503955148 | 0.6461950316 |

The selection score is calculated by the training script from the two task macro-F1 values on the **combined validation partition**. It selected the checkpoint; it must not be represented as test accuracy or as an independent gold metric.

### 4.2 Seed and code-version limitations

- The V3 dataset manifest records dataset construction seed `42`.
- The training summary does not contain the trainer seed. Although the training implementation has a default seed, the invoked value cannot be verified from the saved summary.
- The latest Git commits affecting relevant source files at the time of provenance inspection were:
  - Training script: `8995fad12dc32f0973b55ed77aa7717115891c70`
  - Model implementation: `917237daf9d45fdd7efda06e7d0da038f84d99a9`
  - Dataset builder: `0cc64c924dabd0862a2388e13d80f45d8c259e1f`
- The local `training_summary.json` last-write timestamp was reported as 9 December 2026, 15:31:20. The above source-file commits have later recorded commit timestamps that day. Available evidence does not bind the run to an exact source commit or prove those committed revisions were the exact files used for training.

For future runs, persist the full command/configuration, actual trainer seed, Git commit SHA, dependency versions, dataset manifest hash, and environment details in the training summary at run start.

## 5. V3 evaluation results

### 5.1 TWCS-specific validation results

These metrics describe only 28 first-pass annotated TWCS validation tickets. They are not gold-standard metrics.

| Task | Support | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Intent | 28 | 0.61 | 0.48 |
| Urgency (classes with validation support) | 28 | 0.607 | 0.393 |

**Intent per-class metrics**

| Intent | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Billing | 0.00 | 0.00 | 0.00 | 3 |
| Technical | 0.50 | 0.83 | 0.62 | 6 |
| Complaint | 0.67 | 0.80 | 0.73 | 10 |
| General | 0.80 | 0.44 | 0.57 | 9 |

**Urgency per-class metrics**

| Urgency | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Low | 0.75 | 0.33 | 0.46 | 9 |
| Medium | 0.58 | 0.93 | 0.72 | 15 |
| High | 0.00 | 0.00 | 0.00 | 4 |
| Critical | Not measurable | Not measurable | Not measurable | 0 |

### 5.2 Confusion matrices

Rows are reference labels; columns are predicted labels.

Intent order: `billing`, `technical`, `complaint`, `general`.

```text
             predicted
             billing  technical  complaint  general
true billing      0       1          2         0
true technical    0       5          1         0
true complaint    0       1          8         1
true general      1       3          1         4
```

Urgency order: `low`, `medium`, `high`, `critical`.

```text
             predicted
             low  medium  high  critical
true low       3     6      0      0
true medium    1    14      0      0
true high      0     4      0      0
true critical  0     0      0      0
```

### 5.3 Interpretation

- Billing received zero correct predictions among only three TWCS validation examples. The sample is too small for a stable estimate, but this is an investigation priority.
- High urgency recall was zero among four examples. The current checkpoint has not demonstrated reliable high-urgency detection.
- Critical urgency had zero training and validation examples. It is not learned or evaluated and is masked from inference.
- The TWCS validation sample is only 28 examples and is first-pass annotated, not adjudicated gold.
- The checkpoint-selection score uses the combined validation partition and is not equivalent to the TWCS-specific scores above.
- Separate Banking77 TF-IDF baseline metrics must not be conflated with these V3 DistilBERT results.

## 6. Annotation-quality context

The 200-record TWCS annotation pilot had 137 first-pass completed records and 63 records marked `needs_context`. In the 50-ticket annotator overlap, 35 pairs had valid labels for both targets.

| Agreement measure | Result |
|---|---:|
| Intent raw agreement | `0.6857` |
| Intent Cohen's kappa | `0.5322` |
| Urgency raw agreement | `0.5143` |
| Urgency quadratic-weighted kappa | `0.3275` |

These are early, small-sample agreement diagnostics, not stable population estimates. A same-annotator blind relabel measures intra-annotator agreement only; it does not substitute for independent annotation or adjudication. The annotation/finalization workflow also needs a distinct adjudicated scope outcome for out-of-scope examples rather than forcing every example into one of the four intents.

## 7. Artifact inventory and checkpoint checksum

The local V3 output directory contained:

- `encoder/`
- `multitask_model.pt` (265,510,943 bytes)
- `labels.json`
- `training_summary.json`
- Tokenizer files: `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json`, `vocab.txt`

The reported SHA-256 for `multitask_model.pt` is:

`A58C47A248BD8DC8C8C50F85A9319C1D3AED33E3B4ED31C6BE5262E3C4E0C9D0`

This checksum identifies the local `multitask_model.pt` file only. It does not hash the full model directory or prove that a separately stored remote artifact is byte-for-byte identical.

The weights are held in the private Hugging Face model repository. Do not add the 265 MB checkpoint or private model files to the public Git repository. Raw ticket data, annotation exports, tokens, and secrets must also remain out of Git.

## 8. Current serving and release status

The deployed demo architecture is:

`React + Vite dashboard (Vercel) → Gradio client → Hugging Face Space → private Hugging Face model repository`

The repository also contains a local FastAPI serving implementation, but the currently deployed dashboard calls the Gradio Space. The public demo endpoint is not an authenticated, multi-tenant production service. Use synthetic or non-sensitive sample text only. The service marks every prediction for human review and returns uncalibrated softmax scores.

## 9. Data rights and release constraints

The project data card records Banking77 as CC BY 4.0 and TWCS as CC BY-NC-SA 4.0. The TWCS Kaggle listing also requests that users contact the creator about full-dataset or commercial applications. This report does not determine the legal status of model weights or services derived from the data. Do not assume commercial-use clearance. Obtain written permissions where needed and qualified legal review before commercial distribution or customer use.

## 10. Reproducibility gaps and next actions

1. Add a training-run metadata block to future summaries containing the actual Git commit SHA, exact command/arguments, trainer seed, Python/PyTorch/Transformers versions, CUDA details, and dependency lock information.
2. Preserve a sanitized copy of the exact V3 manifest and training summary alongside this report. Confirm those metadata files contain no ticket text or personal data before committing.
3. Keep exact local dataset CSVs and annotation files private unless redistribution rights and privacy status are reviewed.
4. Create a sufficiently large independently reviewed, adjudicated gold dataset with all four intents, all urgency levels including critical, and separately represented out-of-scope/context-dependent cases.
5. Freeze a group-aware, leakage-audited test set that is not used for checkpoint selection or tuning.
6. Re-evaluate with class-wise metrics, confidence intervals, calibration, coverage-versus-risk, and source-specific error analysis.
7. Improve high- and critical-urgency coverage and recall before any urgency-based workflow automation.
8. Review data rights, privacy, retention, API authentication, rate limiting, tenant separation, abuse controls, and human-review operations before commercial or production use.

**Conclusion:** V3 is a functioning experimental checkpoint with identifiable dataset lineage and a locally recorded model checksum. It is not a gold-validated or production-ready classifier. Current evidence supports further research and a human-reviewed demonstration only.
