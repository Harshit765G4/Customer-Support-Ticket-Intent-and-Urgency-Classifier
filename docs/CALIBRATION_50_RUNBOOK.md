# Stage 1 — 50-ticket blind annotation calibration

**Guideline version:** 2.0.0  
**Purpose:** Measure inter-annotator agreement under one shared, current annotation policy.  
**Status:** Prepared; requires the local TWCS raw file and two independent human annotators.

## Why this is a fresh sample

The existing 200-record TWCS pilot is not suitable as the fresh v2.0.0 calibration sample:
- Annotator 1 already labelled all 200 records under the previous guideline version.
- The historical 50-record overlap has only 35 valid paired records and was annotated before v2.0.0.
- The old blind 50-record workbook is a same-annotator self-relabel. It measures intra-annotator consistency, not independent inter-annotator agreement.

The calibration builder therefore requires a fresh unlabelled TWCS candidate pool and the prior pilot file. It excludes prior pilot ticket IDs, conversation IDs, and normalized text duplicates. It also keeps at most one message per conversation in the new sample.

## Prerequisites

1. Work on stage1/label-guidelines-2026-12-24.
2. Have the original TWCS source file at data/raw/twcs.csv, obtained and retained under the dataset's applicable terms.
3. Locate the previous 200-row Annotator 1 pilot CSV (the file reported as annotator_1_final.csv). Do not use the AI-assisted v2/v3 candidate files as the prior-pilot input.
4. Have two human reviewers who can annotate independently. They must not discuss records or view each other's decisions.

The raw source file and all generated ticket data remain local and are not committed to Git.

## Step 1 — Build a fresh unlabelled candidate pool

From the repository root in PowerShell:

~~~powershell
$Pool = "data/interim/twcs_guideline_v2_candidate_pool_seed20261224.csv"
python -m src.data.prepare_twcs --input "data/raw/twcs.csv" --out $Pool --sample-size 5000 --seed 20261224
~~~

This uses the existing inbound-only TWCS preparation pipeline, exact-text de-duplication, conversation identifiers and PII masking. Keep the adjacent .audit.json file with the pool.

## Step 2 — Locate the prior pilot file

List candidate paths:

~~~powershell
Get-ChildItem -Path "data" -Recurse -File -Filter "annotator_1_final.csv" | Select-Object -ExpandProperty FullName
~~~

Set $Pilot to the actual 200-row first-pass pilot file. Check its row count and columns before proceeding. It should contain ticket_id, conversation_id and text. Do not use a candidate-revision CSV.

~~~powershell
$Pilot = "REPLACE_WITH_ACTUAL_PATH_TO_annotator_1_final.csv"
~~~

## Step 3 — Build the two blind workbooks

Choose a new output directory; the tool refuses to overwrite an existing one.

~~~powershell
$Output = "data/interim/twcs_guideline_v2_calibration_50_seed20261224"
python -m src.data.build_guideline_calibration --pool $Pool --pilot $Pilot --out-dir $Output --size 50 --seed 20261224
~~~

Expected structure:

~~~text
twcs_guideline_v2_calibration_50_seed20261224/
├── annotator_1/
│   ├── annotator_1.csv
│   ├── annotation_guidelines.md
│   └── READ_ME_FIRST.md
├── annotator_2/
│   ├── annotator_2.csv
│   ├── annotation_guidelines.md
│   └── READ_ME_FIRST.md
└── admin/
    ├── calibration_master.csv
    └── selection_manifest.json
~~~

Only distribute the contents of annotator_1/ to Reviewer 1 and the contents of annotator_2/ to Reviewer 2. Do not share the admin/ folder with reviewers. Both workbooks contain the same 50 ticket IDs in independently shuffled orders, with labels and AI suggestions blank.

**Privacy gate:** The builder masks common PII patterns plus the previously identified role-linked driver-name and vehicle-identifier patterns. This is pattern-based masking, not certified de-identification. Inspect the 50 messages for residual personal or confidential information before distributing them. Do not commit the workbooks or ticket text to Git.

## Step 4 — Merge only after both reviewers return their own workbooks

Do not edit the source master or either original returned workbook. Copy each returned CSV into its corresponding annotator folder, preserving a read-only copy of the original return.

~~~powershell
$Admin = Join-Path $Output "admin"
python -m src.data.annotation merge-human (Join-Path $Admin "calibration_master.csv") --annotator1 (Join-Path $Output "annotator_1/annotator_1.csv") --annotator2 (Join-Path $Output "annotator_2/annotator_2.csv") --out (Join-Path $Admin "calibration_merged.csv")
~~~

## Step 5 — Build the adjudication queue and calculate agreement

~~~powershell
python -m src.data.build_adjudication_queue --input (Join-Path $Admin "calibration_merged.csv") --out (Join-Path $Admin "calibration_adjudication_queue.csv")
python -m src.data.validate_annotations (Join-Path $Admin "calibration_adjudication_queue.csv") --out (Join-Path $Admin "agreement_report.json")
~~~

The validator reports the number of valid independent pairs, intent Cohen's kappa, and urgency quadratic-weighted kappa. Report actual valid-pair counts, not merely the 50 selected records. A kappa of null is not a pass; it means the statistic is undefined for the observed labels.

## Acceptance and interpretation

- Intent Cohen's kappa target: **at least 0.70**.
- Urgency quadratic-weighted kappa target: **at least 0.70**.
- Inspect confusion patterns, per-label support, scope decisions and disagreement examples.
- If either target is missed or undefined, hold Stage 1 acceptance, review disagreement reasons, update the guidelines only with a dated decision-log entry, and run a new independent sample.
- Never revise labels to make agreement or model metrics look better.
- This is an annotation calibration exercise, not a model test set and not evidence that Critical recall is measurable. Critical recall remains not measurable without genuine adjudicated Critical examples.

## Privacy and data-governance reminders

- Do not commit raw TWCS, pilot CSVs, returned workbooks, merged annotations, the calibration master, or ticket text to Git.
- Keep the selection manifest and reviewer files in the local, access-controlled project directory.
- Preserve the source and pilot files unchanged.
- Do not treat AI suggestions, source dataset labels or previous annotations as the new reviewers' gold labels.
