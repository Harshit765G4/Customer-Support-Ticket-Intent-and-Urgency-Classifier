# Phase 1 — Next execution steps

> **Superseding update (2026-12-12):** The shared-encoder DistilBERT V3 experiment and hosted human-review demo are complete. The active Phase 1 priorities are: (1) independent second review and adjudication, (2) a sufficiently broad adjudicated gold inventory including genuine high/critical cases, (3) frozen group-aware evaluation splits, and (4) calibration and coverage-versus-risk analysis. Schema 1.2.0 now captures secondary intents for a later, separately evaluated multi-label experiment; it does not change the deployed primary-intent model.

> **Multi-label implementation update (2026-12-12):** Annotation capture/merge, adjudication fields, validation, gold export, multi-label dataset generation, grouped train/validation/test split, TF-IDF one-vs-rest training, experimental inference, and frozen-test evaluation code are now present. This workstream is code-complete for an initial baseline, but data-completion and runtime verification are outstanding. See `docs/MULTILABEL_EXPERIMENT.md` for the runnable command sequence.

**State (2026-12-08):** Banking77 mapping `1.0.6-candidate` is present in this work copy. The global activation remains `not_approved_for_training`. The uploaded v4 masked export was re-mapped to v5, validated, split, and used for first exploratory TF-IDF baselines. The raw Banking77 dataset was not re-downloaded in this environment; the v5 audit records its v4 input hash and source revision. Re-run the export from the pinned source on the local machine for a fully reproducible source-to-export audit.

## Completed in this work session

- v1.0.6 candidate category counts: 64 provisional, 9 `needs_review`, 4 excluded.
- Re-mapped v4's 9,998 already-masked/deduplicated rows into v5: 8,346 candidate, 1,302 review, 350 excluded; zero training-eligible rows.
- Validated the v5 CSV and audit JSON: source mapping version, record IDs, source labels, PII-masked text hashes, status counts, blank canonical intent and urgency, false training eligibility, and train-only source provenance all passed.
- Created a fixed-seed 80/20 split stratified by the original 64 source labels: 6,676 train / 1,670 validation.
- Trained TF-IDF + Logistic Regression and TF-IDF + Linear SVM on the experimental candidate field only. Validation macro-F1: 0.9610 and 0.9690 respectively. These remain exploratory, three-class in-domain results.
- The official Banking77 test split was not loaded. No gold or out-of-domain evaluation has been performed.

## 1. Confirm the code and mapping

From the repository root in PowerShell:

```powershell
python -m pytest -q
python -m py_compile src/data/prepare_banking77.py src/data/validate_banking77_export.py src/data/split_banking77_experimental.py src/models/train_tfidf_baselines.py
```

The updated work copy passed 107 tests on 2026-12-08. Re-run the suite locally after copying the updated files.

## 2. Reproduce the Banking77 candidate export locally (dry-run, then apply)

A derived v5 export is attached separately. To recreate the export directly from the pinned source and obtain the source-loader audit, use the default output path `data/interim/banking77_train_mapping_audit_v5.csv`. The official upstream test split is not requested. First run without `--apply`:

```powershell
python -m src.data.prepare_banking77 --include-experimental-candidate-labels
```

Inspect the summary and confirm the source revision and mapping version. Then write the export:

```powershell
python -m src.data.prepare_banking77 --include-experimental-candidate-labels --apply
```

The flag populates only the separate `intent_experimental_candidate` field for `candidate_provisional` rows. It does not populate `intent`, approve the map, or set `training_eligible=true`. Keep raw and interim data out of Git.

## 3. Validate the local export

```powershell
python -m src.data.validate_banking77_export data/interim/banking77_train_mapping_audit_v5.csv
```

The validator checks the active mapping version, row count against the audit JSON, source label coverage, mapping status, candidate intent, source revision, PII-masked text hashes, duplicate IDs/hashes, blank canonical intent/urgency, false training eligibility, and the fact that the upstream test split was not loaded. Do not continue if validation fails.

Expected source-category mapping counts are **64 provisional, 9 needs-review, and 4 excluded** (77 source categories total). Row-level counts will vary by the number of examples in each source category and must be read from the generated audit JSON.

## 4. Recreate the train/validation split for exploratory baselines

```powershell
python -m src.data.split_banking77_experimental data/interim/banking77_train_mapping_audit_v5.csv --out-dir data/processed/banking77_experimental_split_v1 --validation-size 0.2 --seed 42
```

The splitter uses only rows with an explicit experimental candidate label and stratifies by the original Banking77 source label. It writes `train.csv`, `validation.csv`, and a hash-bearing `manifest.json`. The output directory is write-once. No test split is created or opened.

## 5. Recreate exploratory TF-IDF baselines

```powershell
python -m src.models.train_tfidf_baselines --split-dir data/processed/banking77_experimental_split_v1 --out-dir experiments/banking77_tfidf_baseline_v1
```

