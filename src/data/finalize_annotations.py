"""Validate adjudicated annotations and export a minimal gold-human dataset."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from src.data.validate_annotations import audit

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FIELDS = [
    "ticket_id", "conversation_id", "text", "intent", "urgency",
    "source", "label_quality"
]


def finalize(input_path: Path, output_path: Path) -> dict:
    report = audit(input_path, require_adjudicated=True)
    if not report["valid"]:
        raise ValueError("Annotation audit failed; fix errors before gold export")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with input_path.open("r", newline="", encoding="utf-8-sig") as source, \
         output_path.open("w", newline="", encoding="utf-8") as target:
        reader = csv.DictReader(source)
        missing = {"ticket_id", "conversation_id", "text", "adjudicated_intent", "adjudicated_urgency"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required fields: {sorted(missing)}")
        writer = csv.DictWriter(target, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for row in reader:
            intent = row["adjudicated_intent"].strip()
            urgency = row["adjudicated_urgency"].strip()
            if not intent or not urgency:
                raise ValueError(f"Unadjudicated row encountered: {row.get('ticket_id')}")
            writer.writerow({
                "ticket_id": row["ticket_id"].strip(),
                "conversation_id": row["conversation_id"].strip(),
                "text": row["text"].strip(),
                "intent": intent,
                "urgency": urgency,
                "source": row.get("source", "Customer Support on Twitter (Kaggle thoughtvector)"),
                "label_quality": "gold_human"
            })
            count += 1
    result = {
        "input": str(input_path),
        "output": str(output_path),
        "rows_exported": count,
        "label_quality": "gold_human",
        "intent_counts": report["adjudicated_intent_counts"],
        "urgency_counts": report["adjudicated_urgency_counts"],
        "agreement": {
            "intent_cohen_kappa": report["intent_cohen_kappa"],
            "urgency_quadratic_weighted_kappa": report["urgency_quadratic_weighted_kappa"]
        },
        "ai_assist_fields_excluded_from_gold_target": True
    }
    output_path.with_suffix(".audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(finalize(args.input, args.out), indent=2))


if __name__ == "__main__":
    main()
