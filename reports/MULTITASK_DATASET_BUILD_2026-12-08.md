# Multi-task dataset build smoke report — 8 December 2026

## Result

The source-harmonization builder completed successfully using the existing Banking77 candidate train/validation splits and the first-pass TWCS annotation pilot supplied with the project files.

| Partition/source | Rows |
|---|---:|
| Banking77 train | 6,676 |
| TWCS train (first-pass completed labels) | 109 |
| **Combined train** | **6,785** |
| Banking77 validation | 1,670 |
| TWCS validation (group-held-out) | 28 |
| **Combined validation** | **1,698** |

There were zero exact/normalized masked-text hash overlaps across train and validation, and no duplicate rows were removed by the harmonizer.

## Training label support

| Intent | Train | Validation |
|---|---:|---:|
| Billing | 3,298 | 826 |
| Technical | 350 | 87 |
| Complaint | 38 | 10 |
| General | 3,099 | 775 |

| Urgency | Train | Validation |
|---|---:|---:|
| Low | 42 | 9 |
| Medium | 54 | 15 |
| High | 13 | 4 |
| Critical | 0 | 0 |

Banking77 supplies no urgency labels; each of its rows has `urgency_id=-100`, so those rows do not contribute to the urgency loss. The 63 TWCS records with `needs_context` status were excluded. The 50 overlapping Annotator 2 records were not merged into this dataset.

## Interpretation

- All four intent labels are present in the training partition because complaint examples come from the TWCS pilot.
- Complaint support is still small (38 train / 10 validation) and comes only from first-pass annotations.
- Critical urgency is unavailable for training and evaluation.
- Banking77 candidate mappings remain experimental and are not canonical approved labels.
- TWCS annotations remain pilot first-pass labels, not adjudicated gold.
- Source-specific evaluation is mandatory; mixed-source metrics must not be presented as domain-general performance.
- The official Banking77 test split was not opened.

## Execution status

The dataset builder, model architecture, masked-loss logic, training CLI and inference CLI were implemented. The dataset builder was run successfully. The DistilBERT training run was **not** performed in this environment because the `transformers` package/model checkpoint was not installed/downloaded here. The model module's head shapes and independent missing-label loss behavior were unit tested.
