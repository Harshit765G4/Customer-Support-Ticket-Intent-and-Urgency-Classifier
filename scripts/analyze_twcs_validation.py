import csv
import json
from pathlib import Path

import torch
from transformers import AutoTokenizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from src.models.multitask_distilbert import MultiTaskDistilBERT


ROOT = Path(".")
VALIDATION_FILE = ROOT / "data/processed/multitask_distilbert_v1/validation.csv"
OUTPUT_DIR = ROOT / "data/interim"

INTENT_ORDER = ["billing", "technical", "complaint", "general"]
URGENCY_ORDER = ["low", "medium", "high", "critical"]

URGENCY_ID_TO_LABEL = {
    0: "low",
    1: "medium",
    2: "high",
    3: "critical",
    -100: "unlabelled",
}

MODELS = {
    "v1": ROOT / "experiments/multitask_distilbert_v1",
    "v2": ROOT / "experiments/multitask_distilbert_v2",
    "v3": ROOT / "experiments/multitask_distilbert_v3",
}


def load_validation_rows():
    if not VALIDATION_FILE.exists():
        raise FileNotFoundError(VALIDATION_FILE)

    with VALIDATION_FILE.open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        all_rows = list(csv.DictReader(handle))

    rows = [
        row for row in all_rows
        if row["source_dataset"].strip().lower() == "twcs"
    ]

    if not rows:
        raise ValueError("No TWCS validation records found.")

    for row in rows:
        if row["intent_label"] not in INTENT_ORDER:
            raise ValueError(
                f"Unexpected intent label: {row['intent_label']}"
            )

    print(f"TWCS validation records loaded: {len(rows)}")
    return rows


def load_model(model_name, model_dir, device):
    summary_path = model_dir / "training_summary.json"

    required_files = [
        model_dir / "encoder",
        model_dir / "multitask_model.pt",
        model_dir / "labels.json",
        summary_path,
    ]

    missing = [str(path) for path in required_files if not path.exists()]

    if missing:
        raise FileNotFoundError(f"{model_name} is incomplete: {missing}")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    tokenizer = AutoTokenizer.from_pretrained(
        model_dir,
        local_files_only=True,
    )

    model = MultiTaskDistilBERT.from_pretrained(
        model_dir / "encoder",
        local_files_only=True,
    ).to(device)

    checkpoint = torch.load(
        model_dir / "multitask_model.pt",
        map_location=device,
        weights_only=True,
    )

    model.load_state_dict(checkpoint["state_dict"])
    model.eval()

    missing_urgencies = set(
        summary.get("missing_urgency_classes_in_train", [])
    )

    max_length = int(summary.get("max_length", 128))

    print(
        f"{model_name}: loaded successfully | "
        f"device={device} | max_length={max_length}"
    )

    return model, tokenizer, summary, missing_urgencies, max_length


def predict_batch(model, tokenizer, rows, missing_urgencies, max_length, device):
    predictions = []
    batch_size = 4

    for start in range(0, len(rows), batch_size):
        batch_rows = rows[start:start + batch_size]
        texts = [row["text"] for row in batch_rows]

        tokens = tokenizer(
            texts,
            truncation=True,
            padding="max_length",
            max_length=max_length,
            return_tensors="pt",
        )

        tokens = {
            key: value.to(device)
            for key, value in tokens.items()
        }

        with torch.inference_mode():
            output = model(
                input_ids=tokens["input_ids"],
                attention_mask=tokens["attention_mask"],
            )

            intent_probs = torch.softmax(
                output["intent_logits"], dim=-1
            )

            urgency_logits = output["urgency_logits"].clone()

            for index, label in enumerate(URGENCY_ORDER):
                if label in missing_urgencies:
                    urgency_logits[:, index] = -torch.inf

            urgency_probs = torch.softmax(
                urgency_logits, dim=-1
            )

        intent_probs = intent_probs.cpu().tolist()
        urgency_probs = urgency_probs.cpu().tolist()

        for intent_values, urgency_values in zip(
            intent_probs, urgency_probs
        ):
            intent_id = max(
                range(len(intent_values)),
                key=lambda index: intent_values[index],
            )

            urgency_id = max(
                range(len(urgency_values)),
                key=lambda index: urgency_values[index],
            )

            predictions.append({
                "predicted_intent": INTENT_ORDER[intent_id],
                "intent_confidence": float(intent_values[intent_id]),
                "intent_probabilities": {
                    label: float(intent_values[index])
                    for index, label in enumerate(INTENT_ORDER)
                },
                "predicted_urgency": URGENCY_ORDER[urgency_id],
                "urgency_confidence": float(urgency_values[urgency_id]),
            })

    return predictions


