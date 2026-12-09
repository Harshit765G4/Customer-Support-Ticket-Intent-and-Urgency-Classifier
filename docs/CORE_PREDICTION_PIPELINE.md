# Core prediction pipeline — first runnable prototype

**Status:** Experimental prototype, 8 December 2026

This increment turns the existing exploratory Banking77 TF-IDF baseline into a callable prediction workflow. It is a development milestone, not the final four-intent / four-urgency model requested in the project proposal.

## What is implemented

- TF-IDF + Logistic Regression intent prediction with class probabilities.
- Separate, conservative urgency heuristic with explicit rule IDs and explanations.
- Deterministic department suggestions from the predicted intent.
- Human-review flags for unconfigured confidence thresholds, incomplete intent-class coverage, unsupported language and missing context.
- A JSON CLI response so the prediction flow can later be wrapped in FastAPI or a UI.

## What is not claimed

- Banking77 does not supply a complaint class or urgency labels.
- The current intent baseline supports only `billing`, `general`, and `technical`.
- Its labels come from the provisional `1.0.6-candidate` source mapping; global mapping activation remains `not_approved_for_training`.
- The urgency heuristic is not a learned urgency model, has no calibrated probability, and must not be used to create training labels.
- No confidence threshold has been calibrated. When none is provided, the workflow flags the ticket for review.
- These metrics do not establish final four-class performance or generalization to real support channels.

## Run a prediction

From the repository root with the project environment activated:

```powershell
python -m src.serving.predict --text "I was charged twice for my subscription and need a refund."
```

Optional threshold argument (for controlled experiments only):

```powershell
python -m src.serving.predict --text "I cannot log in to my account." --review-threshold 0.70
```

Do not interpret the optional threshold as calibrated. The final threshold must be selected using a suitable validation set and evaluated with coverage-versus-risk and calibration metrics.

The prebuilt prototype model is `artifacts/intent_tfidf_logreg_banking77_candidate.joblib`. Recreate it from the supplied project split with:

```powershell
python -m src.models.train_tfidf_baselines --split-dir data/processed/banking77_experimental_split_v1 --out-dir experiments/initial_tfidf_models
Copy-Item experiments/initial_tfidf_models/tfidf_logistic_regression.joblib artifacts/intent_tfidf_logreg_banking77_candidate.joblib -Force
```

## Next implementation milestone

1. Build the shared-encoder DistilBERT model for the four-way intent and urgency tasks.
2. Keep intent and urgency labels independently masked so Banking77 rows without urgency do not contribute to urgency loss.
3. Keep candidate source labels and first-pass TWCS annotations visibly marked as experimental; do not promote them to gold.
4. Report per-head macro-F1, per-class metrics, confusion matrices, missing-class support and source-specific results.
5. Calibrate confidence thresholds only after there is an appropriate validation set.
6. Expose the stable prediction contract through FastAPI, then add the demo UI.
