# TWCS Pilot Readiness Review — 2026-12-08

## Decision

**The current 200-record TWCS pilot is not ready to be promoted to a gold evaluation set.** Keep it as a pilot and annotation-quality review dataset. Do not train on it or report it as an adjudicated gold corpus.

## Evidence reviewed

- `annotator_1_final.csv` (200 records)
- `annotator_2_final.csv` (50-record independent overlap sample)
- `annotation_finalization_report.json`
- Blind self-relabel sample generated from Annotator 1's completed records

The first-pass source files were preserved. Unresolved rows were not assigned replacement labels, and the invalid Annotator 2 label was not guessed or silently repaired.

## Annotator 1 distribution

| Measure | Count |
|---|---:|
| Total pilot rows | 200 |
| Completed | 137 |
| Needs context | 63 |

Intent distribution among the 137 completed rows:

| Intent | Count | Sprint minimum | Gap to 40 |
|---|---:|---:|---:|
| Billing | 13 | 40 | 27 |
| Technical | 31 | 40 | 9 |
| General | 45 | 40 | 0 |
| Complaint | 48 | 40 | 0 |

Urgency distribution among completed rows:

| Urgency | Count |
|---|---:|
| Low | 51 |
| Medium | 69 |
| High | 17 |
| Critical | 0 |

These counts describe first-pass annotation, not adjudicated gold labels. They must not be interpreted as a final evaluation distribution.

## Independent overlap agreement

There were 50 overlapping tickets between annotators, of which 35 pairs had valid labels from both annotators for both targets.

| Measure | Result |
|---|---:|
| Intent raw agreement | 0.6857 |
| Intent Cohen's kappa | 0.5322 |
| Urgency raw agreement | 0.5143 |
| Urgency quadratic-weighted kappa | 0.3275 |

The overlap is small (35 valid pairs). These results are an early warning to review guideline interpretation, especially urgency. They are not a stable population-level reliability estimate. Do not try to raise kappa by relabelling examples to match the other annotator; resolve disagreements using the written definitions and evidence.

Annotator 2 had one invalid row where `critical` was supplied as an intent even though it is an urgency label. That row was excluded from valid paired agreement rather than having a label fabricated.

## Blind self-relabel step

A blind 50-record re-label workbook was prepared from the 137 completed Annotator 1 records:

- Fixed sample seed: 42
- Original intent and urgency values are omitted from the worksheet.
- The same annotator should re-label without consulting the first-pass labels.
- This measures **intra-annotator self-agreement only**, not independent inter-annotator agreement.
- PII masking is applied at export. One role-linked person name and one vehicle identifier were additionally masked after review of the sampled messages.
- The source file hash is recorded in the accompanying manifest.

The sanitized workbook should be completed before any final gold-set assembly. Keep the original file untouched. When the second pass is returned, compare labels by `ticket_id`, quantify intent agreement and urgency weighted agreement, and inspect disagreements. Do not overwrite first-pass labels automatically.

## Gold-set blockers

1. **Insufficient class coverage:** Billing has 13 completed examples and technical has 31, below the sprint target of at least 40 per intent.
2. **Urgency coverage:** There are no critical examples, so critical recall cannot yet be evaluated.
3. **Context insufficiency:** 63 of 200 Annotator 1 records remain `needs_context`; keep them unresolved until the necessary context is available.
4. **Scope representation:** the annotation workbook accepts `out_of_scope` as an annotation status, but the current validation/finalization path has no separate adjudicated scope field and requires intent and urgency for every final export row. Implement and test a separate scope outcome (for example, `in_scope`, `out_of_scope`, `needs_context`) before adding out-of-scope cases to a gold evaluation file. Do not create a fifth intent class by accident.
5. **Single-reviewer limitation:** if only one reviewer is available for final adjudication, record this explicitly. The blind re-label does not replace an independent second annotator.
6. **CFPB availability:** the source registry currently marks CFPB narratives as unavailable for this project's text training. Do not use CFPB narratives unless a retained dataset snapshot, source version, and reuse terms are verified.

## Next actions

1. Complete the sanitized 50-record self-relabel independently.
2. Recalculate self-agreement and inspect disagreement types; update the guidelines only with a dated decision-log entry.
3. Fix and test the separate adjudicated scope outcome in annotation validation and finalization.
4. Expand candidate annotations with authentic examples to cover billing, technical, critical urgency, and out-of-scope cases. Preserve sampling provenance and never fabricate urgency examples.
5. Adjudicate records transparently. Keep `needs_context` and unresolved decisions out of gold.
6. Build and hash an evaluation-only gold set after all gates pass; check exact and near-duplicate leakage against train and validation.

## Current conclusion

The pilot has provided useful evidence about ambiguity and annotation consistency, but it is not yet a reliable gold set. The next immediate user action is to complete the supplied blind self-relabel sheet. Model training beyond the exploratory Banking77 TF-IDF baseline should wait until the annotation and scope blockers are addressed.
