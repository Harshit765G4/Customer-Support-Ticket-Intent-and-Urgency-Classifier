# Banking77 Mapping Version Reconciliation

**Audit date:** 2026-12-12  
**Scope:** Reconcile workbook mapping stamp `1.0.5-candidate` with current Banking77 source mapping `1.0.6-candidate`.  
**Decision:** Preserve original workbook and annotation labels; do not bulk-migrate.

## 1. Version fields and source commits

The workbook's `mapping_version` column represents the Banking77-specific mapping version, not the top-level global mapping-config version.

| Version scope | Value |
|---|---|
| Workbook row-level Banking77 version | `1.0.5-candidate` |
| Historical config commit | `2c89a87f8a9ca7bf689d975cdb4cef14f89f52de` |
| Current Banking77-specific mapping | `1.0.6-candidate` |
| v1.0.6 config commit | `a3cf5b53225c7fbfeb445f5607125b6f08bf3f6a` |
| v1.0.6 commit date | 2026-12-09 |
| Current top-level global mapping version | `0.1.0-candidate` |

The v1.0.6 commit is a direct child of the v1.0.5 commit. Its source-mapping patch changes five Banking77 categories; no global activation approval is introduced. The current activation status remains `not_approved_for_training`.

## 2. Exact category changes

| Banking77 source label | v1.0.5 candidate | v1.0.6 candidate | Change |
|---|---|---|---|
| `direct_debit_payment_not_recognised` | Billing / `candidate_provisional` | No canonical target / `needs_review` | Held for case-level review |
| `receiving_money` | Billing / `candidate_provisional` | General / `candidate_provisional` | Reclassified to routine information |
| `top_up_by_cash_or_cheque` | Billing / `candidate_provisional` | General / `candidate_provisional` | Reclassified to procedural guidance |
| `topping_up_by_card` | Billing / `candidate_provisional` | No canonical target / `needs_review` | Held because source class is mixed |
| `verify_top_up` | Billing / `candidate_provisional` | General / `candidate_provisional` | Reclassified to routine verification guidance |

This change reduced provisional Banking77 source categories from 66 to 64 and increased `needs_review` categories from 7 to 9. The number of excluded categories remained 4.

## 3. Workbook integrity and source coverage

The original reviewer workbook was inspected without modifying or exporting it.

| Property | Verified value |
|---|---|
| Rows | 1,017 |
| Sheet | `banking77_annotated_rows_1-250_` |
| Columns | 12 |
| SHA-256 | `C6D15769F99125719187921F017E9A8BED53C6E60C09DC315FCD7230193E0F38` |
| Row-level mapping version | `1.0.5-candidate` on all 1,017 rows |
| `human_review_status` | `approved` on all 1,017 rows |
| `current_mapping_status` | `needs_review` on all 1,017 rows |

Workbook source-label distribution:

| Source label | Rows |
|---|---:|
| `card_payment_not_recognised` | 168 |
| `declined_card_payment` | 153 |
| `transfer_timing` | 128 |
| `failed_transfer` | 137 |
| `top_up_failed` | 145 |
| `cash_withdrawal_not_recognised` | 160 |
| `apple_pay_or_google_pay` | 126 |
| **Total** | **1,017** |

**Cross-version result: none of the five categories changed by v1.0.6 appears in the workbook. Zero workbook rows are affected by the v1.0.5-to-v1.0.6 category diff.** The version difference is therefore a provenance difference for this particular workbook, not a reason to transform its labels.

## 4. Separate candidate-column data-quality exception

The workbook's `current_candidate_intent` column has 750 blanks and 267 nonblank values that are not canonical intents:

| Noncanonical value | Count |
|---|---:|
| `cash_withdrawal_not_recognised` | 141 |
| `apple_pay_or_google_pay` | 126 |
| **Total invalid nonblank candidate values** | **267** |

These values echo Banking77 source labels; they are not values from the canonical intent taxonomy (`billing`, `technical`, `complaint`, `general`). Do not interpret them as candidate predictions or intent labels. Preserve the original values in the immutable workbook. In any derived review copy, retain the raw value in an explicitly named audit/provenance field and leave the canonical candidate target blank unless a valid mapping is independently established.

Normalized human intent counts recorded in the workbook are Billing 474, Complaint 287, General 161, and Technical 95. These are single-review human annotations, not adjudicated gold labels. The workbook has no urgency or adjudicated-scope column.

## 5. Operational decision

1. Keep the original workbook unchanged, private, and excluded from Git.
2. Retain `1.0.5-candidate` in the original workbook. Do not replace it with `1.0.6-candidate` just to make the metadata look current.
3. Do not bulk-change any `human_canonical_intent` label based on the mapping-version difference.
4. Treat the 267 noncanonical `current_candidate_intent` values as invalid candidate-field content, not training labels.
5. Build the Phase 1 second-review/adjudication queue from a versioned derived copy. Preserve the original label, notes, mapping version, and hash lineage.
6. Keep candidate mapping activation at `not_approved_for_training`. Human-reviewed labels do not become `gold_human` until the approved adjudication workflow is completed.

## 6. Reproducibility note

The workbook SHA-256 was calculated from the uploaded original file and matches the checksum already recorded in D-017. Aggregate counts in this report were read from the uploaded workbook. No row-level ticket text, reviewer identities, or reviewer notes are included in this public document.
