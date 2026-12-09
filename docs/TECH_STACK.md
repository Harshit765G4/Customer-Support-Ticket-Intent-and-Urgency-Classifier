# Customer Support Ticket Intent Classifier — Technology Stack

**Project status date:** 3 December 2026  
**Purpose:** Record the stack actually in use, the planned model-training stack, recommended additions, and decisions that prevent premature or unsafe implementation.

---

## 1. Project objective

Build a customer-support ticket classifier that predicts two related but distinct targets:

1. **Primary intent:** `billing`, `technical`, `complaint`, or `general`.
2. **Urgency:** `low`, `medium`, `high`, or `critical`.

A separate routing layer maps the predictions to a support department or review queue. Low-confidence, ambiguous, unsupported-language, or context-dependent records should be routed for human review rather than forced into a label.

The intended production model is a **multi-task, multi-class classifier** with a shared text encoder and two classification heads. It is not a multi-label model in the current specification.

## 2. Current project status — what is genuinely implemented

| Area | Current state | Notes |
|---|---|---|
| Language/runtime | **In use** | Local Windows environment, Python 3.11.9, project `.venv`. |
| Source code | **In use** | Python modules under `src/data/`; command-line workflows. |
| Annotation taxonomy | **In use** | `src/data/label_schema.py` and `configs/labels.yaml`; four intent and four urgency classes. |
| Current dataset | **In use** | TWCS-derived `data/interim/twcs_merged_annotations_v1.csv`, 200 rows. |
| Automated review | **In use** | Local Ollama API and `qwen2.5:3b`; generates unapproved suggestions, not gold labels. |
| Data/audit formats | **In use** | CSV source/annotation files, JSONL prediction and failure logs, JSON manifests and summaries. |
| Integrity | **In use** | SHA-256 source checks, checkpoint/resume, evidence alignment and audit fields. |
| Testing | **In use** | `pytest`; latest reported suite: 56 tests passed after the v1.6 work. Re-run before the next commit because subsequent edits may change this count. |
| Git | **In use** | Git/GitHub workflow. Last confirmed commit was `efe8854`; later v1.6 changes and pilot work need a fresh `git status` check. |
| Final classifier | **Not trained yet** | DistilBERT fine-tuning has not started. Ollama is the annotation assistant, not the final classifier. |
| Baseline models | **Exploratory baseline implemented** | TF-IDF + Logistic Regression and Linear SVM trained on the candidate-only Banking77 split; results are not gold or final metrics. |
| Experiment tracking | **Not yet implemented** | MLflow is recommended as the first choice. |
| Prediction prototype | **Implemented** | TF-IDF intent prediction, linguistic urgency heuristic, department mapping and review flags via `src/serving/`. |
| API / UI / deployment | **Not yet implemented** | FastAPI, Streamlit/Gradio, Docker and ONNX are later stages. |

### Latest annotation pilot

The v1.6 pilot is recorded in:

`data/interim/automated_review_random_sample_v19/`

- 20/20 records processed: 10 single-annotator and 10 context-review.
- 10 predictions returned `completed`; 10 returned `needs_context`.
- 0 unresolved failures.
- 8 completed predictions used exact model evidence; 2 used `normalized_unique` source alignment.
- 0 invalid completed evidence records.
- All evidence audit fields were persisted.
- Summary reports `input_csv_unchanged: true` and `gold_labels_written: false`.
- Exploratory agreement against annotator 1: intent 50% (5/10), urgency 60% (6/10), joint 30% (3/10). These are not gold-standard model metrics.

Human review of the v19 outputs is still required. In particular, all ten sampled context-review records were routed to `context_required`; several need human assessment to distinguish genuine missing context from a visible complaint or an out-of-scope post.

## 3. Recommended technology stack

### 3.1 Language, environment and development

