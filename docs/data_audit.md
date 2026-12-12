# Data Audit — SupportIQ V3 Experimental Dataset

**Audit date:** 2026-12-12  
**Dataset build:** `experimental_multitask_distilbert_v3_twcs_boundary_screened_weak_labels`  
**Repository commit reviewed:** `1d1d6039760583c24705eb0d0c069094dbb86d8b`  
**Status:** Experimental research dataset; not human-adjudicated gold data.

## 1. Audit purpose

This document records the source composition, label provenance, mapping outcomes, missing-target handling, and integrity evidence for the V3 multi-task DistilBERT dataset.

The audit distinguishes source-provided labels, provisional mapped candidates, AI-assisted weak labels, first-pass annotations, and human-adjudicated gold labels.

The V3 dataset is experimental. Its labels and validation partition must not be represented as a fully human-adjudicated benchmark.

For broader source descriptions, annotation-pilot details, licensing cautions, and intended-use restrictions, see `data_card.md` and `data_sources.md`.

## 2. Banking77 source and mapping audit

### 2.1 Source identity and access policy

- **Dataset:** `PolyAI/banking77`
- **Pinned revision:** `96a234bd25c04939c4a79213eb764ae90e4d0d81`
- **Source license recorded by the project:** CC BY 4.0
- **Loaded source split:** `train`
- **Official upstream test split loaded:** No
- **Mapping configuration:** `configs/source_label_mapping.yaml`
- **Mapping version:** `1.0.6-candidate`
- **Global activation status:** `not_approved_for_training`

The source provides fine-grained banking intent labels. It does not provide the project's canonical urgency labels and does not contain a dedicated complaint class.

### 2.2 Mapping-export accounting

The V5 mapping audit reports:

| Audit outcome | Rows | Provenance |
|---|---:|---|
| Candidate provisional | 8,346 | `provisional_source_mapping` |
| Needs review | 1,302 | `source_label_requires_review` |
| Excluded | 350 | `source_exclusion` |
| **Exported rows** | **9,998** | |
| Duplicate rows omitted | 5 | Same-label duplicates |
| Empty-text rows | 0 | |
| **Source rows seen** | **10,003** | |

The row accounting reconciles:

`8,346 + 1,302 + 350 = 9,998`

The export audit also reports 5 duplicate rows omitted from the 10,003 rows seen.

At the mapping-rule level, the configuration contains 73 candidate entries and 4 excluded source labels. The 73 candidate entries comprise 64 provisional mappings and 9 review-required mappings, consistent with decision D-007 in `docs/decisions.md`.

### 2.3 Provisional candidate intent distribution

The 8,346 candidate rows have this distribution:

| Experimental candidate intent | Rows |
|---|---:|
| Billing | 4,111 |
| General | 3,829 |
| Technical | 406 |
| Complaint | 0 |
| **Total** | **8,346** |

These are provisional mapped candidates, not human-adjudicated labels.

The mapping audit preserves the canonical `intent` column as blank for all 9,998 exported rows. Candidate values are held separately in `intent_candidate` and `intent_experimental_candidate`.

All 9,998 rows have `training_eligible = false`. The configuration is not approved for normal training. Its explicit experimental-candidate policy allows candidate labels to be stored separately for exploratory use, without promoting them to approved intent labels.

Consequently, V3's use of Banking77 labels must be described as experimental candidate-label use. It does not establish that the mapping is approved or that the labels are gold.

### 2.4 Banking77 urgency provenance

The V5 audit reports `urgency_mapping_status = not_provided` for all 9,998 exported rows.

Banking77 does not supply the project's urgency labels. No urgency value was generated from its intent names, sentiment, or text for this dataset build.

For V3:
- Banking77 contributes provisional candidate intent targets.
- Banking77 urgency targets are missing.
- Missing urgency targets are encoded as `-100`.
- The model masks these targets from urgency loss.

Banking77 therefore contributes no observed urgency examples to V3 training or validation.

### 2.5 Additional audit notes

- The audit JSON records 148 account-ID masking occurrences.
- `record_id` and `source_record_id` are generated from row position in the pinned Banking77 training split; they are not native source IDs.
- The mapping audit records the source revision and its output files.
- The source's official test split was not loaded for this experiment.

## 3. TWCS label provenance

TWCS does not provide the project's canonical intent or urgency labels. Project annotations and AI-assisted candidate generation must therefore retain their separate provenance.

### 3.1 V3 training candidates

The V3 candidate pool originated from 97 candidate records. A text-only boundary audit held 18 records, leaving 79 retained candidates.

All 79 retained candidates remain pending human approval.

| Candidate intent | Rows |
|---|---:|
| Billing | 9 |
| Technical | 29 |
| Complaint | 28 |
| General | 13 |
| **Total** | **79** |

The urgency targets are:

| Candidate urgency | Rows |
|---|---:|
| Low | 21 |
| Medium | 52 |
| High | 4 |
| Critical | 0 |
| Masked / ambiguous | 2 |
| **Total** | **79** |

