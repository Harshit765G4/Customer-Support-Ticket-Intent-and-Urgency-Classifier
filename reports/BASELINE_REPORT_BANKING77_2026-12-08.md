# Banking77 TF-IDF Baseline — Exploratory Results

**Run date:** 2026-12-08  
**Mapping:** `1.0.6-candidate`  
**Status:** Exploratory only; candidate mappings are not approved training labels.

## Data and split

The v1.0.6 export was derived by re-mapping the previously uploaded v4 export. The input v4 file was already PII-masked and deduplicated; the original raw dataset was not re-downloaded during this run. The pinned source revision was preserved. The upstream official Banking77 test split was not loaded.

| Export status | Records |
|---|---:|
| `candidate_provisional` | 8,346 |
| `needs_review` | 1,302 |
| `excluded` | 350 |
| **Total** | **9,998** |

Candidate target distribution: billing 4,111; general 3,829; technical 406. No Banking77 examples map to complaint, and urgency remains blank. Canonical `intent` remains blank and zero records are training-eligible.

The 8,346 candidate records were split 80/20, stratified by the original 64 Banking77 source categories:

- Train: 6,676
- Validation: 1,670
- Validation support: billing 823, general 766, technical 81
- Random seed: 42
- No official test set or gold evaluation set was used.

## Validation results

| Model | Accuracy | Macro precision | Macro recall | **Macro-F1** |
|---|---:|---:|---:|---:|
| TF-IDF + Logistic Regression | 0.9725 | 0.9530 | 0.9695 | **0.9610** |
| TF-IDF + Linear SVM | 0.9772 | 0.9727 | 0.9655 | **0.9690** |

Linear SVM is the stronger first baseline on this validation split.

### Per-class F1

| Model | Billing | General | Technical |
|---|---:|---:|---:|
| Logistic Regression | 0.9770 | 0.9718 | 0.9341 |
| Linear SVM | 0.9800 | 0.9771 | 0.9500 |

### Linear SVM confusion matrix

Rows are true labels; columns are predicted labels.

| True \ Predicted | Billing | General | Technical |
|---|---:|---:|---:|
| Billing | 809 | 13 | 1 |
| General | 17 | 747 | 2 |
| Technical | 2 | 3 | 76 |

## Error-analysis signals

The Linear SVM made 38 errors on validation. The source categories with the largest observed error counts were:

| Original Banking77 category | Errors | Observed direction |
|---|---:|---|
| `transfer_into_account` | 5 | general -> billing |
| `pin_blocked` | 3 | technical -> general |
| `wrong_exchange_rate_for_cash_withdrawal` | 3 | billing -> general |
| `top_up_by_card_charge` | 3 | billing -> general |
| `card_not_working` | 2 | technical -> billing |

These are review leads, not automatic reasons to change mappings. Inspect actual examples before making any taxonomy decision. The `pin_blocked` signal is especially not sufficient to overturn the current mapping: the canonical technical definition includes login and access problems.

## Interpretation and limitations

1. The results measure separation of the current coarse candidate labels within the Banking77 domain. They do not demonstrate generalization to Twitter-style customer messages or other support channels.
2. Mapping decisions are AI-assisted candidate recommendations, not independently human-adjudicated gold labels.
3. Banking77 contains no complaint class. This is a three-class baseline, not a four-class classifier result.
4. Banking77 supplies no urgency labels. No urgency model or urgency metric was trained or evaluated.
5. The technical class has only 81 validation examples, so its per-class metrics have higher uncertainty than the billing/general metrics.
6. The official Banking77 test split was not loaded or evaluated. These validation metrics are not final benchmark results.
7. High validation scores may partly reflect source-category vocabulary and the coarse label mapping. Out-of-domain evaluation on a separately annotated gold set is essential.

## Next gate

Create a separate evaluation-only gold set containing all four canonical intents, urgency labels, and out-of-scope examples. Use a transparent single-annotator process if a second reviewer is unavailable. Check the current local TWCS source and its context links; the project registry does not currently treat CFPB narratives as available training text. Do not claim out-of-domain metrics until the gold set is completed and locked.