| Component | Recommended choice | Why / status |
|---|---|---|
| Language | Python 3.11.x | Continue using the already-tested Python 3.11.9 environment. Do not change Python versions mid-pipeline without rebuilding and testing the environment. |
| Environment | `venv` + pinned `requirements.txt` (or a lock file) | Already using `.venv`. Conda is optional, not required. |
| Exploration | JupyterLab / notebooks | Use for EDA and error analysis only. Keep production transformations and training logic in tested `.py` modules. |
| Editor/version control | VS Code, Git, GitHub | Continue existing workflow. Do not commit raw datasets, PII, credentials, model caches, or large run artifacts. |
| Configuration | YAML + validated Python config | Existing `labels.yaml` is the taxonomy source of truth. Add source/mapping configuration separately instead of duplicating labels in code. |

### 3.2 Data engineering and storage

| Component | Recommendation | Use |
|---|---|---|
| Tabular processing | pandas + NumPy | EDA, joins, deduplication, class counts, split construction. The current annotation scripts also use the standard-library `csv` module. |
| Dataset loading | Hugging Face `datasets` | Load Bitext and Banking77; record the dataset ID, revision, split and license. |
| Intermediate format | Parquet via `pyarrow` | Prefer Parquet for large normalized/intermediate tables; keep original source files immutable. |
| Metadata/audit | JSONL + JSON + SHA-256 | Continue the existing checkpoint and manifest pattern. |
| Dataset versioning | Source manifests + checksums first; DVC optional | Use a manifest for every source snapshot and mapping version. Add DVC only if the data/version workflow needs it. |
| PII handling | Existing source masks + explicit PII scan/redaction tests | Never assume all sources are already masked. Do not use raw customer text in public experiment trackers or demos. |

**Data rule:** Raw inputs are immutable. Normalization, mapping, review and split outputs go to separate versioned files/directories. Every row must retain source provenance.

### 3.3 Text preparation

Recommended libraries:

- `re` / `unicodedata` for conservative normalization.
- `BeautifulSoup4` only when an incoming source actually contains HTML.
- `langdetect` or a more robust language detector as a **screening/triage signal**, not an unquestioned label.
- `emoji` only if a transformation is explicitly justified and tested.
- Optional `ftfy` for encoding repair after detecting real encoding problems.

Do not strip punctuation, negation, casing cues, or stopwords indiscriminately. Preserve emojis and social-media cues in the canonical text unless experiments prove a transformation helps. Strip or mask only defined noise/PII, and preserve a raw-to-clean provenance trail.

