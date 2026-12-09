# Initial prediction pipeline report — 8 December 2026

## Scope

The existing Banking77 candidate-only split was used to re-fit TF-IDF + Logistic Regression and Linear SVM, saving both model artifacts. The new prediction CLI uses Logistic Regression because it provides class probabilities. No official Banking77 test data was loaded.

## Reproduced validation metrics

| Model | Accuracy | Macro-F1 |
|---|---:|---:|
| TF-IDF + Logistic Regression | 0.9725 | 0.9610 |
| TF-IDF + Linear SVM | 0.9772 | 0.9690 |

Split: 6,676 train / 1,670 validation. Candidate classes: billing, general, technical. Mapping version: `1.0.6-candidate`. Training label field: `intent_experimental_candidate`.

## Important interpretation

These values measure agreement with the provisional mapped Banking77 labels on a held-out partition of the same source. They are not human-gold metrics, do not include complaint, do not evaluate urgency, and do not establish external generalization. They should only be reported as exploratory baseline results.

## Prediction workflow additions

- `src/serving/urgency_rules.py`: conservative rule-based urgency estimate with rule evidence; not a ground-truth label or calibrated model output.
- `src/serving/decision_layer.py`: department mapping and review reasons; no threshold is assumed by default.
- `src/serving/predict.py`: loads the Logistic Regression model and returns a structured JSON prediction.

The model currently covers three of four intents, so every prediction is flagged for human review. This is intentional and prevents the prototype from silently treating the missing complaint class as supported.

## Validation

- Full test suite: 107 passed.
- Python compilation: passed for the new serving modules and baseline trainer.
