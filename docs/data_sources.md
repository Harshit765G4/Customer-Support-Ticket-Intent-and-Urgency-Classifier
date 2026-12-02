<!-- # Source Register — checked 2026-11-23

## BANKING77
- Dataset: https://huggingface.co/datasets/PolyAI/banking77
- Dataset card: https://huggingface.co/datasets/PolyAI/banking77/blob/main/README.md
- Dataset info: https://huggingface.co/datasets/PolyAI/banking77/blob/main/dataset_infos.json
- Source code/homepage cited by the dataset: https://github.com/PolyAI-LDN/task-specific-datasets
- Published size/splits: 13,083 total; 10,003 train and 3,080 test.
- Published license: CC BY 4.0.
- Configured immutable revision: `96a234bd25c04939c4a79213eb764ae90e4d0d81`.
- Phase 1 access policy: programmatically request only `split="train"`; do not load the published test split.
- Mapping: `configs/banking77_mapping.json`; version 1.0.1; provisional until representative samples from each mapped source label are manually inspected.

## Customer Support on Twitter (TWCS)
- Dataset: https://www.kaggle.com/datasets/thoughtvector/customer-support-on-twitter
- Publisher dataset page: https://www.kaggle.com/thoughtvector/customer-support-on-twitter
- Published license on Kaggle: CC BY-NC-SA 4.0.
- Dataset description: tweets and replies between consumers and support accounts; Kaggle documentation describes over 3 million records and explains the seven CSV columns.
- Reuse note on Kaggle: contact the creator for commercial applications and use of the full dataset.
- Phase 1 access policy: user downloads the CSV manually after reviewing Kaggle terms. Do not commit the source data, redistributable copies, or identifying annotations.
- Expected filename: `data/raw/twcs.csv`.
- Pipeline: inbound-only sample; deduplication; local PII masking; conversation IDs from reply-parent links; blank human-label fields.

## Verification notes

This register records public dataset-card metadata and reuse notes. It does not constitute legal advice, guarantee that upstream terms will remain unchanged, or substitute for inspecting the downloaded artifact. Re-check the dataset page, license and access terms before a new release, publication or deployment. In particular, do not assume a public portfolio deployment is automatically compatible with CC BY-NC-SA 4.0. -->


## D-003 — Exclude out-of-taxonomy banking intents

- Decision: Exclude four Banking77 source labels.

- Security/fraud-related exclusions:
  - compromised_card
  - lost_or_stolen_card
  - lost_or_stolen_phone

- ATM/card-operations exclusion:
  - card_swallowed

- Rationale:
  The current taxonomy does not contain dedicated
  security/fraud or ATM-operations categories.

- Consequence:
  Do not force these examples into technical,
  complaint, billing or general labels.

  These scenarios require a future explicit
  out-of-scope and human-escalation policy.