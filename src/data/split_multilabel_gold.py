"""Create group-aware frozen splits for the separate multi-label experiment."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

from src.data.label_schema import INTENTS, parse_secondary_intents
from src.data.common import text_sha256


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_splits(input_path: Path, output_dir: Path, seed: int = 42) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Refusing to overwrite split directory: {output_dir}")
    with input_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        rows = list(reader)
    required = {"ticket_id", "conversation_id", "text", "primary_intent", "secondary_intents", "label_quality"}
    missing = required - set(columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if not rows:
        raise ValueError("No rows found")

    ids = [row["ticket_id"].strip() for row in rows]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Missing or duplicate ticket IDs")
    groups = [row["conversation_id"].strip() for row in rows]
    if any(not group for group in groups):
        raise ValueError("Every row needs a conversation_id")
    text_hashes = [text_sha256(row["text"]) for row in rows]
    if len(set(groups)) < 7:
        raise ValueError("At least seven conversation groups are required")

    all_labels = []
    for row in rows:
        if row["label_quality"].strip() != "gold_human":
            raise ValueError(f"Only gold_human rows may be split: {row['ticket_id']}")
        primary = row["primary_intent"].strip()
        if primary not in INTENTS:
            raise ValueError(f"Invalid primary intent for {row['ticket_id']}")
        secondary = parse_secondary_intents(row["secondary_intents"], primary_intent=primary)
        all_labels.append({primary, *secondary})
        if not row["text"].strip():
            raise ValueError(f"Empty text for {row['ticket_id']}")

    # Stratify on primary intent; then select folds so each split has all labels
    # whenever data and conversation grouping permit. Fail rather than silently
    # claim label coverage that the sample cannot support.
    primary_labels = [row["primary_intent"].strip() for row in rows]
    primary_group_counts = {
        label: len({groups[i] for i, value in enumerate(primary_labels) if value == label})
        for label in INTENTS
    }
    insufficient_primary = {label: count for label, count in primary_group_counts.items() if count < 7}
    if insufficient_primary:
        raise ValueError(
            "StratifiedGroupKFold needs at least 7 conversation groups per primary intent: "
            f"{insufficient_primary}"
        )
    label_group_counts = {
        label: len({groups[i] for i, labels in enumerate(all_labels) if label in labels})
        for label in INTENTS
    }
    insufficient_labels = {label: count for label, count in label_group_counts.items() if count < 3}
    if insufficient_labels:
        raise ValueError(f"Each label needs at least 3 distinct conversation groups for 3-way coverage: {insufficient_labels}")

    splitter = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=seed)
    folds = list(splitter.split([0] * len(rows), primary_labels, groups))
    assignments = None
    for test_fold in range(len(folds)):
        for validation_fold in range(len(folds)):
            if validation_fold == test_fold:
                continue
            test_idx = set(folds[test_fold][1])
            val_idx = set(folds[validation_fold][1])
            train_idx = set(range(len(rows))) - test_idx - val_idx
            candidate = {"train": train_idx, "validation": val_idx, "test": test_idx}
            if all(set().union(*(all_labels[i] for i in ix)) == INTENTS for ix in candidate.values()):
                assignments = candidate
                break
        if assignments:
            break
    if assignments is None:
        raise ValueError("Could not place every label in all splits; gather more independently grouped examples")

    group_sets = {name: {groups[i] for i in ix} for name, ix in assignments.items()}
    if any(group_sets[a] & group_sets[b] for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))):
        raise RuntimeError("Conversation leakage across splits")
    hash_sets = {name: {text_hashes[i] for i in ix} for name, ix in assignments.items()}
    if any(hash_sets[a] & hash_sets[b] for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))):
        raise ValueError("Exact or normalized text leakage detected across splits; deduplicate or regroup records")

    output_dir.mkdir(parents=True, exist_ok=True)
    split_counts, hashes = {}, {}
    created_paths: list[Path] = []
    try:
        for name, indices in assignments.items():
            path = output_dir / f"{name}.csv"
            with path.open("x", newline="", encoding="utf-8") as handle:
                created_paths.append(path)
                writer = csv.DictWriter(handle, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows[i] for i in sorted(indices))
            hashes[name] = _sha256(path)
            counts = Counter(label for i in indices for label in all_labels[i])
            split_counts[name] = {"rows": len(indices), "conversation_groups": len(group_sets[name]), "label_counts": dict(sorted(counts.items()))}

        manifest = {
            "seed": seed,
            "method": "StratifiedGroupKFold; five folds train, one validation, one frozen test",
            "input_sha256": _sha256(input_path),
            "split_sha256": hashes,
            "split_counts": split_counts,
            "conversation_group_overlap": False,
            "normalized_text_hash_overlap": False,
            "all_labels_present_in_each_split": True,
            "test_set_frozen": True,
            "test_use": "final evaluation only; no tuning or model selection",
        }
        manifest_path = output_dir / "manifest.json"
        with manifest_path.open("x", encoding="utf-8") as handle:
            created_paths.append(manifest_path)
            json.dump(manifest, handle, indent=2)
            handle.write("\n")
    except Exception:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(create_splits(args.input, args.out_dir, args.seed), indent=2))


if __name__ == "__main__":
    main()
