
import csv
import hashlib
import json

import joblib
import numpy as np
import pytest

from src.models.evaluate_multilabel_test import evaluate


class FixedProbabilityPipeline:
    """Small deterministic model stub for evaluator tests."""

    def predict_proba(self, texts):
        return np.tile(
            np.array([[0.9, 0.1, 0.1, 0.1]]),
            (len(texts), 1),
        )


CLASSES = ["billing", "technical", "complaint", "general"]


def _prepare_evaluation_files(tmp_path):
    split_dir = tmp_path / "split"
    split_dir.mkdir()

    test_path = split_dir / "test.csv"

    with test_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "text",
                "primary_intent",
                "secondary_intents",
                "label_quality",
            ],
        )
        writer.writeheader()
        writer.writerow({
            "text": "I need help with my refund",
            "primary_intent": "billing",
            "secondary_intents": "",
            "label_quality": "gold_human",
        })

    test_hash = hashlib.sha256(test_path.read_bytes()).hexdigest()

    manifest = {
        "test_set_frozen": True,
        "test_use": "final evaluation only; no tuning or model selection",
        "split_sha256": {"test": test_hash},
    }

    (split_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    model_path = tmp_path / "model.joblib"
    joblib.dump(
        {
            "classes": CLASSES,
            "pipeline": FixedProbabilityPipeline(),
        },
        model_path,
    )

    return split_dir, test_path, model_path


def test_frozen_evaluator_verifies_hash_and_writes_report(tmp_path):
    split_dir, test_path, model_path = _prepare_evaluation_files(tmp_path)
    report_path = tmp_path / "evaluation.json"

    report = evaluate(
        model_path=model_path,
        split_dir=split_dir,
        output_path=report_path,
    )

    assert report["test_sha256"] == hashlib.sha256(
        test_path.read_bytes()
    ).hexdigest()
    assert report["test_rows"] == 1
    assert report["evaluation"] == "frozen_multilabel_test"
    assert report_path.exists()


def test_frozen_evaluator_rejects_modified_test_file(tmp_path):
    split_dir, test_path, model_path = _prepare_evaluation_files(tmp_path)

    with test_path.open("a", encoding="utf-8") as handle:
        handle.write("\n")

    with pytest.raises(ValueError, match="hash does not match"):
        evaluate(
            model_path=model_path,
            split_dir=split_dir,
            output_path=tmp_path / "evaluation.json",
        )


def test_frozen_evaluator_refuses_report_overwrite(tmp_path):
    split_dir, _, model_path = _prepare_evaluation_files(tmp_path)
    report_path = tmp_path / "evaluation.json"
    report_path.write_text("preserve this report", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        evaluate(
            model_path=model_path,
            split_dir=split_dir,
            output_path=report_path,
        )

    assert report_path.read_text(encoding="utf-8") == "preserve this report"