This fits TF-IDF + Logistic Regression and TF-IDF + Linear SVM. Vectorizer fitting occurs on train only. The script evaluates on validation only and writes per-class metrics, macro-F1, confusion matrices, model artifacts and run metadata. Results are exploratory because the candidate mappings are not approved labels. Banking77 has no `complaint` class, so the first source-only baseline has at most three target intents.

## 6. TWCS pilot readiness gate (deferred; required before gold evaluation)

The existing TWCS pilot is not yet gold-ready:

- Annotator 1: 137 completed, 63 `needs_context` out of 200.
- Completed intent counts: billing 13, general 45, technical 31, complaint 48.
- Completed urgency counts: low 51, medium 69, high 17, critical 0.
- 35 valid independently double-labelled pairs: intent Cohen's kappa 0.532; urgency quadratic-weighted kappa 0.327.
- The adjudication queue still has pending decisions; no gold labels have been written.

A blind 50-record self-relabel workbook has been prepared. It hides the first-pass labels and measures same-annotator self-agreement only. It is not a second independent rater. Use the sanitized workbook supplied with this package; do not use the earlier unmasked draft.

Recreate it locally (the output path must not already exist):

```powershell
python -m src.data.build_self_relabel_sample data/interim/annotator_1_final.csv --out data/interim/twcs_self_relabel_blind_v2.csv --size 50 --seed 42
```

The project report is `reports/TWCS_PILOT_READINESS_2026-12-08.md`. The generated workbook supplied separately is already sanitized; place it under `data/interim/` if you prefer to complete that exact sample.

Before creating a gold set:

1. Complete the blind 50-row re-label without looking at the original labels.
2. Compare the second-pass labels with the first-pass labels and inspect disagreements; do not silently overwrite the originals.
3. Revise `docs/annotation_guidelines.md` only with a dated decision-log entry.
4. Add a separate adjudicated scope field (for example, `in_scope`, `out_of_scope`, `needs_context`) to the annotation validation and finalization workflow. At present, `out_of_scope` exists as an annotation status, but the gold finalizer requires intent and urgency for every exported row and has no separate adjudicated scope outcome.
5. Confirm sufficient examples in all four intent classes and across urgency levels. Current billing and technical counts are below the 40-per-class sprint minimum, and there are no critical examples.
6. Only then assemble and lock the evaluation-only gold set. Keep it out of training and threshold tuning.


## Current priority change — core project first

The separate 1,017-record Banking77 human-adjudication queue is deferred. It is not a blocker for continuing implementation, but AI-suggested or provisional labels must remain marked as such. The immediate runnable prototype now includes TF-IDF intent prediction, a separate linguistic urgency heuristic, department routing and human-review flags. See `docs/CORE_PREDICTION_PIPELINE.md`.

The next modeling milestone is the shared-encoder DistilBERT intent/urgency model. Keep urgency labels masked where absent; the current Banking77 source provides no urgency labels, and the TWCS pilot has no critical examples. Do not describe the prototype as a fully validated four-intent/four-urgency classifier.

## 7. Next core implementation stage

The first callable prediction workflow is now in `src/serving/` and documented in `docs/CORE_PREDICTION_PIPELINE.md`. Run it and keep its outputs marked experimental. The next implementation task is the shared-encoder DistilBERT model with separate intent and urgency heads, including masked losses for examples without an urgency label. Keep the urgency heuristic as a baseline only.

The dedicated Banking77 human-adjudication queue and the deeper TWCS pilot quality work are deferred by the current project decision. They remain prerequisites for a final gold evaluation, not blockers for building and testing the prototype. Do not claim four-class/four-urgency validation until the missing class/label coverage is addressed. The official Banking77 test split remains untouched. CFPB narratives are not currently registered as available text; do not assume they can be used.


## Implementation update — multi-task model path prepared (8 Dec 2026)

The source harmonizer, shared-encoder model, masked two-head loss, training CLI and inference CLI are now implemented. See `docs/MULTITASK_DISTILBERT_EXPERIMENT.md`. The current source-harmonized data was built in a smoke run using the supplied local pilot file, but the harmonized CSVs contain ticket text and are intentionally not bundled.

Next execution sequence on the user's machine:

1. Ensure `data/interim/annotator_1_final.csv` is present (the first-pass pilot labels only; do not substitute the 1,017-row Banking77 review queue).
2. Run the dataset builder and inspect `manifest.json`.
3. Install Transformers while preserving the existing CUDA-enabled PyTorch installation.
4. Fine-tune DistilBERT using a conservative batch size and sequence length.
5. Inspect per-source metrics, class support, missing labels and training summary.
6. Run the multi-task prediction CLI and keep its review flag enabled until calibration is done.

Do not call the critical urgency class trained: there are no critical examples in the current TWCS pilot. Do not report first-pass/provisional label results as gold or production results.
