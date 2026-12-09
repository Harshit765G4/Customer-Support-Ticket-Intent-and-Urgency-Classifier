import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from src.data.common import text_sha256
from src.data.label_mapping import load_mapping_config, map_source_intent
from src.data.split_banking77_experimental import split_experimental_export
from src.data.validate_banking77_export import validate_export
from src.models.train_tfidf_baselines import train_baselines


def build_candidate_export(tmp_path: Path, *, experimental_enabled: bool = True) -> Path:
    config = load_mapping_config()
    source = config["sources"]["banking77"]
    labels = ["Refund_not_showing_up", "activate_my_card"]
    rows = []

    for label in labels:
        mapping = map_source_intent("banking77", label)
        for index in range(4):
            text = f"{label.replace('_', ' ')} request example number {index}"
            candidate = mapping["canonical_intent"] or ""
            rows.append({
                "record_id": f"banking77_test_{label}_{index}",
                "source_dataset": "banking77",
                "source_version": "test-revision",
                "text": text,
                "intent": "",
                "intent_candidate": candidate,
                "intent_experimental_candidate": (
                    candidate if experimental_enabled else ""
                ),
                "intent_mapping_status": mapping["mapping_status"],
                "mapping_version": source["mapping_version"],
                "urgency": "",
                "urgency_mapping_status": mapping["urgency_mapping_status"],
                "training_eligible": "false",
                "source_split": "train_only",
                "masked_text_sha256": text_sha256(text),
                "source_label": label,
            })

    csv_path = tmp_path / "banking77_export.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    audit = {
        "revision": "test-revision",
        "loaded_split": "train",
        "official_test_split_loaded": False,
        "activation_status": "not_approved_for_training",
        "mapping_version": source["mapping_version"],
        "rows_exported": len(rows),
        "training_eligible_rows": 0,
        "mapping_status_counts": dict(Counter(row["intent_mapping_status"] for row in rows)),
        "experimental_candidate_label_use_enabled": experimental_enabled,
        "experimental_candidate_rows": len(rows) if experimental_enabled else 0,
        "experimental_candidate_intent_counts": (
            dict(Counter(row["intent_experimental_candidate"] for row in rows))
            if experimental_enabled else {}
        ),
    }
    csv_path.with_suffix(".audit.json").write_text(
        json.dumps(audit, indent=2),
        encoding="utf-8",
    )
    return csv_path


def test_validator_accepts_well_formed_candidate_export(tmp_path):
    csv_path = build_candidate_export(tmp_path)

    report = validate_export(csv_path)

    assert report["valid"] is True
    assert report["rows_validated"] == 8
    assert report["experimental_candidate_labels_enabled"] is True
    assert report["training_eligible_rows"] == 0


def test_validator_rejects_unapproved_intent_or_eligibility(tmp_path):
    csv_path = build_candidate_export(tmp_path)
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
        fieldnames = list(rows[0])
    rows[0]["training_eligible"] = "true"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(ValueError, match="training_eligible must remain false"):
        validate_export(csv_path)


def test_experimental_split_is_stratified_and_write_once(tmp_path):
    csv_path = build_candidate_export(tmp_path)
    output_dir = tmp_path / "split_v1"

    manifest = split_experimental_export(
        csv_path,
        output_dir,
        validation_size=0.25,
        random_seed=42,
    )

    assert manifest["experimental_only"] is True
    assert manifest["official_test_split_loaded"] is False
    assert manifest["train_rows"] == 6
    assert manifest["validation_rows"] == 2
    assert set(manifest["train_source_label_counts"]) == {
        "Refund_not_showing_up", "activate_my_card"
    }
    assert set(manifest["validation_source_label_counts"]) == {
        "Refund_not_showing_up", "activate_my_card"
    }
    with pytest.raises(FileExistsError):
        split_experimental_export(csv_path, output_dir)


def test_tfidf_baselines_use_validation_only_and_save_metrics(tmp_path):
    csv_path = build_candidate_export(tmp_path)
    split_dir = tmp_path / "split_v1"
    split_experimental_export(
        csv_path,
        split_dir,
        validation_size=0.25,
        random_seed=42,
    )
    output_dir = tmp_path / "baseline_results"

    results = train_baselines(split_dir, output_dir)

    assert results["experimental_only"] is True
    assert results["official_test_split_loaded"] is False
    assert set(results["validation_metrics"]) == {
        "tfidf_logistic_regression", "tfidf_linear_svm"
    }
    assert all(
        "macro_f1" in metrics
        for metrics in results["validation_metrics"].values()
    )
    assert (output_dir / "results.json").is_file()
    assert (output_dir / "tfidf_logistic_regression.joblib").is_file()
    assert (output_dir / "tfidf_linear_svm_confusion_matrix.csv").is_file()


def test_baseline_refuses_unmarked_split_manifest(tmp_path):
    csv_path = build_candidate_export(tmp_path)
    split_dir = tmp_path / "split_v1"
    split_experimental_export(
        csv_path,
        split_dir,
        validation_size=0.25,
        random_seed=42,
    )
    manifest_path = split_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["experimental_only"] = False
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="experimental_only=true"):
        train_baselines(split_dir, tmp_path / "blocked_results")
