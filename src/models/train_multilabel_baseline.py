"""Train an exploratory TF-IDF one-vs-rest multi-label intent baseline."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, hamming_loss
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MultiLabelBinarizer

from src.data.label_schema import INTENTS, parse_secondary_intents
from src.data.common import text_sha256


def train(train_path: Path, validation_path: Path, output_path: Path) -> dict:
    metrics_path = output_path.with_suffix(".metrics.json")
    if output_path.exists() or metrics_path.exists():
        raise FileExistsError(f"Model or metrics output already exists: {output_path}")

    def load(path: Path) -> list[dict[str, str]]:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            required = {"text", "primary_intent", "secondary_intents", "label_quality"}
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path} missing columns: {sorted(missing)}")
            rows = list(reader)
        if not rows:
            raise ValueError(f"Empty partition: {path}")
        for row in rows:
            if row["label_quality"] != "gold_human":
                raise ValueError("Only gold_human rows may train/evaluate this baseline")
            primary = row["primary_intent"].strip()
            if primary not in INTENTS:
                raise ValueError("Invalid primary intent")
            secondary = parse_secondary_intents(row["secondary_intents"], primary_intent=primary)
            row["_labels"] = "|".join((primary, *secondary))
            if not row["text"].strip():
                raise ValueError("Empty text in partition")
        return rows

    train_rows, validation_rows = load(train_path), load(validation_path)
    train_hashes = {text_sha256(row["text"]) for row in train_rows}
    validation_hashes = {text_sha256(row["text"]) for row in validation_rows}
    if train_hashes & validation_hashes:
        raise ValueError("Normalized text leakage detected between train and validation")
    mlb = MultiLabelBinarizer(classes=sorted(INTENTS))
    y_train = mlb.fit_transform([r["_labels"].split("|") for r in train_rows])
    y_validation = mlb.transform([r["_labels"].split("|") for r in validation_rows])
    unsupported = [mlb.classes_[i] for i in range(y_train.shape[1]) if len(set(y_train[:, i])) < 2]
    if unsupported:
        raise ValueError(f"Training data must contain positive and negative examples for every label: {unsupported}")
    estimator = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=100_000, sublinear_tf=True)),
        ("classifier", OneVsRestClassifier(LogisticRegression(max_iter=1000, class_weight="balanced"))),
    ])
    estimator.fit([r["text"] for r in train_rows], y_train)
    predictions = estimator.predict([r["text"] for r in validation_rows])
    metrics = {
        "micro_f1": float(f1_score(y_validation, predictions, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(y_validation, predictions, average="macro", zero_division=0)),
        "samples_f1": float(f1_score(y_validation, predictions, average="samples", zero_division=0)),
        "hamming_loss": float(hamming_loss(y_validation, predictions)),
        "per_label": classification_report(y_validation, predictions, target_names=list(mlb.classes_), output_dict=True, zero_division=0),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_model = output_path.with_name(output_path.name + ".tmp")
    temporary_metrics = metrics_path.with_name(metrics_path.name + ".tmp")
    if temporary_model.exists() or temporary_metrics.exists():
        raise FileExistsError("Stale temporary model or metrics output exists")
    joblib.dump({"pipeline": estimator, "classes": list(mlb.classes_)}, temporary_model)
    report = {
        "experiment": "tfidf_one_vs_rest_multilabel",
        "experimental_only": True,
        "gold_human_only": True,
        "train_rows": len(train_rows),
        "validation_rows": len(validation_rows),
        "classes": list(mlb.classes_),
        "metrics": metrics,
        "train_sha256": hashlib.sha256(train_path.read_bytes()).hexdigest(),
        "validation_sha256": hashlib.sha256(validation_path.read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256(temporary_model.read_bytes()).hexdigest(),
        "warning": "Exploratory baseline only; use a frozen independent gold test set for final claims.",
    }
    temporary_metrics.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    try:
        if output_path.exists() or metrics_path.exists():
            raise FileExistsError("Output appeared during training; refusing to overwrite")
        temporary_model.replace(output_path)
        temporary_metrics.replace(metrics_path)
    except Exception:
        temporary_model.unlink(missing_ok=True)
        temporary_metrics.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)
        raise
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(train(args.train, args.validation, args.out), indent=2))


if __name__ == "__main__":
    main()
