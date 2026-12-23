# Multi-label intent experiment

This is a separate research experiment. The current product predicts one primary intent; this workflow studies whether tickets have additional supported intents.

## Required labels

The adjudication queue must contain a human-approved primary intent and zero or more `adjudicated_secondary_intents`, using `|` between labels. Secondary labels cannot repeat the primary intent. Only records finalized as `gold_human` enter the experiment.

## Build and split

After the annotation file is fully adjudicated and has these fields, finalize it:

```powershell
python -m src.data.finalize_annotations data/interim/adjudication_queue_v2.csv --out data/processed/gold_multilabel_v1.csv
python -m src.data.build_multilabel_dataset data/processed/gold_multilabel_v1.csv --out data/processed/multilabel_dataset_v1.csv
python -m src.data.split_multilabel_gold data/processed/multilabel_dataset_v1.csv --out-dir data/processed/multilabel_split_v1 --seed 42
```

The split is grouped by conversation and refuses to overwrite a non-empty directory. It requires all four labels to be represented in every partition; if this fails, collect more distinct conversation groups rather than weakening the test set.

## Train baseline

```powershell
python -m src.models.train_multilabel_baseline --train data/processed/multilabel_split_v1/train.csv --validation data/processed/multilabel_split_v1/validation.csv --out artifacts/multilabel_tfidf_v1.joblib
```

The baseline reports micro, macro and sample F1, Hamming loss and per-label precision/recall/F1. Tune only on validation. Keep `test.csv` unopened until the final evaluation. Results are meaningful only if secondary labels have been independently reviewed and adjudicated; primary-only gold rows can support the single-label baseline but do not provide reliable negatives for additional-intent labels.

## Inspect a prediction

```powershell
python -m src.serving.predict_multilabel --model artifacts/multilabel_tfidf_v1.joblib --text "I was charged twice and cannot sign in" --threshold 0.5
```

The threshold is a CLI parameter for exploration, not a calibrated operating point. Every result is marked experimental and requires human review.

## Final test evaluation

After model selection and threshold choice are complete using training and validation only, run the frozen test exactly once:

```powershell
python -m src.models.evaluate_multilabel_test --model artifacts/multilabel_tfidf_v1.joblib --split-dir data/processed/multilabel_split_v1 --out reports/multilabel_test_v1.json --threshold 0.5
```

The evaluator checks the test CSV hash recorded at split time and refuses to overwrite an existing report. Record the model and report together; do not adjust the threshold after seeing test metrics.
