# Session checkpoint — 8 December 2026

## Completed in this work copy

- Retained Banking77 mapping `1.0.6-candidate`; global activation remains `not_approved_for_training`.
- Kept canonical Banking77 `intent` blank and used only the separate `intent_experimental_candidate` field for exploratory work.
- Verified the 9,998-row v5-derived export: 8,346 provisional, 1,302 needs-review, 350 excluded; no training-eligible rows.
- Reused the fixed-seed 6,676/1,670 train/validation candidate split; official Banking77 test split was not loaded.
- Reproduced exploratory TF-IDF results: Logistic Regression macro-F1 0.9610 and Linear SVM macro-F1 0.9690.
- Added and tested a callable prediction prototype: Logistic Regression intent prediction, separate urgency heuristic, department suggestion and human-review reasons.
- Saved the prototype model at `artifacts/intent_tfidf_logreg_banking77_candidate.joblib`.
- Added CLI and documentation in `docs/CORE_PREDICTION_PIPELINE.md`.
- Full test suite: **107 passed**. Python compilation and a CLI smoke prediction passed.

## Current project decision

The separate 1,017-record Banking77 human-adjudication queue is deferred. Continue the original core project first. Keep all provisional/first-pass labels identified as such; do not represent them as human-adjudicated gold.

## Next implementation priorities

1. Implement the shared-encoder DistilBERT model with separate four-class intent and urgency heads.
2. Build an experimental source-harmonised dataset that preserves label provenance and masks missing urgency labels.
3. Handle the current data gap explicitly: Banking77 has no urgency labels and no complaint class; the TWCS pilot has no critical urgency examples.
4. Evaluate the DistilBERT experiment against the existing TF-IDF baseline without using the official Banking77 test split.
5. Add calibrated confidence/review thresholds only after an appropriate validation set exists.
6. Wrap the stable prediction contract in FastAPI and add the demo UI.

## Important limits

- TF-IDF results are exploratory, three-class and based on provisional candidate mappings.
- The urgency heuristic is not a learned or calibrated model and does not produce training labels.
- The prediction workflow intentionally flags every current baseline prediction for review because the model lacks the complaint class and no confidence threshold is configured.
- There is no final four-class, four-urgency, out-of-domain or gold-set evaluation yet.
- AI-assisted mapping is not human adjudication.


## Update — multi-task DistilBERT implementation prepared

- Added `src/data/build_multitask_dataset.py` to harmonize the existing Banking77 candidate train/validation split with completed first-pass TWCS annotations.
- Added `src/models/multitask_distilbert.py`: shared encoder, separate 4-class intent and 4-class urgency heads, and independently masked losses (`-100` labels are ignored).
- Added `src/models/train_multitask_distilbert.py` and `src/serving/predict_multitask_distilbert.py`.
- Added optional ML dependencies in `requirements-ml.txt`; PyTorch remains separately installed to preserve the local CUDA build.
- Tested the dataset builder with the current pilot: 6,785 train rows and 1,698 validation rows; 6,676/1,670 Banking77 rows plus a group-held-out TWCS split from 137 completed first-pass examples. No cross-split text-hash overlap was found.
- Training class counts include 38 TWCS complaint records in train and 10 in validation; urgency training support is low=42, medium=54, high=13, critical=0. Banking77 rows have `urgency_id=-100`.
- The official Banking77 test split was not loaded.
- New suite result: **113 tests passed**. Dataset-building tests and the model's masked-loss logic are verified with a lightweight fake encoder.
- **DistilBERT weights have not yet been downloaded or fine-tuned in this environment**, because the Transformers package is not installed here. The user can run the training step locally after installing `requirements-ml.txt` and ensuring the DistilBERT checkpoint is available.
- All harmonized ticket text stays local and is not bundled in the project ZIP.
