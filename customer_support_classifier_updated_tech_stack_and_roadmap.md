# Customer Support Ticket Intent Classifier

## Updated Technology Stack, Data Readiness, and Roadmap

**Project status:** Data preparation and annotation-pipeline validation\
**Last reviewed:** 3 December 2026

------------------------------------------------------------------------

## 1. Project objective

Build a customer-support NLP system that:

1.  Predicts one primary ticket intent: `billing`, `technical`,
    `complaint`, or `general`.
2.  Estimates urgency: `low`, `medium`, `high`, or `critical`.
3.  Recommends a department or queue based on the predictions.
4.  Sends uncertain, incomplete, or language-ambiguous tickets to human
    review.

The first reliable release should prioritize a well-evaluated
**single-label intent classifier**. Multi-label intent prediction can be
added as a separate experiment if the data demonstrates that tickets
commonly require multiple simultaneous intents.

------------------------------------------------------------------------

## 2. Technology stack

The table distinguishes verified project usage from planned or
recommended components. A component listed as planned is not assumed to
be installed or implemented.

### 2.1 Current / verified in use

  --------------------------------------------------------------------------------
  Area                    Technology                       Current role / status
  ----------------------- -------------------------------- -----------------------
  Language                Python 3.11.9                    Local project
                                                           environment

  Environment             `.venv`                          Project virtual
                                                           environment

  Development             VS Code, PowerShell              Local development
                                                           workflow

  Data                    CSV, JSONL                       Annotation source,
                                                           model-review
                                                           predictions, failure
                                                           history and reports

  Data processing         pandas / Python CSV utilities    Dataset inspection and
                                                           processing; confirm
                                                           exact dependency use in
                                                           the current environment

  Automated review        Ollama, `qwen2.5:3b`             Local model suggestions
                                                           for human annotation
                                                           review; **not** the
                                                           final classifier

  Annotation pipeline     `src/data/automated_review.py`   Sampling, model
                          and related data modules         suggestions,
                                                           validation,
                                                           checkpointing and
                                                           review routing

  Configuration           `configs/labels.yaml`            Canonical intent,
                                                           urgency and
                                                           annotation-status
                                                           vocabulary

  Testing                 pytest                           Unit and project tests

  Version control         Git / GitHub                     Source control

  Quality checks          `py_compile`, pytest,            Syntax, tests and
                          `pip check`                      dependency consistency
  --------------------------------------------------------------------------------

### 2.2 Planned core modeling stack

  ---------------------------------------------------------------------------
  Area                    Recommended technology      Intended use
  ----------------------- --------------------------- -----------------------
  Data exploration        Jupyter                     Exploratory analysis
                                                      and error analysis
                                                      only; production logic
                                                      belongs in `.py`
                                                      modules

  Data processing         pandas, NumPy               Cleaning,
                                                      transformations and
                                                      dataset statistics

  Dataset loading         Hugging Face `datasets`     Loading supported
                                                      public datasets and
                                                      reproducible dataset
                                                      preparation

  Text processing         Python `re`, BeautifulSoup, Conservative
                          `emoji`, `langdetect` or a  normalization, HTML
                          language-identification     handling and language
                          alternative                 checks

  Classical baseline      scikit-learn TF-IDF +       Mandatory baseline
                          Logistic Regression;        before transformer
                          optionally Linear SVM       fine-tuning

  Deep learning           PyTorch                     Model training and
                                                      inference

  Transformer             Hugging Face Transformers,  Initial transformer
                          `distilbert-base-uncased`   baseline for
                                                      English-language
                                                      tickets

  Training utilities      Hugging Face Trainer or a   Training and GPU
                          controlled custom loop;     utilization
                          Accelerate if needed        

  Imbalance handling      scikit-learn                Primary approach for
                          `compute_class_weight`,     class imbalance
                          weighted cross-entropy      

  Evaluation              scikit-learn, matplotlib /  Macro-F1, per-class
                          seaborn / Plotly            metrics, confusion
                                                      matrices and error
                                                      analysis

  Experiment tracking     MLflow or Weights & Biases  Track dataset versions,
                                                      configurations, metrics
                                                      and model artifacts

  API                     FastAPI, Uvicorn, Pydantic  `/predict` and
                                                      `/predict_batch`
                                                      endpoints

  Demo UI                 Streamlit or Gradio         Human-friendly model
                                                      demonstration

  Packaging               Docker                      Reproducible deployment

  Optimization            ONNX, Optimum, ONNX Runtime Optional CPU inference
                                                      optimization after
                                                      model quality is
                                                      established

  Code quality            Ruff, pytest                Linting and automated
                                                      tests

  Documentation           Markdown, architecture      Reproducibility and
                          diagram, model card         portfolio documentation
  ---------------------------------------------------------------------------

