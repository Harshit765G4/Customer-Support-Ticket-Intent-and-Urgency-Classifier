"""Run an experimental multi-label TF-IDF intent checkpoint."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib


def predict(text: str, model_path: Path, threshold: float = 0.5) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text must be non-empty")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")
    artifact = joblib.load(model_path)
    if not isinstance(artifact, dict) or not {"pipeline", "classes"} <= artifact.keys():
        raise ValueError("Invalid multi-label model artifact")
    pipeline = artifact["pipeline"]
    classes = list(artifact["classes"])
    if not hasattr(pipeline, "predict_proba"):
        raise ValueError("Saved estimator does not provide probability scores")
    scores = pipeline.predict_proba([text])[0]
    if len(scores) != len(classes):
        raise ValueError("Model score count does not match its saved classes")
    probabilities = {label: float(score) for label, score in zip(classes, scores, strict=True)}
    selected = [label for label, score in probabilities.items() if score >= threshold]
    return {
        "experiment": "tfidf_one_vs_rest_multilabel",
        "experimental_only": True,
        "threshold": threshold,
        "threshold_calibrated": False,
        "intent_scores": probabilities,
        "selected_intents": selected,
        "human_review_required": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--text", required=True)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    print(json.dumps(predict(args.text, args.model, args.threshold), indent=2))


if __name__ == "__main__":
    main()