def calculate_metrics(rows, predictions):
    y_true = [row["intent_label"] for row in rows]
    y_pred = [item["predicted_intent"] for item in predictions]

    intent_supported = [
        label for label in INTENT_ORDER
        if label in set(y_true)
    ]

    intent_cm = confusion_matrix(
        y_true, y_pred, labels=INTENT_ORDER
    )

    intent_report = classification_report(
        y_true,
        y_pred,
        labels=intent_supported,
        target_names=intent_supported,
        zero_division=0,
    )

    intent_metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1_supported_classes": float(
            f1_score(
                y_true,
                y_pred,
                labels=intent_supported,
                average="macro",
                zero_division=0,
            )
        ),
        "confusion_matrix": intent_cm.tolist(),
        "class_order": INTENT_ORDER,
        "classification_report": intent_report,
    }

    urgency_true = []
    urgency_pred = []

    for row, prediction in zip(rows, predictions):
        urgency_id = int(row["urgency_id"])

        if urgency_id == -100:
            continue

        urgency_true.append(URGENCY_ID_TO_LABEL[urgency_id])
        urgency_pred.append(prediction["predicted_urgency"])

    urgency_supported = [
        label for label in URGENCY_ORDER
        if label in set(urgency_true)
    ]

    urgency_metrics = None

    if urgency_true:
        urgency_metrics = {
            "support": len(urgency_true),
            "accuracy": float(
                accuracy_score(urgency_true, urgency_pred)
            ),
            "macro_f1_supported_classes": float(
                f1_score(
                    urgency_true,
                    urgency_pred,
                    labels=urgency_supported,
                    average="macro",
                    zero_division=0,
                )
            ),
            "class_order": urgency_supported,
            "confusion_matrix": confusion_matrix(
                urgency_true,
                urgency_pred,
                labels=urgency_supported,
            ).tolist(),
            "classification_report": classification_report(
                urgency_true,
                urgency_pred,
                labels=urgency_supported,
                target_names=urgency_supported,
                zero_division=0,
            ),
        }

    return {
        "intent": intent_metrics,
        "urgency": urgency_metrics,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = load_validation_rows()
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    all_predictions = {}
    all_metrics = {}

    for model_name, model_dir in MODELS.items():
        print(f"\n{'=' * 60}")
        print(f"Evaluating {model_name.upper()}")
        print("=" * 60)

        model, tokenizer, summary, missing, max_length = load_model(
            model_name, model_dir, device
        )

        predictions = predict_batch(
            model,
            tokenizer,
            rows,
            missing,
            max_length,
            device,
        )

        metrics = calculate_metrics(rows, predictions)

        all_predictions[model_name] = predictions
        all_metrics[model_name] = metrics

        print("\nIntent classification:")
        print(metrics["intent"]["classification_report"])

        print("Intent confusion matrix:")
        print(json.dumps(metrics["intent"]["confusion_matrix"], indent=2))

        if metrics["urgency"]:
            print("\nUrgency classification:")
            print(metrics["urgency"]["classification_report"])

        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()

    output_csv = OUTPUT_DIR / "twcs_v1_v2_v3_validation_error_analysis.csv"
    output_json = OUTPUT_DIR / "twcs_v1_v2_v3_validation_error_analysis_summary.json"

    fields = [
        "record_id",
        "text",
        "expected_intent",
        "expected_urgency",
    ]

    for model_name in MODELS:
        fields.extend([
            f"{model_name}_predicted_intent",
            f"{model_name}_intent_confidence",
            f"{model_name}_intent_correct",
            *[
                f"{model_name}_prob_{label}"
                for label in INTENT_ORDER
            ],
            f"{model_name}_predicted_urgency",
            f"{model_name}_urgency_confidence",
            f"{model_name}_urgency_correct",
        ])

    with output_csv.open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()

        for index, row in enumerate(rows):
            urgency_id = int(row["urgency_id"])

            record = {
                "record_id": row["record_id"],
                "text": row["text"],
                "expected_intent": row["intent_label"],
                "expected_urgency": URGENCY_ID_TO_LABEL.get(
                    urgency_id, "unknown"
                ),
            }

            for model_name in MODELS:
                prediction = all_predictions[model_name][index]
                prefix = model_name

                record[f"{prefix}_predicted_intent"] = prediction["predicted_intent"]
                record[f"{prefix}_intent_confidence"] = round(
                    prediction["intent_confidence"], 6
                )
                record[f"{prefix}_intent_correct"] = (
                    prediction["predicted_intent"] == row["intent_label"]
                )

                for label in INTENT_ORDER:
                    record[f"{prefix}_prob_{label}"] = round(
                        prediction["intent_probabilities"][label], 6
                    )

                record[f"{prefix}_predicted_urgency"] = prediction["predicted_urgency"]
                record[f"{prefix}_urgency_confidence"] = round(
                    prediction["urgency_confidence"], 6
                )

                record[f"{prefix}_urgency_correct"] = (
                    prediction["predicted_urgency"]
                    == URGENCY_ID_TO_LABEL.get(urgency_id, "unknown")
                    if urgency_id != -100 else ""
                )

            writer.writerow(record)

    result = {
        "experiment": "V1_V2_V3_TWCS_record_level_error_analysis",
        "validation_source": str(VALIDATION_FILE),
        "records": len(rows),
        "validation_labels_are_gold": False,
        "models": all_metrics,
        "notes": [
            "Both models evaluated on the exact same TWCS validation records.",
            "Validation labels remain first-pass pilot annotations.",
            "No training data or model checkpoints were modified.",
            "Critical urgency remains masked because it was absent from training.",
        ],
    }

    output_json.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"\n{'=' * 60}")
    print("EVALUATION COMPLETED")
    print("=" * 60)
    print("CSV:", output_csv)
    print("Summary:", output_json)


if __name__ == "__main__":
    main()