These are AI-assisted weak-label candidates, not adjudicated gold labels.

### 3.2 V3 validation examples

The validation partition contains 28 TWCS examples with first-pass annotation status. They are not adjudicated gold labels.

| Validation intent | Rows |
|---|---:|
| Billing | 3 |
| Technical | 6 |
| Complaint | 10 |
| General | 9 |
| **Total** | **28** |

The observed urgency distribution is:

| Validation urgency | Rows |
|---|---:|
| Low | 9 |
| Medium | 15 |
| High | 4 |
| Critical | 0 |
| **Total** | **28** |

The validation sample is small, imbalanced, and insufficient to establish reliable generalization performance.

## 4. V3 dataset composition

### 4.1 Training partition

| Source | Rows | Label status | Available targets |
|---|---:|---|---|
| Banking77 | 6,676 | Provisional mapped candidates | Intent only |
| TWCS | 79 | AI-assisted, boundary-screened candidates; approval pending | Intent and selected urgency |
| **Total** | **6,755** | **Mixed experimental provenance** | **Missing urgency targets masked** |

The training intent distribution is:

| Intent | Rows |
|---|---:|
| Billing | 3,297 |
| Technical | 354 |
| Complaint | 28 |
| General | 3,076 |
| **Total** | **6,755** |

The source-specific training intent counts are:

| Intent | Banking77 | TWCS |
|---|---:|---:|
| Billing | 3,288 | 9 |
| Technical | 325 | 29 |
| Complaint | 0 | 28 |
| General | 3,063 | 13 |
| **Total** | **6,676** | **79** |

Training urgency provenance by source:

| Source | Low | Medium | High | Critical | Masked / unavailable |
|---|---:|---:|---:|---:|---:|
| Banking77 | 0 | 0 | 0 | 0 | 6,676 |
| TWCS | 21 | 52 | 4 | 0 | 2 |

The observed urgency distribution is:

| Urgency | Rows |
|---|---:|
| Low | 21 |
| Medium | 52 |
| High | 4 |
| Critical | 0 |
| **Total observed urgency targets** | **77** |

Only the 79 TWCS training candidates can contribute urgency targets; two of those targets are masked.

### 4.2 Validation partition

| Source | Rows | Label status |
|---|---:|---|
| Banking77 | 1,670 | Provisional candidate intent labels; no urgency labels |
| TWCS | 28 | First-pass pilot annotations; not adjudicated gold |
| **Total** | **1,698** | **Mixed provenance; not a gold test set** |

The V3 manifest records that this validation partition was copied byte-for-byte from V1. V3 candidate revisions were not applied to validation.

The validation intent distribution is:

| Intent | Rows |
|---|---:|
| Billing | 826 |
| Technical | 87 |
| Complaint | 10 |
| General | 775 |
| **Total** | **1,698** |

The source-specific validation intent counts are:

| Intent | Banking77 | TWCS |
|---|---:|---:|
| Billing | 823 | 3 |
| Technical | 81 | 6 |
| Complaint | 0 | 10 |
| General | 766 | 9 |
| **Total** | **1,670** | **28** |

Validation urgency provenance by source:

| Source | Low | Medium | High | Critical | Unavailable |
|---|---:|---:|---:|---:|---:|
| Banking77 | 0 | 0 | 0 | 0 | 1,670 |
| TWCS | 9 | 15 | 4 | 0 | 0 |

The validation urgency distribution is based only on the 28 TWCS examples. Banking77 supplies no urgency targets.

## 5. Integrity and leakage controls

The V3 manifest records:

- Official Banking77 test split loaded: `false`.
- Normalized text-hash overlap between training and validation: `0`.
- Validation partition copied byte-for-byte from V1.
- V3 candidate labels applied to validation: none.
- Dataset-build seed recorded in manifest: `42` (not the model trainer seed).
- TWCS candidate-pool rows applied to training: 79.
- TWCS candidates held by the boundary audit: 18.
- Other V1 TWCS training rows omitted from V3: 12.

The absence of train/validation text-hash overlap is an integrity check. It does not prove that labels are correct, that the examples are representative, or that evaluation results are reliable.

### 5.1 Recorded SHA-256 hashes

| Artifact | SHA-256 |
|---|---|
| TWCS V3 candidate pool | `d61338a9e51778992171ec017ab97bf997071f77b7da1856dd1e9b323beb97c6` |
| V3 training CSV | `28380e80c44ec01311328d2468f1519855bc7bdf93f9808f191e565a89778b80` |
| V3 validation CSV | `e27b60ef33f039baae70e8b9061107de13080bf338e60890336c9badba9a7468` |
| V3 manifest | `256a9de0f72d13f0ef488445a2e36720e2115bb53f8a1e0dd7300210f148d39b` |

These hashes identify the audited artifacts. Any rebuild or modification should produce a new manifest and corresponding checksums.

