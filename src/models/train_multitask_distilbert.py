"""Fine-tune a shared-encoder DistilBERT on the source-harmonized experiment."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from torch.utils.data import DataLoader, Dataset

from src.models.multitask_distilbert import MultiTaskDistilBERT

INTENT_ORDER = ["billing", "technical", "complaint", "general"]
URGENCY_ORDER = ["low", "medium", "high", "critical"]
INTENT_TO_ID = {label: index for index, label in enumerate(INTENT_ORDER)}
URGENCY_TO_ID = {label: index for index, label in enumerate(URGENCY_ORDER)}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_experiment(data_dir: Path) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, Any]]:
    manifest_path = data_dir / "manifest.json"
    train_path = data_dir / "train.csv"
    validation_path = data_dir / "validation.csv"
    if not all(path.is_file() for path in (manifest_path, train_path, validation_path)):
        raise FileNotFoundError("Expected train.csv, validation.csv and manifest.json in --data-dir")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("experimental_only") is not True:
        raise ValueError("Training input must be marked experimental_only=true")
    if manifest.get("official_banking77_test_split_loaded") is not False:
        raise ValueError("Official Banking77 test split must remain unused")
    for path, key in ((train_path, "train"), (validation_path, "validation")):
        expected = manifest.get("csv_sha256", {}).get(key)
        if expected and _sha256(path) != expected:
            raise ValueError(f"{key} CSV SHA-256 does not match manifest")
    with train_path.open("r", encoding="utf-8-sig", newline="") as handle:
        train_rows = list(csv.DictReader(handle))
    with validation_path.open("r", encoding="utf-8-sig", newline="") as handle:
        validation_rows = list(csv.DictReader(handle))
    if not train_rows or not validation_rows:
        raise ValueError("Train and validation partitions must both contain rows")
    required = {"record_id", "source_dataset", "text", "text_sha256", "intent_label", "intent_id", "urgency_id", "group_id"}
    for name, rows in (("train", train_rows), ("validation", validation_rows)):
        for row in rows:
            missing = required - set(row)
            if missing:
                raise ValueError(f"{name} row is missing columns: {sorted(missing)}")
            if not row["text"].strip() or row["intent_label"] not in INTENT_TO_ID:
                raise ValueError(f"Invalid text or intent label in {name} partition")
            if int(row["intent_id"]) != INTENT_TO_ID[row["intent_label"]]:
                raise ValueError(f"Intent ID mismatch in {name} partition")
            urgency_id = int(row["urgency_id"])
            if urgency_id != -100 and not 0 <= urgency_id < len(URGENCY_ORDER):
                raise ValueError(f"Invalid urgency ID in {name} partition")
    train_ids = {row["record_id"] for row in train_rows}
    val_ids = {row["record_id"] for row in validation_rows}
    if train_ids & val_ids:
        raise ValueError("Record ID leakage between train and validation")
    train_hashes = {row["text_sha256"] for row in train_rows}
    val_hashes = {row["text_sha256"] for row in validation_rows}
    if train_hashes & val_hashes:
        raise ValueError("Text hash leakage between train and validation")
    return train_rows, validation_rows, manifest


class TicketDataset(Dataset):
    def __init__(self, rows: list[dict[str, str]], tokenizer: Any, max_length: int) -> None:
        texts = [row["text"] for row in rows]
        tokens = tokenizer(
            texts,
            truncation=True,
            padding="max_length",
            max_length=max_length,
            return_tensors="pt",
        )
        self.input_ids = tokens["input_ids"]
        self.attention_mask = tokens["attention_mask"]
        self.intent_labels = torch.tensor([int(row["intent_id"]) for row in rows], dtype=torch.long)
        self.urgency_labels = torch.tensor([int(row["urgency_id"]) for row in rows], dtype=torch.long)
        self.sources = [row["source_dataset"] for row in rows]

    def __len__(self) -> int:
        return self.input_ids.shape[0]

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        return {
            "input_ids": self.input_ids[index],
            "attention_mask": self.attention_mask[index],
            "intent_labels": self.intent_labels[index],
            "urgency_labels": self.urgency_labels[index],
        }


def _class_weights(labels: list[int], class_count: int, device: torch.device) -> torch.Tensor:
    counts = Counter(label for label in labels if label >= 0)
    weights = torch.zeros(class_count, dtype=torch.float32, device=device)
    present = [index for index in range(class_count) if counts.get(index, 0) > 0]
    if not present:
        raise ValueError("No observed labels available to compute class weights")
    total = sum(counts.values())
    for index in present:
        weights[index] = math.sqrt(total / (len(present) * counts[index]))
    weights[present] /= weights[present].mean()
    return weights


def _evaluate(model: MultiTaskDistilBERT, loader: DataLoader, rows: list[dict[str, str]], device: torch.device) -> dict[str, Any]:
    model.eval()
    intent_true: list[int] = []
    intent_pred: list[int] = []
    urgency_true_all: list[int] = []
    urgency_pred_all: list[int] = []
    row_urgency_true: list[int] = []
    row_urgency_pred: list[int] = []
    with torch.no_grad():
        for batch in loader:
            batch = {key: value.to(device) for key, value in batch.items()}
            outputs = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"])
            pred_intent = outputs["intent_logits"].argmax(dim=1).cpu().tolist()
            pred_urgency = outputs["urgency_logits"].argmax(dim=1).cpu().tolist()
            true_intent = batch["intent_labels"].cpu().tolist()
            true_urgency = batch["urgency_labels"].cpu().tolist()
            intent_true.extend(true_intent)
            intent_pred.extend(pred_intent)
            row_urgency_true.extend(true_urgency)
            row_urgency_pred.extend(pred_urgency)
            for truth, prediction in zip(true_urgency, pred_urgency, strict=True):
                if truth != -100:
                    urgency_true_all.append(truth)
                    urgency_pred_all.append(prediction)

    def _head_metrics(y_true: list[int], y_pred: list[int], labels: list[str]) -> dict[str, Any]:
        if not y_true:
            return {"support": 0, "accuracy": None, "macro_f1_supported_classes": None, "per_class": {}, "confusion_matrix": []}
        supported = sorted(set(y_true))
        report = classification_report(y_true, y_pred, labels=list(range(len(labels))), target_names=labels, output_dict=True, zero_division=0)
        matrix = confusion_matrix(y_true, y_pred, labels=list(range(len(labels))))
        return {
            "support": len(y_true),
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "macro_f1_supported_classes": float(f1_score(y_true, y_pred, labels=supported, average="macro", zero_division=0)),
            "classes_with_validation_support": [labels[index] for index in supported],
            "classes_missing_from_validation": [labels[index] for index in range(len(labels)) if index not in supported],
            "per_class": report,
            "confusion_matrix": matrix.tolist(),
        }

    result: dict[str, Any] = {
        "intent": _head_metrics(intent_true, intent_pred, INTENT_ORDER),
        "urgency": _head_metrics(urgency_true_all, urgency_pred_all, URGENCY_ORDER),
        "by_source": {},
    }
    for source in sorted({row["source_dataset"] for row in rows}):
        indexes = [index for index, row in enumerate(rows) if row["source_dataset"] == source]
        source_urgency = [
            (row_urgency_true[index], row_urgency_pred[index])
            for index in indexes
            if row_urgency_true[index] != -100
        ]
        result["by_source"][source] = {
            "rows": len(indexes),
            "intent": _head_metrics(
                [intent_true[index] for index in indexes],
                [intent_pred[index] for index in indexes],
                INTENT_ORDER,
            ),
            "urgency": _head_metrics(
                [pair[0] for pair in source_urgency],
                [pair[1] for pair in source_urgency],
                URGENCY_ORDER,
            ),
        }
    return result


def train(
    data_dir: Path,
    output_dir: Path,
    *,
    model_name: str = "distilbert-base-uncased",
    epochs: int = 3,
    batch_size: int = 4,
    max_length: int = 128,
    learning_rate: float = 2e-5,
    gradient_accumulation_steps: int = 4,
    seed: int = 42,
    local_files_only: bool = False,
) -> dict[str, Any]:
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    if epochs < 1 or batch_size < 1 or max_length < 8 or gradient_accumulation_steps < 1:
        raise ValueError("epochs, batch_size, gradient_accumulation_steps must be positive and max_length >= 8")
    try:
        from transformers import AutoTokenizer
    except ImportError as exc:  # pragma: no cover - tested in optional-dependency environment
        raise ImportError("Install ML dependencies with: pip install -r requirements-ml.txt") from exc

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    train_rows, validation_rows, dataset_manifest = _read_experiment(data_dir)
    train_intents = [INTENT_TO_ID[row["intent_label"]] for row in train_rows]
    train_urgencies = [int(row["urgency_id"]) for row in train_rows]
    observed_urgencies = {label for label in train_urgencies if label != -100}
    if len(set(train_intents)) != 4:
        raise ValueError("Training partition must contain all four intent classes; check TWCS complaint coverage")
    if not observed_urgencies:
        raise ValueError("No observed urgency labels available for urgency-head training")

    tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=local_files_only)
    train_dataset = TicketDataset(train_rows, tokenizer, max_length)
    validation_dataset = TicketDataset(validation_rows, tokenizer, max_length)
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    validation_loader = DataLoader(validation_dataset, batch_size=batch_size, shuffle=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = MultiTaskDistilBERT.from_pretrained(model_name, local_files_only=local_files_only).to(device)
    intent_weights = _class_weights(train_intents, len(INTENT_ORDER), device)
    urgency_weights = _class_weights(train_urgencies, len(URGENCY_ORDER), device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
    scaler = torch.cuda.amp.GradScaler(enabled=device.type == "cuda")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=output_dir.name + ".tmp.", dir=output_dir.parent))
    history: list[dict[str, Any]] = []
    best_score = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    try:
        for epoch in range(epochs):
            model.train()
            optimizer.zero_grad(set_to_none=True)
            running_loss = 0.0
            batches = 0
            for step, batch in enumerate(train_loader, start=1):
                batch = {key: value.to(device) for key, value in batch.items()}
                accumulation_window_start = ((step - 1) // gradient_accumulation_steps) * gradient_accumulation_steps
                accumulation_window_size = min(gradient_accumulation_steps, len(train_loader) - accumulation_window_start)
                with torch.cuda.amp.autocast(enabled=device.type == "cuda"):
                    outputs = model(
                        input_ids=batch["input_ids"],
                        attention_mask=batch["attention_mask"],
                        intent_labels=batch["intent_labels"],
                        urgency_labels=batch["urgency_labels"],
                        intent_class_weights=intent_weights,
                        urgency_class_weights=urgency_weights,
                    )
                    loss = outputs["loss"]
                    if loss is None:
                        raise RuntimeError("Batch contains no observed task labels")
                    scaled_loss = loss / accumulation_window_size
                scaler.scale(scaled_loss).backward()
                if step % gradient_accumulation_steps == 0 or step == len(train_loader):
                    scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                    scaler.step(optimizer)
                    scaler.update()
                    optimizer.zero_grad(set_to_none=True)
                running_loss += float(loss.detach().cpu())
                batches += 1

            validation_metrics = _evaluate(model, validation_loader, validation_rows, device)
            intent_f1 = validation_metrics["intent"]["macro_f1_supported_classes"] or 0.0
            urgency_f1 = validation_metrics["urgency"]["macro_f1_supported_classes"] or 0.0
            # Intent gets equal task importance while urgency is evaluated only where present.
            score = (intent_f1 + urgency_f1) / 2.0
            history.append({
                "epoch": epoch + 1,
                "mean_training_loss": running_loss / max(batches, 1),
                "validation": validation_metrics,
                "selection_score_mean_task_macro_f1": score,
            })
            print(json.dumps({
                "epoch": epoch + 1,
                "mean_training_loss": running_loss / max(batches, 1),
                "validation_intent_macro_f1_supported": intent_f1,
                "validation_urgency_macro_f1_supported": urgency_f1,
                "selection_score_mean_task_macro_f1": score,
                "device": str(device),
            }), flush=True)
            if score > best_score:
                best_score = score
                best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}

        if best_state is None:
            raise RuntimeError("Training completed without a best checkpoint")
        model.load_state_dict(best_state)
        model.encoder.save_pretrained(temp_dir / "encoder")
        tokenizer.save_pretrained(temp_dir)
        torch.save({"state_dict": best_state}, temp_dir / "multitask_model.pt")
        (temp_dir / "labels.json").write_text(json.dumps({"intent_order": INTENT_ORDER, "urgency_order": URGENCY_ORDER}, indent=2) + "\n", encoding="utf-8")
        summary = {
            "experiment": "experimental_multitask_distilbert",
            "experimental_only": True,
            "model_name": model_name,
            "device": str(device),
            "epochs_requested": epochs,
            "best_selection_score_mean_task_macro_f1": best_score,
            "batch_size": batch_size,
            "max_length": max_length,
            "learning_rate": learning_rate,
            "gradient_accumulation_steps": gradient_accumulation_steps,
            "train_rows": len(train_rows),
            "validation_rows": len(validation_rows),
            "train_intent_counts": dict(Counter(row["intent_label"] for row in train_rows)),
            "train_urgency_counts": dict(Counter(row["urgency_label"] for row in train_rows if int(row["urgency_id"]) != -100)),
            "missing_urgency_classes_in_train": [label for index, label in enumerate(URGENCY_ORDER) if index not in observed_urgencies],
            "validation_history": history,
            "dataset_manifest": str(data_dir / "manifest.json"),
            "dataset_manifest_sha256": _sha256(data_dir / "manifest.json"),
            "warnings": [
                "This model is experimental because its inputs include provisional Banking77 mappings and first-pass TWCS pilot labels.",
                "There are no critical urgency training labels; the critical urgency output is not learned or validated.",
                "Validation performance must be inspected separately by source and must not be treated as production or gold-set performance.",
            ],
        }
        (temp_dir / "training_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_dir, output_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    print(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed/multitask_distilbert_v1"))
    parser.add_argument("--out-dir", type=Path, default=Path("experiments/multitask_distilbert_v1"))
    parser.add_argument("--model-name", default="distilbert-base-uncased")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--local-files-only", action="store_true")
    args = parser.parse_args()
    train(args.data_dir, args.out_dir, model_name=args.model_name, epochs=args.epochs, batch_size=args.batch_size, max_length=args.max_length, learning_rate=args.learning_rate, gradient_accumulation_steps=args.gradient_accumulation_steps, seed=args.seed, local_files_only=args.local_files_only)


if __name__ == "__main__":
    main()
