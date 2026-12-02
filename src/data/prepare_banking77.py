"""Create a mapped silver-label export from BANKING77's TRAIN split only."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from src.data.common import mask_pii, text_sha256

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MAPPING = ROOT / "configs" / "banking77_mapping.json"
DEFAULT_OUT = ROOT / "data" / "interim" / "banking77_train_silver.csv"


def prepare(output_path: Path, mapping_path: Path, revision: str | None = None) -> dict:
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError("Install dependencies first: pip install -r requirements.txt") from exc

    mapping_doc = json.loads(mapping_path.read_text(encoding="utf-8"))
    dataset_name = mapping_doc["source_dataset"]
    revision = revision or mapping_doc["source_revision"]

    # Explicitly load only the published train split. Do not load, inspect,
    # convert, or evaluate on the published test split in this preparation step.
    train = load_dataset(dataset_name, split="train", revision=revision)
    label_names = train.features["label"].names
    configured_names = set(mapping_doc["mapping"]) | set(mapping_doc["excluded"])
    if set(label_names) != configured_names:
        missing = sorted(set(label_names) - configured_names)
        extra = sorted(configured_names - set(label_names))
        raise ValueError(f"Banking77 label taxonomy changed. Missing={missing}; extra={extra}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    mapped_counts: Counter[str] = Counter()
    source_label_counts: Counter[str] = Counter()
    excluded_counts: Counter[str] = Counter()
    pii_mask_counts: Counter[str] = Counter()
    seen_text_hashes: set[str] = set()
    duplicate_rows = 0
    empty_text_rows = 0
    total = 0
    written = 0
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "ticket_id", "text", "intent", "urgency", "source", "source_label",
            "label_quality", "source_split", "conversation_id"
        ])
        writer.writeheader()
        for row in train:
            total += 1
            source_label = label_names[int(row["label"])]
            source_label_counts[source_label] += 1
            entry = mapping_doc["mapping"].get(source_label)
            if entry is None:
                excluded_counts[source_label] += 1
                continue
            intent = entry["target_intent"]
            text, pii_categories = mask_pii(str(row["text"]))
            if not text:
                empty_text_rows += 1
                continue
            digest = text_sha256(text)
            if digest in seen_text_hashes:
                duplicate_rows += 1
                continue
            seen_text_hashes.add(digest)
            mapped_counts[intent] += 1
            pii_mask_counts.update(pii_categories)
            # Urgency is intentionally blank: BANKING77 has no urgency annotation.
            writer.writerow({
                "ticket_id": f"banking77_{total:06d}",
                "text": text,
                "intent": intent,
                "urgency": "",
                "source": "PolyAI/banking77",
                "source_label": source_label,
                "label_quality": "silver_mapped",
                "source_split": "train_only",
                "conversation_id": f"banking77_{total:06d}"
            })
            written += 1

    audit = {
        "dataset": dataset_name,
        "revision": revision,
        "license": mapping_doc["license"],
        "loaded_split": "train",
        "official_test_split_loaded": False,
        "rows_seen_in_train": total,
        "rows_exported": written,
        "rows_excluded": sum(excluded_counts.values()),
        "exact_duplicates_skipped": duplicate_rows,
        "empty_text_rows_skipped": empty_text_rows,
        "source_label_counts": dict(sorted(source_label_counts.items())),
        "mapped_intent_counts": dict(sorted(mapped_counts.items())),
        "excluded_source_label_counts": dict(sorted(excluded_counts.items())),
        "pii_mask_occurrences_by_category": dict(sorted(pii_mask_counts.items())),
        "urgency_labels_present": False,
        "label_quality": "silver_mapped",
        "mapping_version": mapping_doc["mapping_version"],
        "output": str(output_path)
    }
    audit_path = output_path.with_suffix(".audit.json")
    audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--revision", type=str, default=None)
    args = parser.parse_args()
    print(json.dumps(prepare(args.out, args.mapping, args.revision), indent=2))


if __name__ == "__main__":
    main()