### 2.3 Training hardware

-   **Local development:** use the existing machine for data
    preparation, tests, classical baselines and small experiments.
-   **Local GPU:** NVIDIA GTX 1650 with 4 GB VRAM is constrained for
    transformer fine-tuning. Use small batches, gradient accumulation,
    mixed precision only where supported, and monitor memory.
-   **Training option:** Google Colab or Kaggle with a free T4-class GPU
    when available. Availability and quotas are not guaranteed.
-   **Initial transformer:** DistilBERT is a sensible starting point; a
    larger model is not required for the first experiment.

------------------------------------------------------------------------

## 3. Data sources and current readiness

The project must keep source provenance and label availability explicit.
The four target intent labels are not native, consistent labels across
all candidate datasets. A source-specific mapping and human-review
process is required.

  ------------------------------------------------------------------------------------
  Dataset            Intended contribution        Label availability Current status
                                                  / limitation       
  ------------------ ---------------------------- ------------------ -----------------
  Customer Support   Realistic conversational     Requires           **Pilot
  on Twitter (TWCS)  support messages             project-specific   annotation work
                                                  intent and urgency exists**
                                                  annotation;        
                                                  individual         
                                                  messages may lack  
                                                  conversation       
                                                  context            

  Banking77          Strong intent-classification 77 banking         Candidate source;
                     source for banking queries   intents; map       integration must
                                                  conservatively to  be verified
                                                  the four project   
                                                  intents; not a     
                                                  general-purpose    
                                                  support dataset    

  Bitext Customer    Additional                   Source taxonomy    Planned
  Support dataset    synthetic/customer-service   differs from       
                     examples                     project taxonomy;  
                                                  inspect its actual 
                                                  fields and labels  
                                                  before mapping     

  CFPB Consumer      Real consumer-finance        Domain-specific;   Planned
  Complaint Database complaints and narratives    complaint          
                                                  product/issue      
                                                  categories do not  
                                                  directly equal the 
                                                  four project       
                                                  intents; narrative 
                                                  and                
                                                  company/product    
                                                  fields need review 

  Other Kaggle       Potential domain diversity   Dataset quality,   Evaluate
  customer-support                                licensing,         individually
  datasets                                        duplicates, label  before inclusion
                                                  definitions and    
                                                  leakage risks vary 
  ------------------------------------------------------------------------------------

### 3.1 Verified TWCS pilot facts

The current TWCS merged annotation source is:

`data/interim/twcs_merged_annotations_v1.csv`

Recorded source SHA-256:

`0fb1a6bd3f7b5f9c65a3c0ab3cf8b02c09f8320ccfecafc8f94e54e39879fda7`

Source annotation-status counts:

  Annotation status                   Rows
  ------------------------------ ---------
  `annotator_1_complete`               101
  `double_annotated_agreement`          16
  `needs_adjudication`                  19
  `review_required`                     64
  **Total**                        **200**

These 200 rows are a pilot, not yet a finalized training dataset.
Existing human annotations, model suggestions, and final adjudicated
labels must remain separate.

### 3.2 Automated-review pilot v19

Output directory:

`data/interim/automated_review_random_sample_v19/`

-   Sample target: 20 records --- 10 `single_annotator`, 10
    `context_review`.
