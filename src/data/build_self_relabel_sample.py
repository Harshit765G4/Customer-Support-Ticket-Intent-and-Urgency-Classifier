"""Build a blind self-relabel workbook from previously completed human annotations.

The exported workbook intentionally omits the original intent and urgency
labels. It is for a later self-agreement audit, not a second independent rater.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
from pathlib import Path
from typing import Any

from src.data.common import mask_pii
from src.data.label_schema import INTENTS, URGENCIES

# Narrow contextual patterns for direct identifiers that the shared masker cannot
# reliably classify. These intentionally target labelled identifier fields only.
DRIVER_NAME_RE = re.compile(
    r"(?i)(\bdriver\s+name\s*[:=#-]?\s*)[A-Za-z][A-Za-z'’-]*"
)
VEHICLE_IDENTIFIER_RE = re.compile(
    r"(?i)(\b(?:taxi|cab|vehicle)\s+(?:number|no\.?)\s*[:=#-]?\s*)[A-Z0-9-]+"
)

OUTPUT_FIELDS = [
    "ticket_id",
    "conversation_id",
    "text",
    "intent",
    "urgency",
    "intent_confidence",
    "urgency_confidence",
    "annotation_status",
    "annotation_notes",
]


def _mask_review_text(text: str) -> tuple[str, set[str]]:
    """Mask common PII plus explicit driver/vehicle identifiers."""
    masked, categories = mask_pii(text)
    found = set(categories)

    masked, name_count = DRIVER_NAME_RE.subn(r"\1[PERSON]", masked)
    if name_count:
        found.add("role_linked_person_name")

    masked, vehicle_count = VEHICLE_IDENTIFIER_RE.subn(r"\1[VEHICLE_ID]", masked)
    if vehicle_count:
        found.add("vehicle_identifier")

    return masked, found


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_self_relabel_sample(
    input_path: Path | str,
    output_path: Path | str,
    *,
    sample_size: int = 50,
    seed: int = 42,
) -> dict[str, Any]:
    """Create a reproducible blind sample from completed annotator-1 rows."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    manifest_path = output_path.with_suffix(".manifest.json")

    if not input_path.is_file():
        raise FileNotFoundError(f"Input annotation CSV not found: {input_path}")
    if sample_size < 2:
        raise ValueError("sample_size must be at least 2.")
    if output_path.exists() or manifest_path.exists():
        raise FileExistsError("Output workbook or manifest already exists; refusing overwrite.")

    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {
            "ticket_id", "conversation_id", "text", "intent", "urgency", "annotation_status"
        }
        missing = sorted(required - set(reader.fieldnames or []))
        if missing:
            raise ValueError(f"Input is missing required columns: {missing}")
        rows = list(reader)

    eligible: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for line, row in enumerate(rows, start=2):
        ticket_id = (row.get("ticket_id") or "").strip()
        if not ticket_id:
            raise ValueError(f"Missing ticket_id on input row {line}.")
        if ticket_id in seen_ids:
            raise ValueError(f"Duplicate ticket_id in source annotation file: {ticket_id}")
        seen_ids.add(ticket_id)
        if (row.get("annotation_status") or "").strip() != "completed":
            continue
        intent = (row.get("intent") or "").strip()
        urgency = (row.get("urgency") or "").strip()
        if intent not in INTENTS or urgency not in URGENCIES:
            raise ValueError(
                f"Completed source annotation has invalid labels for ticket {ticket_id}."
            )
        if not (row.get("text") or "").strip():
            raise ValueError(f"Completed source annotation has empty text for ticket {ticket_id}.")
        if not (row.get("conversation_id") or "").strip():
            raise ValueError(f"Completed source annotation has no conversation_id for {ticket_id}.")
        eligible.append(row)

    if sample_size > len(eligible):
        raise ValueError(
            f"Requested {sample_size} records but only {len(eligible)} completed valid rows exist."
        )

    selected = random.Random(seed).sample(eligible, sample_size)
    pii_category_counts: dict[str, int] = {}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output_path.with_name(output_path.name + ".tmp")
    temporary_manifest = manifest_path.with_name(manifest_path.name + ".tmp")
    if temporary_output.exists() or temporary_manifest.exists():
        raise FileExistsError("Stale temporary self-relabel artifact exists.")

    try:
        with temporary_output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
            writer.writeheader()
            for row in selected:
                masked_text, pii_categories = _mask_review_text((row.get("text") or "").strip())
                for category in pii_categories:
                    pii_category_counts[category] = pii_category_counts.get(category, 0) + 1
                writer.writerow({
                    "ticket_id": (row.get("ticket_id") or "").strip(),
                    "conversation_id": (row.get("conversation_id") or "").strip(),
                    "text": masked_text,
                    "intent": "",
                    "urgency": "",
                    "intent_confidence": "",
                    "urgency_confidence": "",
                    "annotation_status": "pending",
                    "annotation_notes": "",
                })

        manifest = {
            "schema_version": "1.0",
            "purpose": "blind_single_annotator_self_agreement_review",
            "source_file": input_path.name,
            "source_file_sha256": _sha256_file(input_path),
            "source_rows": len(rows),
            "eligible_completed_rows": len(eligible),
            "sample_size": sample_size,
            "random_seed": seed,
            "selection_filter": "annotation_status=completed with valid intent and urgency",
            "previous_intent_and_urgency_omitted": True,
            "privacy_masking_applied": True,
            "privacy_masking_method": "shared_mask_pii_plus_role_linked_driver_name_and_vehicle_identifier_patterns",
            "pii_category_counts": dict(sorted(pii_category_counts.items())),
            "second_independent_annotator": False,
            "output_file": output_path.name,
            "note": (
                "This is a blind re-label of previously completed records by the same annotator. "
                "It measures self-agreement only and must not be reported as inter-annotator agreement."
            ),
        }
        temporary_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary_output, output_path)
        os.replace(temporary_manifest, manifest_path)
    except Exception:
        temporary_output.unlink(missing_ok=True)
        temporary_manifest.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        raise

    print(json.dumps(manifest, indent=2))
    print("\nBlind self-relabel workbook created.")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    build_self_relabel_sample(args.input, args.out, sample_size=args.size, seed=args.seed)


if __name__ == "__main__":
    main()
