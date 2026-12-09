"""Train exploratory TF-IDF baselines on the explicit Banking77 candidate split.

This module consumes only the train/validation split produced by
src.data.split_banking77_experimental. It never opens the official test split
and does not treat candidate labels as approved training labels.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

LABEL_FIELD = "intent_experimental_candidate"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _validate_split(split_dir: Path) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, Any]]:
    manifest_path = split_dir / "manifest.json"
    train_path = split_dir / "train.csv"
    validation_path = split_dir / "validation.csv"
    for required in (manifest_path, train_path, validation_path):
        if not required.is_file():
            raise FileNotFoundError(f"Required experimental split artifact missing: {required}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("experimental_only") is not True:
        raise ValueError("Split manifest is not marked experimental_only=true.")
    if manifest.get("activation_status") != "not_approved_for_training":
        raise ValueError("Split manifest does not preserve candidate-only activation status.")
    if manifest.get("training_label_field") != LABEL_FIELD:
        raise ValueError(f"Training label field must be {LABEL_FIELD!r}.")
    if manifest.get("official_test_split_loaded") is not False:
        raise ValueError("Official Banking77 test split must not be loaded for this baseline.")
    if manifest.get("upstream_split_used") != "train_only":
        raise ValueError("Only the upstream Banking77 train split may be used here.")

    if _sha256_file(train_path) != manifest.get("train_csv_sha256"):
        raise ValueError("Train CSV SHA-256 does not match the split manifest.")
    if _sha256_file(validation_path) != manifest.get("validation_csv_sha256"):
        raise ValueError("Validation CSV SHA-256 does not match the split manifest.")

    train_rows = _read_rows(train_path)
    validation_rows = _read_rows(validation_path)
    if not train_rows or not validation_rows:
        raise ValueError("Train and validation partitions must both contain rows.")

    train_ids = {row.get("record_id", "") for row in train_rows}
    validation_ids = {row.get("record_id", "") for row in validation_rows}
    if "" in train_ids or "" in validation_ids:
        raise ValueError("Every split row must have a record_id.")
    if len(train_ids) != len(train_rows) or len(validation_ids) != len(validation_rows):
        raise ValueError("Duplicate record IDs found within a split.")
    if train_ids & validation_ids:
        raise ValueError("Record ID leakage detected between train and validation.")

    train_hashes = {row.get("masked_text_sha256", "") for row in train_rows}
    validation_hashes = {row.get("masked_text_sha256", "") for row in validation_rows}
    if "" in train_hashes or "" in validation_hashes:
        raise ValueError("Every split row must have a masked_text_sha256.")
    if len(train_hashes) != len(train_rows) or len(validation_hashes) != len(validation_rows):
        raise ValueError("Duplicate text hashes found within a split.")
    if train_hashes & validation_hashes:
        raise ValueError("Exact-text leakage detected between train and validation.")

    for partition_name, partition in (("train", train_rows), ("validation", validation_rows)):
        for row in partition:
            if not row.get("text", "").strip():
                raise ValueError(f"Empty text found in {partition_name} split.")
            if not row.get(LABEL_FIELD, "").strip():
                raise ValueError(f"Missing experimental candidate label in {partition_name} split.")
            if row.get("intent", "") != "":
                raise ValueError("Canonical intent field must remain blank in candidate experiments.")
            if row.get("training_eligible", "").lower() != "false":
                raise ValueError("Candidate experiment must not set training_eligible=true.")
            if row.get("intent_mapping_status") != "candidate_provisional":
                raise ValueError("Only candidate_provisional rows may enter the baseline.")

    y_train = {row[LABEL_FIELD] for row in train_rows}
    y_validation = {row[LABEL_FIELD] for row in validation_rows}
    if y_train != y_validation:
        raise ValueError(
            "Train and validation do not contain the same candidate intent classes: "
            f"train={sorted(y_train)}, validation={sorted(y_validation)}."
        )

    return train_rows, validation_rows, manifest


def _confusion_matrix_csv(path: Path, matrix: Any, classes: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["true_label", *[f"predicted_{label}" for label in classes]])
        for label, values in zip(classes, matrix, strict=True):
            writer.writerow([label, *[int(value) for value in values]])


def train_baselines(split_dir: Path | str, output_dir: Path | str) -> dict[str, Any]:
    """Fit Logistic Regression and Linear SVM; evaluate on validation only."""
    split_dir = Path(split_dir)
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")

    train_rows, validation_rows, manifest = _validate_split(split_dir)
    x_train = [row["text"] for row in train_rows]
    y_train = [row[LABEL_FIELD] for row in train_rows]
    x_validation = [row["text"] for row in validation_rows]
    y_validation = [row[LABEL_FIELD] for row in validation_rows]
    classes = sorted(set(y_train))

    models = {
        "tfidf_logistic_regression": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        ),
        "tfidf_linear_svm": LinearSVC(class_weight="balanced"),
    }

    temporary_dir = output_dir.with_name(output_dir.name + ".tmp")
    if temporary_dir.exists():
        raise FileExistsError(f"Stale temporary output exists: {temporary_dir}")
    temporary_dir.mkdir(parents=True)

    results: dict[str, Any] = {
        "experiment_type": "exploratory_banking77_candidate_baselines",
        "experimental_only": True,
        "mapping_version": manifest["mapping_version"],
        "activation_status": "not_approved_for_training",
        "training_label_field": LABEL_FIELD,
        "upstream_split_used": "train_only",
        "official_test_split_loaded": False,
        "validation_metrics": {},
    }

    try:
        for model_name, classifier in models.items():
            pipeline = Pipeline(
                steps=[
                    (
                        "tfidf",
                        TfidfVectorizer(
                            ngram_range=(1, 2),
                            min_df=1,
                            max_features=100_000,
                            sublinear_tf=True,
                        ),
                    ),
                    ("classifier", classifier),
                ]
            )
            pipeline.fit(x_train, y_train)
            predictions = pipeline.predict(x_validation)

            precision, recall, f1, _ = precision_recall_fscore_support(
                y_validation,
                predictions,
                labels=classes,
                average="macro",
                zero_division=0,
            )
            report = classification_report(
                y_validation,
                predictions,
                labels=classes,
                target_names=classes,
                output_dict=True,
                zero_division=0,
            )
            matrix = confusion_matrix(y_validation, predictions, labels=classes)

            results["validation_metrics"][model_name] = {
                "accuracy": float(accuracy_score(y_validation, predictions)),
                "macro_precision": float(precision),
                "macro_recall": float(recall),
                "macro_f1": float(f1),
                "per_class": report,
            }
            joblib.dump(pipeline, temporary_dir / f"{model_name}.joblib")
            _confusion_matrix_csv(
                temporary_dir / f"{model_name}_confusion_matrix.csv",
                matrix,
                classes,
            )

        results["classes"] = classes
        results["train_rows"] = len(train_rows)
        results["validation_rows"] = len(validation_rows)
        results["train_csv_sha256"] = _sha256_file(split_dir / "train.csv")
        results["validation_csv_sha256"] = _sha256_file(split_dir / "validation.csv")
        results["split_manifest_sha256"] = _sha256_file(split_dir / "manifest.json")
        results["warning"] = (
            "These are exploratory results on candidate Banking77 mappings, not "
            "approved-label or final model metrics. Banking77 contains no complaint "
            "class; out-of-domain evaluation is still required."
        )
        (temporary_dir / "results.json").write_text(
            json.dumps(results, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_dir, output_dir)
    except Exception:
        shutil.rmtree(temporary_dir, ignore_errors=True)
        raise

    print(json.dumps(results, indent=2))
    print("\nExploratory TF-IDF baselines trained and evaluated on validation only.")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    train_baselines(args.split_dir, args.out_dir)


if __name__ == "__main__":
    main()