-   Processed: 20/20; no pending tickets or unresolved failures.
-   Model: `qwen2.5:3b` through local Ollama.
-   Prompt version: `automated-review-v1.6`.
-   Completed predictions: 10; `needs_context`: 10.
-   Routing: 3 candidate model/human agreements (not gold), 7 label
    disagreements, 10 context-required.
-   Completed predictions: 8 exact evidence matches and 2 uniquely
    normalized matches; all 10 completed records had valid canonical
    evidence.
-   Evaluation against annotator 1 as a **proxy reference**, not gold:
    -   Intent agreement: 50% (5/10)
    -   Urgency agreement: 60% (6/10)
    -   Joint agreement: 30% (3/10)
-   The source CSV was unchanged. No gold labels were written.

**Interpretation:** This is a small exploratory pilot, not a reliable
estimate of model performance. The 10 context-review records correctly
remain unclassified where the isolated message does not provide enough
context. Human review is still required.

------------------------------------------------------------------------

## 4. Canonical data contract

Every source should be transformed into a common schema while retaining
its original fields and provenance.

Recommended normalized record:

  -----------------------------------------------------------------------
  Field                               Purpose
  ----------------------------------- -----------------------------------
  `ticket_id`                         Stable unique identifier within the
                                      project

  `source_dataset`                    Dataset name

  `source_record_id`                  Original source identifier

  `text`                              Customer message or selected
                                      conversation text

  `language`                          Detected or source-provided
                                      language

  `intent`                            One of the four canonical intents,
                                      or null pending review

  `urgency`                           `low`, `medium`, `high`,
                                      `critical`, or null pending review

  `label_status`                      Provenance-aware status such as
                                      `source_label_mapped`,
                                      `human_annotated`, `adjudicated`,
                                      `needs_context`, or `unlabelled`

  `intent_mapping_rule`               Mapping rule/version used, if
                                      applicable

  `urgency_source`                    Human, source-provided,
                                      rule-derived, or model-suggested

  `split`                             Train, validation or test; assigned
                                      by group/source-aware splitting

  `is_gold_label`                     True only for explicitly approved
                                      final human labels

  `conversation_id`                   Grouping key when available, to
                                      prevent conversation leakage
  -----------------------------------------------------------------------

Do not convert a model suggestion into a training label automatically.
Do not infer urgency from negative sentiment alone.

------------------------------------------------------------------------

## 5. Text preparation principles

-   Preserve punctuation, casing, negation, emojis and meaningful
    wording where possible.
-   Remove or mask sensitive personal information consistently, while
    retaining an auditable transformation record.
-   Handle HTML and obvious boilerplate conservatively.
-   Do not remove URLs or identifiers blindly if they carry useful
    evidence; retain safe placeholders where appropriate.
-   Detect language and route unsupported or uncertain languages for
    review.
-   Keep the original text immutable and write normalized text to a
    separate field or artifact.
-   Split by conversation/customer grouping where possible before
    fitting vectorizers or training models.

------------------------------------------------------------------------

## 6. Modeling plan

### Phase A --- Dataset readiness

1.  Inventory all source files and schemas.
2.  Confirm licensing and permitted use for every dataset.
3.  Inspect source labels and class distributions.
4.  Implement source-specific mappings into the four-intent taxonomy.
5.  Mark ambiguous mappings for human review rather than forcing a
    label.
6.  Deduplicate and check cross-source overlap.
7.  Finalize human-reviewed labels and urgency-label provenance.
8.  Create leakage-resistant train/validation/test splits.

### Phase B --- Baseline

1.  Train TF-IDF + Logistic Regression.
2.  Report macro-F1, per-class precision/recall/F1 and confusion matrix.
3.  Inspect class imbalance and errors.
4.  Save the fitted vectorizer, model, label mapping version and
    evaluation report.

### Phase C --- Transformer

1.  Fine-tune DistilBERT for single-label intent classification.
2.  Use weighted cross-entropy if training data imbalance justifies it.
3.  Compare with the classical baseline on the same fixed split.
4.  Run manual error analysis on representative false positives and
    false negatives.
5.  Do not proceed based on accuracy alone.

### Phase D --- Urgency

Urgency is a separate prediction task and requires defensible labels.

