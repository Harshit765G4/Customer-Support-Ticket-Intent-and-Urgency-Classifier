"""Build an isolated multi-label dataset from adjudicated gold annotations."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.data.common import mask_pii, text_sha256
from src.data.label_schema import INTENTS, parse_secondary_intents

FIELDS = ["ticket_id", "conversation_id", "text", "primary_intent", "secondary_intents", "intent_labels", "label_quality", "source", "text_sha256"]


def build_dataset(input_path: Path, output_path: Path) -> dict:
    input_path = input_path.resolve()
    output_path = output_path.resolve()
    manifest_path = output_path.with_suffix(".manifest.json")
    if input_path in {output_path, manifest_path}:
        raise ValueError("Input and output paths must differ")
    if output_path.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite multi-label outputs")

    with input_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"ticket_id", "conversation_id", "text", "intent", "secondary_intents", "label_quality", "source"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")
        rows = list(reader)

    output = []
    seen_ids: set[str] = set()
    for line, row in enumerate(rows, start=2):
        ticket_id = (row.get("ticket_id") or "").strip()
        if not ticket_id or ticket_id in seen_ids:
            raise ValueError(f"Missing or duplicate ticket_id at row {line}")
        seen_ids.add(ticket_id)
        if not (row.get("conversation_id") or "").strip():
            raise ValueError(f"Missing conversation_id for {ticket_id}")
        if row.get("label_quality", "").strip() != "gold_human":
            raise ValueError(f"Non-gold row cannot enter the multi-label set: {ticket_id}")
        primary = (row.get("intent") or "").strip()
        if primary not in INTENTS:
            raise ValueError(f"Invalid adjudicated primary intent for {ticket_id}")
        secondary = parse_secondary_intents(row.get("secondary_intents", ""), primary_intent=primary)
        labels = (primary, *secondary)
        text, _ = mask_pii(row.get("text", ""))
        if not text.strip():
            raise ValueError(f"Empty text after masking for {ticket_id}")
        output.append({
            "ticket_id": ticket_id,
            "conversation_id": (row.get("conversation_id") or "").strip(),
            "text": text,
            "primary_intent": primary,
            "secondary_intents": "|".join(secondary),
            "intent_labels": "|".join(labels),
            "label_quality": "gold_human",
            "source": (row.get("source") or "").strip(),
            "text_sha256": text_sha256(text),
        })

    if not output:
        raise ValueError("No adjudicated gold in-scope rows available")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    labels_count = Counter(label for row in output for label in row["intent_labels"].split("|"))
    manifest = {
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "rows": len(output),
        "rows_with_secondary_intents": sum("|" in row["intent_labels"] for row in output),
        "label_counts": dict(sorted(labels_count.items())),
        "label_format": "primary plus pipe-delimited adjudicated secondary intents",
        "label_quality_required": "gold_human",
        "pii_masking_applied": True,
        "secondary_intent_counts": dict(sorted(Counter(label for row in output for label in row["secondary_intents"].split("|") if label).items())),
    }
    # Write the CSV first, then calculate its hash.
    # Track created files so a failed run only removes files
    # created by this invocation.
    created_output = False
    created_manifest = False

    try:
        with output_path.open("x", newline="", encoding="utf-8") as handle:
            created_output = True
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(output)

        # The CSV now exists and its file handle is closed.
        manifest["output_sha256"] = hashlib.sha256(
            output_path.read_bytes()
        ).hexdigest()

        with manifest_path.open("x", encoding="utf-8") as handle:
            created_manifest = True
            json.dump(manifest, handle, indent=2)
            handle.write("\n")

    except Exception:
        # Never delete files that this run did not create.
        if created_manifest:
            manifest_path.unlink(missing_ok=True)
        if created_output:
            output_path.unlink(missing_ok=True)
        raise

    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build_dataset(args.input, args.out), indent=2))


if __name__ == "__main__":
    main()
