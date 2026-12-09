# Multi-task DistilBERT — experimental implementation

This increment prepares the original project architecture: one shared DistilBERT encoder, a four-class intent head, and a four-class urgency head. It is an experimental model path, not a production or gold-label result.

## Data sources and honest limits

- **Banking77:** the existing fixed train/validation split contributes only `billing`, `technical`, and `general` intent candidate labels. Its canonical `intent` remains blank, its candidate status remains experimental, and its urgency target is `-100` (ignored by the urgency loss).
- **TWCS pilot:** only rows with `annotation_status=completed` from the first-pass `annotator_1_final.csv` are used. These provide the missing `complaint` examples and low/medium/high urgency labels. They remain first-pass pilot annotations, not adjudicated gold.
- `needs_context` rows are excluded. No urgency label is inferred for Banking77. No critical urgency label is fabricated.
- TWCS is split by `conversation_id` using `StratifiedGroupKFold`. Banking77 retains its existing train/validation split. The builder checks exact/normalized text hash overlap between the combined partitions.
- Metrics must be reported overall and separately by source. Banking77 and TWCS differ in domain and label provenance.

The initial pilot is small: its first-pass completed labels contain 13 billing, 31 technical, 48 complaint and 45 general intent examples; urgency contains 51 low, 69 medium, 17 high and no critical examples. Therefore complaint and billing support are sparse, and critical urgency cannot be learned or evaluated in this experiment.

## Build the source-harmonized files

Run from the repository root. The local project must contain the existing Banking77 candidate split and the first-pass TWCS file at `data/interim/annotator_1_final.csv`.

```powershell
python -m src.data.build_multitask_dataset --twcs-annotations data/interim/annotator_1_final.csv --out-dir data/processed/multitask_distilbert_v1
```

The builder creates `train.csv`, `validation.csv`, and `manifest.json`. It is write-once: use a new output directory for a new run. The script does not read the official Banking77 test split.

## Install ML dependencies

The core test/development environment is separate from the model-training dependencies. Install a PyTorch build appropriate for your Windows / NVIDIA driver using the official selector at <https://pytorch.org/get-started/locally/>. Then install:

```powershell
pip install -r requirements-ml.txt
```

`requirements-ml.txt` intentionally does not replace an existing CUDA-enabled PyTorch installation.

## Train

The defaults are deliberately small for a GTX 1650 4 GB: batch size 4, sequence length 128, gradient accumulation 4, three epochs. Run:

```powershell
python -m src.models.train_multitask_distilbert --data-dir data/processed/multitask_distilbert_v1 --out-dir experiments/multitask_distilbert_v1 --epochs 3 --batch-size 4 --max-length 128 --gradient-accumulation-steps 4
```

The model uses separate masked cross-entropy losses. A row with `urgency_id=-100` contributes to intent loss but not urgency loss. Training uses square-root inverse-frequency class weights computed from the training partition only. The best epoch is selected by the mean of the validation macro-F1 values for the supported intent and urgency classes.

If memory is insufficient, first lower `--batch-size` to 2 and increase gradient accumulation to 8. Do not increase max length before the run fits reliably.

## Predict

After a successful training run:

```powershell
python -m src.serving.predict_multitask_distilbert --model-dir experiments/multitask_distilbert_v1 --text "I was charged twice for my subscription and need a refund."
```

The serving output deliberately requires review because thresholds have not been calibrated and labels remain experimental. Any urgency class absent from training is masked from the model's output distribution; with the current pilot, `critical` will be unavailable rather than guessed.

## Evaluation / reporting rules

- Use only the project train and validation partitions for this stage.
- Do not load or report the official Banking77 test split as part of this experiment.
- Report `classes_missing_from_validation` and per-class support. A missing class must not silently disappear from the report.
- Report Banking77 and TWCS metrics separately; do not present mixed-source metrics as external generalization.
- Do not treat provisional Banking77 mapping or first-pass TWCS annotations as gold labels.
- Do not claim a learned/calibrated critical urgency detector; no critical labels exist in this pilot.