## 6. Label-provenance rules

The following distinctions must be maintained in experiments, reports, and documentation:

| Label type | Meaning | Gold evaluation eligible? |
|---|---|---|
| Banking77 provisional candidate | Coarsened source label under an unapproved mapping | No |
| TWCS AI-assisted candidate | Weak candidate label awaiting human approval | No |
| TWCS first-pass annotation | Initial human annotation, not adjudicated | No |
| `gold_human` | In-scope, human-adjudicated label meeting the project workflow | Yes, subject to evaluation-set controls |
| Missing / masked target | Target not supplied or not sufficiently supported | No target-specific loss or scoring |

A model prediction, AI suggestion, provisional mapping, or first-pass annotation must never be relabelled as human-adjudicated ground truth without the documented adjudication process.

## 7. Current limitations and unresolved decisions

1. Banking77 mappings remain provisional and are not approved for normal training.
2. Banking77 contributes no urgency labels and no complaint examples.
3. The 79 TWCS V3 training candidates remain pending human approval.
4. The 28 TWCS validation labels are first-pass annotations, not gold labels.
5. V3 contains no critical-urgency examples in training or validation.
6. The small urgency sample cannot support reliable class-level performance claims.
7. There is no frozen, independent, adjudicated gold test set for the current V3 experiment.
8. Raw source text and private dataset artifacts are not included in the public repository.
9. Dataset licensing and privacy restrictions require separate review before redistribution, hosted operational use, or commercial use.

**Critical urgency policy remains unresolved.** The project must decide whether to collect and adjudicate suitable critical examples or formally revise the urgency taxonomy. Until that decision is documented, critical urgency must not be presented as a learned and evaluated capability.

## 8. Related documentation and artifacts

- `docs/data_card.md` — purpose, source descriptions, V3 composition, annotation quality, limitations, and release restrictions.
- `docs/data_sources.md` — source registry and source-access notes.
- `docs/DATA_HARMONIZATION_AND_LABEL_MAPPING.md` — mapping policy and canonical record contract.
- `docs/decisions.md` — existing project decision log.
- `configs/source_label_mapping.yaml` — current Banking77 candidate mapping configuration.
- `data/processed/multitask_distilbert_v3/manifest.json` — V3 source counts, label counts, lineage, and hashes.
- `data/interim/banking77_train_mapping_audit_v5.audit.json` — Banking77 mapping-export audit.
- `data/interim/banking77_train_mapping_audit_v5.csv` — Banking77 row-level mapping audit; keep private.

Do not commit raw source datasets, ticket text, private annotation files, or row-level audit data containing sensitive information.

---

**Audit conclusion:** V3 is a mixed-source experimental training dataset with provisional Banking77 intent candidates and AI-assisted TWCS training candidates. Its validation partition contains provisional Banking77 intent labels and first-pass TWCS annotations. It is not a human-adjudicated gold benchmark and must not be described as production-ready.


---

## Supplementary audit — 1,017-row Banking77 human-review workbook

**Artifact status:** Private, immutable reviewer input. This appendix records aggregate workbook metadata only; it does not make the workbook a gold dataset.

- Artifact path in the local project: `data/raw/human_review/harshit[complete] .xlsx`.
- SHA-256: `C6D15769F99125719187921F017E9A8BED53C6E60C09DC315FCD7230193E0F38` (verified against the uploaded workbook on 2026-12-12).
- Sheet: `banking77_annotated_rows_1-250_`; 1,017 data rows and 12 columns.
- `mapping_version`: `1.0.5-candidate` on all 1,017 rows.
- `human_review_status`: `approved` on all rows. This approval flag does not establish independent adjudication.
- `current_mapping_status`: `needs_review` on all 1,017 rows.
- `current_candidate_intent`: 750 blank; 141 equal to the source label `cash_withdrawal_not_recognised`; 126 equal to `apple_pay_or_google_pay`. Those 267 nonblank values are not members of the canonical four-intent set and must not be used as intent targets.
- Human canonical intent counts after capitalization normalization: Billing 474, Complaint 287, General 161, Technical 95.
- The workbook contains no urgency or adjudicated-scope column. Its labels are human-reviewed intent annotations only; they are not `gold_human` records.

### Source-label inventory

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

### Mapping-version reconciliation result

The v1.0.5-to-v1.0.6 Banking77 mapping diff changed only five categories: `direct_debit_payment_not_recognised`, `receiving_money`, `top_up_by_cash_or_cheque`, `topping_up_by_card`, and `verify_top_up`. None is present in this workbook. Thus the version mismatch is a provenance difference, not a reason to transform any of its current rows. Preserve the original version stamp and label history.

The separate `current_candidate_intent` anomaly still needs to be resolved in a derived copy before any integration. Keep the original workbook untouched and out of Git.

See `docs/mapping_version_reconciliation.md` for the source-commit comparison and operational handling rules.
