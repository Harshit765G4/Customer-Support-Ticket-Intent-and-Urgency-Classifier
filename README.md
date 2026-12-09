# Customer Support Ticket Intent Classifier — Phase 1

A production-minded portfolio project for support-ticket intent classification, urgency triage, calibrated confidence, and human-review routing.

**Current status:** Phase 1 data audit and pipeline scaffold. No model has been trained. No test set has been evaluated. The provisional Banking77 map covers 73 of 77 source intent types (40 mapped to billing, 28 to general, 5 to technical); this is a count of source label types, not dataset rows.

## What Phase 1 establishes

- Four primary intents: `billing`, `technical`, `complaint`, `general`.
- Four ordered urgency levels: `low`, `medium`, `high`, `critical`.
- Department is a deterministic mapping from intent for the initial routing policy.
- Banking77 is treated as a silver-label source after transparent coarse mapping.
- Customer Support on Twitter (TWCS) is used to build a manually annotated gold corpus.
- Conversation-level grouping, PII masking, duplicate detection, annotation agreement, and frozen test split protection are included.

## Important data caveats

1. Banking77 has 77 fine-grained banking intents, not our four classes. `configs/banking77_mapping.json` documents the coarsening. Four security/ATM-sensitive intents are explicitly excluded. The map is provisional and must be sample-reviewed before training. **No Banking77 labels are mapped to complaint**, because the source taxonomy does not provide complaint labels.
2. TWCS is licensed CC BY-NC-SA 4.0 on its Kaggle page. Review its terms, attribution and commercial-use restrictions before reuse. The pipeline does not download it automatically and does not permit raw data to be committed.
3. TWCS dates mostly from 2017 and is platform/domain biased. It should not be treated as a representative sample of modern omnichannel support tickets.
4. PII masking is best-effort defense-in-depth, not guaranteed anonymization. Review samples manually before sharing or using them outside your machine.

## Repository layout

```text
configs/
  labels.json                 # canonical taxonomy, urgency order, routing policy
  banking77_mapping.json     # explicit source-label mapping and exclusions
src/data/
  common.py                  # PII masking, duplicate keys, review hints
  prepare_banking77.py       # loads only BANKING77 train split
  prepare_twcs.py            # inbound-only TWCS sampling and annotation queue
  validate_annotations.py    # label validation and inter-annotator agreement
  split_gold.py              # conversation-group-aware frozen split

data/
  raw/                       # local source data; ignored by Git
  interim/                   # local exports/annotation queues; ignored by Git
  processed/                 # local finalized splits; ignored by Git
docs/
  annotation_guidelines.md
  data_card.md
  decisions.md
experiments/
  CHANGELOG.md
tests/
```

## Local setup — Windows PowerShell

Python 3.10+ is required. Python 3.11 is a sensible default for ML ecosystem compatibility.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use this for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Run the tests from the repository root:

```powershell
python -m pytest
```

## Step A — Prepare Banking77 silver labels

The script uses Hugging Face `datasets` to load only `PolyAI/banking77`'s `train` split at the revision recorded in the mapping file. It does **not** request the upstream `test` split.

```powershell
python -m src.data.prepare_banking77
```

Outputs (local and Git-ignored):

- `data/interim/banking77_train_silver.csv`
- `data/interim/banking77_train_silver.audit.json`

Inspect the audit for rows seen/exported/excluded and mapped class counts. Check that `complaint` is absent from this silver export. That is expected, not a bug.

To use a different source revision, pass `--revision <commit-hash>` and record the reason in `experiments/CHANGELOG.md`. Do not silently update the pinned revision.

## Step B — Obtain and prepare Customer Support on Twitter

The dataset is not downloaded by code because access and reuse are subject to the Kaggle listing and its license. Review the Kaggle page and dataset terms yourself, download `twcs.csv`, then place it here:

```text
data/raw/twcs.csv
```

The expected columns are:

- `tweet_id`
- `author_id`
- `inbound`
- `created_at`
- `text`
- `response_tweet_id`
- `in_response_to_tweet_id`

Create the first 200-message pilot queue:

```powershell
python -m src.data.prepare_twcs --sample-size 200 --seed 42 --out data/interim/twcs_pilot_200.csv
```

When the pilot rubric and class distribution have been reviewed, prepare the larger annotation sample:

```powershell
python -m src.data.prepare_twcs --sample-size 2000 --seed 42 --out data/interim/twcs_gold_candidate_2000.csv
```

The script:

- scans all rows to create an indexed SQLite parent-link table;
- keeps only inbound customer messages for sampling;
- deduplicates inbound text using normalized hashes;
- uses reservoir sampling with a fixed seed;
- derives conversation IDs by following `in_response_to_tweet_id` links;
- masks common identifiers and adds review flags;
- exports blank human annotation fields and does **not** assign intent or urgency automatically.

Review the `.audit.json` file after each run. It reports dataset counts, sample size and observed PII mask categories. The temporary SQLite database is deleted after the run.

## Step C — Assisted human annotation

Read `docs/annotation_guidelines.md` before annotating. The CSV contains separate columns for:

- Annotator 1 and Annotator 2 labels;
- optional AI-assist candidates and rationale;
- adjudicated gold intent and urgency;
- secondary-intent notes for a later multi-label experiment.

Recommended sequence:

1. Label the first 200 rows using the guideline.
2. For assisted annotation, use AI suggestions only in `ai_assist_*` fields. Human annotators must independently verify or reject them. An AI suggestion is not a gold label and must never be counted as a second human annotator.
3. Have a second human independently label at least 20% if available. If not available, leave Annotator 2 blank and report this limitation.
4. Adjudicate disagreement into `adjudicated_intent` and `adjudicated_urgency`.
5. Run validation:

```powershell
python -m src.data.validate_annotations data/interim/twcs_pilot_200.csv
```

Once all rows are adjudicated:

```powershell
python -m src.data.validate_annotations data/interim/twcs_gold_candidate_2000.csv --require-adjudicated --out data/interim/annotation_audit.json
```

Before combining silver and gold exports, audit exact and near-duplicate cross-source examples:

```powershell
python -m src.data.audit_near_duplicates data/interim/banking77_train_silver.csv data/interim/twcs_gold_candidate_2000.csv --threshold 0.90 --out data/interim/cross_source_duplicate_audit.json
```

This flags exact normalized duplicates and character n-gram near-duplicates for manual review; it never deletes records automatically. Resolve duplicates before building any combined dataset or split.

The tool reports class distributions and inter-annotator agreement where independent labels exist. Cohen's kappa is not computed when there are no paired annotations. Urgency uses quadratic-weighted kappa with the declared low-to-critical order.

Export the canonical gold-only file (the AI-assist fields are excluded):

```powershell
python -m src.data.finalize_annotations data/interim/twcs_gold_candidate_2000.csv --out data/interim/twcs_gold_human.csv
```

## Step D — Create the frozen gold split (not for the pilot)

Only after the gold dataset is complete, adjudicated and validated:

```powershell
python -m src.data.split_gold data/interim/twcs_gold_human.csv --out-dir data/processed/gold_split_v1 --seed 42
```

The splitter accepts only the finalized `gold_human` export. It uses `StratifiedGroupKFold` with `conversation_id` as the group, so related messages cannot cross partitions. It requires adequate distinct conversation groups per intent and all intent classes in each split. It also reports urgency distributions so any skew is visible.

It writes `train.csv`, `validation.csv`, `test.csv`, and `manifest.json` with SHA-256 checksums. The output directory is write-once: the script refuses to overwrite a non-empty directory. Do not open or use `test.csv` until the final evaluation phase. Model selection, calibration, threshold tuning, error analysis, and development decisions must use training/validation only.

## Data and privacy rules

- Never commit `data/raw`, `data/interim`, or `data/processed` files.
- Do not upload original source text to a public repository, issue tracker, or demo.
- Inspect PII-masked samples manually. Names, contextual identifiers, and unusual formats may evade regex masking.
- Do not use author IDs, brand identifiers, or timestamps as model input.
- Keep original source text and all annotation exports private unless the license and privacy review permit sharing.
- Preserve source, revision, license, mapping version and label quality metadata.

## Phase 1 acceptance criteria

- [ ] Dataset source versions/licenses recorded.
- [ ] Banking77 mapping reviewed; security exclusions and no-complaint limitation accepted.
- [ ] TWCS file schema validated and raw file kept local.
- [ ] 200-message annotation pilot completed.
- [ ] Intent and urgency guidelines reviewed using pilot disagreements.
- [ ] PII masking and duplicate checks inspected manually.
- [ ] Annotation audit completed; class and urgency distributions assessed.
- [ ] Final gold set adjudicated and group-aware split frozen with hashes.
- [ ] Data card and decision log updated.

**Do not start baselines or model training until these criteria are satisfied.**