-   First determine how many reviewed records have reliable urgency
    labels.
-   Establish a transparent rule-based baseline only as an experiment.
-   If sufficient human-labeled urgency data exists, train a second
    classifier head or a separate classifier.
-   Evaluate urgency separately; do not treat sentiment as urgency.

### Phase E --- Confidence and human review

-   Record class probabilities and predicted confidence.
-   Tune the review threshold on validation data, not the test set.
-   Evaluate calibration (for example, temperature scaling) before
    interpreting probabilities as confidence.
-   Report coverage versus accuracy and the fraction sent to human
    review.
-   Low confidence, missing context and language uncertainty should
    trigger review.

### Phase F --- Serving and packaging

Only after the model and evaluation are stable:

1.  FastAPI prediction endpoints.
2.  Batch CSV prediction.
3.  Streamlit or Gradio demo.
4.  Docker packaging.
5.  Optional ONNX optimization.
6.  Deployment and demo documentation.

------------------------------------------------------------------------

## 7. Evaluation and quality gates

Required metrics:

-   Macro-F1 as the primary intent metric.
-   Per-class precision, recall and F1.
-   Confusion matrix.
-   Class support and class distribution.
-   Urgency metrics reported separately.
-   Calibration and coverage-versus-accuracy for the human-review gate.
-   Error analysis with manually inspected examples.

Required tests:

-   Text normalization and privacy transformations.
-   Source-specific label mapping, including unmapped and ambiguous
    labels.
-   Duplicate and leakage checks.
-   Dataset schema and label validation.
-   Train/validation/test split integrity.
-   Prediction and API contracts.
-   Reproducible configuration and artifact metadata.

Do not claim performance from the current 10-record exploratory
evaluation.

------------------------------------------------------------------------

## 8. What is complete, in progress and remaining

### Complete

-   Local Python project and virtual environment are in use.
-   Annotation and automated-review pipeline is operational.
-   Canonical intent/urgency/status vocabulary exists in
    `configs/labels.yaml`.
-   Automated-review evidence validation was improved in prompt version
    v1.6.
-   Pilot v19 completed 20/20 records without unresolved processing
    failures.
-   Evidence audit fields were checked for completed records.
-   Existing automated-review tests: 21 passed.
-   Full project tests: 56 passed.
-   Source CSV remained unchanged and no gold labels were written during
    the v19 pilot.

### In progress

-   Human review and adjudication of TWCS pilot records.
-   Deciding which context-review examples are genuinely out of scope,
    need context, or can be labeled after reviewing conversation
    context.
-   Source-by-source data inventory and taxonomy harmonization.
-   Establishing a sufficiently reliable gold-label set.

### Not yet complete / do not assume implemented

-   Final adjudicated training dataset.
-   Complete source-specific mapping for Banking77, Bitext, CFPB and any
    additional Kaggle datasets.
-   Leakage-resistant train/validation/test split.
-   TF-IDF baseline.
-   DistilBERT training and evaluation.
-   Reliable urgency model.
-   Calibrated confidence and human-review threshold.
-   Experiment tracking, API, UI, Docker and deployment.

------------------------------------------------------------------------

## 9. Immediate next task

**Start with a read-only data inventory and source-label audit. Do not
train a model yet.**

For each dataset currently present in the repository, record:

1.  File path and size.
2.  Dataset/source name and license reference.
3.  Columns and row count.
4.  Candidate text and label columns.
5.  Distinct source-label values and their frequencies.
6.  Missing values, duplicate IDs and duplicate text.
7.  Whether intent and urgency labels are human, source-provided,
    mapped, rule-derived or model-suggested.

Then create a version-controlled mapping specification, for example:

-   `configs/source_label_mapping.yaml`
-   `src/data/label_mapping.py`
-   `tests/test_label_mapping.py`

The mapping must fail safely on unknown labels and send ambiguous cases
to review. It must never silently map every source category to one of
the four target labels.

**Next milestone:** a validated, provenance-preserving harmonized
dataset with a clear count of usable intent labels and usable urgency
labels. Only then begin the TF-IDF baseline.
