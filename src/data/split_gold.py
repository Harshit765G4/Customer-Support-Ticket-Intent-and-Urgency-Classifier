"""Create group-aware 70/15/15 gold train/validation/frozen-test splits.

This is run only after the annotation file is complete and adjudicated. The
script refuses to overwrite an existing split directory to protect the test set.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[2]
from src.data.label_schema import INTENTS, URGENCIES

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_splits(input_path: Path, output_dir: Path, seed: int = 42) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Refusing to overwrite non-empty split directory: {output_dir}. "
            "This protects the frozen test set. Choose a new output directory for a new dataset version."
        )
    with input_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        columns = reader.fieldnames or []
    required = {"ticket_id", "conversation_id", "text", "intent", "urgency", "label_quality"}
    missing = sorted(required - set(columns))
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if not rows:
        raise ValueError("No rows found")

    ticket_ids = [row["ticket_id"].strip() for row in rows]
    if len(ticket_ids) != len(set(ticket_ids)):
        raise ValueError("Duplicate ticket_id values found")
    for row in rows:
        if row["intent"].strip() not in INTENTS:
            raise ValueError(f"Invalid intent for ticket {row['ticket_id']}")
        if row["urgency"].strip() not in URGENCIES:
            raise ValueError(f"Invalid urgency for ticket {row['ticket_id']}")
        if row["label_quality"].strip() != "gold_human":
            raise ValueError(f"Only gold_human rows may be split; ticket {row['ticket_id']} has {row['label_quality']!r}")
        if not row["conversation_id"].strip():
            raise ValueError(f"Missing conversation_id for ticket {row['ticket_id']}")

    labels = [row["intent"].strip() for row in rows]
    groups = [row["conversation_id"].strip() for row in rows]
    unique_groups = len(set(groups))
    if unique_groups < 7:
        raise ValueError(f"Need at least 7 distinct conversation groups; found {unique_groups}")
    class_group_counts = {
        label: len({groups[i] for i, value in enumerate(labels) if value == label})
        for label in sorted(INTENTS)
    }
    underrepresented = {k: v for k, v in class_group_counts.items() if v < 7}
    if underrepresented:
        raise ValueError(
            "Cannot create reliable seven-fold stratified group split: each intent needs at least 7 distinct "
            f"conversation groups. Found: {underrepresented}. Collect more examples for those classes."
        )

    splitter = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=seed)
    fold_indices = list(splitter.split(X=[0] * len(rows), y=labels, groups=groups))
    test_indices = set(fold_indices[0][1])
    validation_indices = set(fold_indices[1][1])
    train_indices = set(range(len(rows))) - test_indices - validation_indices
    assignments = {"train": sorted(train_indices), "validation": sorted(validation_indices), "test": sorted(test_indices)}

    # Guard against any conversation appearing in multiple splits.
    split_groups = {
        name: {groups[i] for i in indices}
        for name, indices in assignments.items()
    }
    if (split_groups["train"] & split_groups["validation"] or
        split_groups["train"] & split_groups["test"] or
        split_groups["validation"] & split_groups["test"]):
        raise RuntimeError("Conversation leakage detected across splits")

    for split_name, indices in assignments.items():
        split_intents = {labels[i] for i in indices}
        missing_intents = sorted(INTENTS - split_intents)
        if missing_intents:
            raise ValueError(f"{split_name} is missing intent classes: {missing_intents}. Add data or revise grouping.")

    output_dir.mkdir(parents=True, exist_ok=True)
    output_hashes = {}
    split_counts = {}
    for split_name, indices in assignments.items():
        path = output_dir / f"{split_name}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for index in indices:
                writer.writerow(rows[index])
        output_hashes[split_name] = sha256_file(path)
        split_counts[split_name] = {
            "rows": len(indices),
            "conversation_groups": len(split_groups[split_name]),
            "intent_counts": dict(sorted(Counter(labels[i] for i in indices).items())),
            "urgency_counts": dict(sorted(Counter(rows[i]["urgency"] for i in indices).items()))
        }

    manifest = {
        "source_annotation_file": str(input_path),
        "seed": seed,
        "split_method": "StratifiedGroupKFold(n_splits=7); one fold test, one fold validation, five folds train",
        "approximate_proportions": {name: round(len(indices) / len(rows), 4) for name, indices in assignments.items()},
        "conversation_group_overlap": False,
        "all_intent_classes_present_in_each_split": True,
        "split_counts": split_counts,
        "sha256": output_hashes,
        "test_set_frozen": True,
        "warning": "Do not inspect test.csv during development. Use it only in the final evaluation phase."
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "processed" / "gold_split_v1")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(create_splits(args.input, args.out_dir, args.seed), indent=2))


if __name__ == "__main__":
    main()