**Language-model decision:** `distilbert-base-uncased` is an English uncased model. TWCS is mostly English but the current sample contains non-English text. For the first classifier, explicitly define an English-only training/evaluation scope and route unsupported/uncertain languages to review. If multilingual support is required, benchmark a multilingual encoder such as `distilbert-base-multilingual-cased` separately; it is larger (134M parameters according to its model card) and should not be silently treated as the same model. See the [English DistilBERT model card](https://huggingface.co/distilbert/distilbert-base-uncased) and [multilingual DistilBERT model card](https://huggingface.co/distilbert/distilbert-base-multilingual-cased).

### 3.4 Modeling and imbalance handling

| Stage | Technology / method | Decision |
|---|---|---|
| Mandatory baseline | TF-IDF word + character n-grams + Logistic Regression | Establish a transparent baseline for intent and, where labels exist, urgency. |
| Second baseline | LinearSVC | Compare with Logistic Regression; calibrate separately if probabilities are required. |
| Main encoder | PyTorch + Hugging Face Transformers | Planned DistilBERT fine-tuning. Use `AutoTokenizer` and a sequence-classification encoder. |
| Main architecture | Shared encoder + two classification heads | Intent head: 4 logits. Urgency head: 4 logits. |
| Loss | Cross-entropy per head, with a mask for missing labels | An example without a trusted urgency label must not contribute to the urgency loss. |
| Imbalance | `compute_class_weight` and weighted cross-entropy | Compute weights from the training partition only. Inspect class counts before choosing weights. |
| Optional sampling | Weighted sampler only after evaluating class-weighted loss | Avoid automatically combining several imbalance techniques. |
| Text augmentation | Optional, later experiment | Do not start with synthetic augmentation or back-translation; first establish clean labels and baselines. |
| SMOTE | **Do not use on raw text** | It does not create meaningful text examples. |

#### Multi-class vs multi-label — important correction

The current schema says one primary intent and one urgency per ticket. Therefore:

- **Intent:** 4-way softmax + `CrossEntropyLoss`.
- **Urgency:** 4-way softmax + `CrossEntropyLoss`.
- **Combined task:** multi-task learning (two supervised heads).

Do **not** use sigmoid + `BCEWithLogitsLoss` for the current primary-intent target. Add a multi-label intent head only if the annotation policy is changed to permit multiple simultaneous intents and the dataset is explicitly annotated that way. Do not infer a second label simply because a ticket mentions both a payment issue and dissatisfaction.

### 3.5 Urgency

The current project already has human urgency labels in part of the TWCS annotation sample. Use trustworthy human urgency labels to train the urgency head. External datasets without urgency labels must carry `urgency = null` and be masked out of that head's loss.

The current prototype includes `src/serving/urgency_rules.py` as an explainable **weak baseline**. VADER/TextBlob, keywords, ALL-CAPS ratios and punctuation counts are not ground truth for urgency. Anger/sentiment is not the same as customer impact or time sensitivity. The rule-based output must not overwrite source labels or generate pseudo-gold urgency labels; it remains explicitly uncalibrated.

### 3.6 Confidence and human-review gate

- Obtain softmax probabilities separately for intent and urgency.
- Tune thresholds on validation data only; do not hard-code `0.70` without evidence.
- Calibrate probabilities (e.g. temperature scaling) using a held-out calibration/validation set.
- Report coverage vs. error/accuracy and a calibration metric such as ECE or Brier score.
- Route low confidence, unsupported language, ambiguous labels and missing-context cases to human review.

### 3.7 Evaluation

Headline metric: **macro-F1**, reported separately for intent and urgency.

Also report:

- Per-class precision, recall and F1.
- Weighted-F1 and accuracy as secondary metrics.
- Confusion matrices.
- Joint exact-match rate across intent and urgency.
- Coverage and selective risk for the human-review gate.
- Calibration metrics.
- Metrics per source dataset and language.
- Error-analysis sample reviewed by a human (e.g. 50 errors if enough examples exist).

Do not report results on records that lack a trusted reference label. Never use annotator-1 proxy agreement as the final test score or call it gold accuracy.

### 3.8 Experiment tracking

**Recommended: MLflow locally.** Log run parameters, source/mapping versions, code commit, model checkpoint, class weights, metrics, confusion matrices and artifacts. Keep raw customer text and PII out of MLflow artifacts. W&B is an alternative, but a hosted service requires a separate privacy decision. [MLflow tracking documentation](https://mlflow.org/docs/latest/tracking/).

### 3.9 Serving and delivery — later phase

| Layer | Recommended technology | Priority |
|---|---|---|
| API | FastAPI + Pydantic + Uvicorn | After a validated model exists. |
| Endpoints | `/health`, `/predict`, `/predict_batch` | Include prediction, per-head confidence, language/review flag and department route. |
| Demo UI | Streamlit or Gradio | Choose one; Streamlit is a straightforward portfolio demo. |
| Optimization | Optimum + ONNX Runtime | Optional after PyTorch inference is correct and benchmarked. Do not optimize before the baseline/model comparison. |
| Packaging | Docker | After reproducible local API tests. |
| Hosting | Hugging Face Spaces / Render / Railway, subject to data policy | Deploy only with synthetic/demo data unless all data-use permissions are confirmed. |

Hugging Face documents the `Trainer` sequence-classification workflow and Optimum ONNX export. See [sequence classification](https://huggingface.co/docs/transformers/tasks/sequence_classification) and [Optimum ONNX](https://huggingface.co/docs/optimum-onnx/quickstart).

### 3.10 Quality and developer tooling

- `pytest` for unit/integration tests: cleaning, source adapters, label mapping, leakage checks, model outputs and API contracts.
- `ruff` for linting and formatting.
- Type hints and explicit schemas for canonical records/configuration.
- `pre-commit` optional for repeatable local checks.
- README with architecture diagram, data provenance/licensing notes, experiment table, limitations and a demo GIF only after the workflow is stable.

## 4. Training hardware plan

- **Local machine:** GTX 1650 with 4 GB VRAM, as identified by Ollama. Use it for data preparation, tests, small inference experiments and possibly small-batch smoke tests.
- **Training:** Colab/Kaggle T4 GPU is a reasonable target for DistilBERT fine-tuning, subject to current account quotas and availability. Keep the training code portable so it can also run locally on CPU for smoke tests.
- Use dynamic padding, modest batch sizes, gradient accumulation and mixed precision only when supported by the selected runtime.
- Save tokenizer, model weights, label maps, taxonomy version, source manifest and training config together.

## 5. Recommended repository layout

```text
customer-support-intent-classifier/
├── configs/
│   ├── labels.yaml
│   ├── data_sources.yaml              # next workstream
│   └── source_label_mapping.yaml      # next workstream
├── data/
│   ├── raw/                           # immutable, not committed
│   ├── interim/                       # normalized/reviewed snapshots
│   ├── processed/                     # approved train/val/test tables
│   └── README.md
├── notebooks/
│   ├── 01_source_audit.ipynb
│   ├── 02_label_distribution.ipynb
│   └── 03_error_analysis.ipynb
├── src/
│   ├── data/
│   │   ├── adapters/
│   │   ├── cleaning.py
│   │   ├── label_mapping.py
│   │   ├── splitting.py
│   │   └── validation.py
│   ├── models/
│   │   ├── baseline.py
│   │   ├── multitask_distilbert.py
│   │   └── calibration.py
│   ├── training/
│   │   ├── train_baseline.py
│   │   └── train_multitask.py
│   └── api/
│       └── main.py
├── tests/
├── artifacts/                         # model artifacts; not necessarily Git-tracked
├── requirements.txt
├── pyproject.toml
└── README.md
```

Do not create every folder immediately. Add components when the corresponding phase starts; keep the current working annotation modules stable.

## 6. Decisions to lock before model training

1. Freeze the exact definitions and annotation examples for all four intents and four urgency levels in `labels.yaml`.
2. Decide whether the first release is English-only. Given `distilbert-base-uncased`, English-only is the safer v1 scope; route Japanese/other unsupported languages to review.
3. Keep one primary intent per ticket. Multi-label support is a separate future scope.
4. Treat urgency as a separately supervised target. Missing urgency stays null; do not infer it from dataset source or sentiment.
5. Require provenance and a mapping status for every imported row.
6. Use group-aware splits so conversation/thread messages cannot leak across train/validation/test.
7. Keep the source dataset and final human-approved gold dataset separate from model-generated suggestions.
8. Check license/terms before sharing data or a derived dataset. Publishing source data is not required to publish the code and aggregate results.

## 7. Immediate next actions

1. Human-review the 20 v19 outputs; especially adjudicate the ten context-review records and verify the ten completed suggestions.
2. Freeze the primary-intent and urgency annotation guide.
3. Build the source registry and label-mapping layer described in `DATA_HARMONIZATION_AND_LABEL_MAPPING.md`.
4. Import only approved source data, normalize to the canonical schema and produce mapping-review queues.
5. Build the human-approved gold dataset and run leakage/class-balance checks.
6. Train TF-IDF baselines before DistilBERT.

**Do not start final DistilBERT training on the current 200-row working annotation file.** It is not yet a fully adjudicated gold dataset, and the external sources have different label coverage and source distributions.

---

## References

- [DistilBERT base uncased model card](https://huggingface.co/distilbert/distilbert-base-uncased)
- [DistilBERT multilingual cased model card](https://huggingface.co/distilbert/distilbert-base-multilingual-cased)
- [Hugging Face Transformers: sequence classification](https://huggingface.co/docs/transformers/tasks/sequence_classification)
- [Hugging Face Datasets: loading and streaming](https://huggingface.co/docs/datasets/loading)
- [scikit-learn `compute_class_weight`](https://scikit-learn.org/stable/modules/generated/sklearn.utils.class_weight.compute_class_weight.html)
- [scikit-learn F1 metrics](https://scikit-learn.org/stable/modules/model_evaluation.html#classification-metrics)
- [MLflow Tracking](https://mlflow.org/docs/latest/tracking/)
- [Hugging Face Optimum ONNX quickstart](https://huggingface.co/docs/optimum-onnx/quickstart)
