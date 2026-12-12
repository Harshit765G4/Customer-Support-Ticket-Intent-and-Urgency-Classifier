"""Evaluate a saved multi-label model once against the frozen test split."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import joblib
from sklearn.metrics import classification_report, f1_score, hamming_loss
from sklearn.preprocessing import MultiLabelBinarizer

from src.data.label_schema import INTENTS, parse_secondary_intents
from src.data.common import text_sha256


def evaluate(model_path: Path, split_dir: Path, output_path: Path, threshold: float = 0.5) -> dict:
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")
    manifest_path = split_dir / "manifest.json"
    test_path = split_dir / "test.csv"
    if not manifest_path.is_file() or not test_path.is_file():
        raise FileNotFoundError("Frozen test CSV and split manifest are required")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite evaluation report: {output_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("test_set_frozen") is not True or manifest.get("test_use") != "final evaluation only; no tuning or model selection":
        raise ValueError("Split manifest does not declare a frozen final test set")
    test_hash = hashlib.sha256(test_path.read_bytes()).hexdigest()
    if manifest.get("split_sha256", {}).get("test") != test_hash:
        raise ValueError("Frozen test CSV hash does not match manifest")
    with test_path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("Frozen test set is empty")
    if len({text_sha256(row.get("text", "")) for row in rows}) != len(rows):
        raise ValueError("Duplicate normalized text found in frozen test set")
    for row in rows:
        if row.get("label_quality") != "gold_human":
            raise ValueError("Test set contains non-gold labels")
    artifact = joblib.load(model_path)
    classes = list(artifact["classes"])
    if set(classes) != INTENTS:
        raise ValueError("Model classes do not match the current intent taxonomy")
    mlb = MultiLabelBinarizer(classes=classes)
    y_true = mlb.fit_transform([
        [row["primary_intent"].strip(), *parse_secondary_intents(row["secondary_intents"], primary_intent=row["primary_intent"].strip())]
        for row in rows
    ])
    scores = artifact["pipeline"].predict_proba([row["text"] for row in rows])
    y_pred = (scores >= threshold).astype(int)
    report = {
        "evaluation": "frozen_multilabel_test",
        "threshold": threshold,
        "threshold_tuned_on_test": False,
        "test_rows": len(rows),
        "test_sha256": test_hash,
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "metrics": {
            "micro_f1": float(f1_score(y_true, y_pred, average="micro", zero_division=0)),
            "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
            "samples_f1": float(f1_score(y_true, y_pred, average="samples", zero_division=0)),
            "hamming_loss": float(hamming_loss(y_true, y_pred)),
            "per_label": classification_report(y_true, y_pred, target_names=classes, output_dict=True, zero_division=0),
        },
        "experimental_only": True,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--split-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.model, args.split_dir, args.out, args.threshold), indent=2))


if __name__ == "__main__":
    main()
