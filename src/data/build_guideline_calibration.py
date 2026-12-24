"""Create blind two-rater calibration workbooks from a fresh TWCS candidate pool.

The source pool must be unlabelled and PII-masked (normally produced by
src.data.prepare_twcs). Previously used pilot ticket IDs, conversations and
normalized text duplicates are excluded. Only the two reviewer workbooks and
the v2.0.0 guideline copy should be distributed; keep admin/ private.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from src.data.common import mask_pii, normalize_for_hash


GUIDELINE_VERSION = "2.0.0"

REQUIRED_FIELDS = {"ticket_id", "conversation_id", "text"}

# These fields must be blank in the candidate pool. Review flags are allowed:
# they are not labels, but are deliberately not copied into reviewer sheets.
LABEL_OR_ASSIST_FIELDS = (
    "intent",
    "urgency",
    "intent_annotator_1",
    "urgency_annotator_1",
    "intent_annotator_2",
    "urgency_annotator_2",
    "adjudicated_intent",
    "adjudicated_urgency",
    "secondary_intents",
    "secondary_intent_notes",
    "ai_assist_intent",
    "ai_assist_urgency",
    "ai_assist_rationale",
    "suggested_intent",
    "suggested_urgency",
)

DRIVER_NAME_RE = re.compile(
    r"(?i)(\bdriver\s+name\s*[:=#-]?\s*)[A-Za-z][A-Za-z'’-]*"
)
VEHICLE_IDENTIFIER_RE = re.compile(
    r"(?i)(\b(?:taxi|cab|vehicle)\s+(?:number|no\.?)\s*[:=#-]?\s*)[A-Z0-9-]+"
)

WORKBOOK_FIELDS = [
    "ticket_id",
    "annotation_guideline_version",
    "conversation_id",
    "text",
    "intent",
    "secondary_intents",
    "secondary_intent_notes",
    "urgency",
    "intent_confidence",
    "urgency_confidence",
    "annotation_status",
    "annotation_notes",
]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV has no header: {path}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"CSV has duplicate header names: {path}")
        return list(reader), list(reader.fieldnames)


def _mask_review_text(text: str) -> tuple[str, set[str]]:
    masked, categories = mask_pii(text)
    found = set(categories)
    masked, count = DRIVER_NAME_RE.subn(r"\1[PERSON]", masked)
    if count:
        found.add("role_linked_person_name")
    masked, count = VEHICLE_IDENTIFIER_RE.subn(r"\1[VEHICLE_ID]", masked)
    if count:
        found.add("vehicle_identifier")
    return masked, found


def _validate_pool_is_unlabelled(
    rows: list[dict[str, str]],
    columns: set[str],
) -> None:
    if "annotation_status" in columns:
        invalid_status = [
            index for index, row in enumerate(rows, start=2)
            if (row.get("annotation_status") or "").strip().casefold()
            not in {"", "unlabelled", "pending"}
        ]
        if invalid_status:
            raise ValueError(
                "Candidate pool contains non-unlabelled annotation_status "
                f"values (first CSV rows: {invalid_status[:5]})."
            )

    present_label_fields = set(LABEL_OR_ASSIST_FIELDS) & columns
    for index, row in enumerate(rows, start=2):
        populated = [
            field for field in present_label_fields
            if (row.get(field) or "").strip()
        ]
        if populated:
            raise ValueError(
                f"Candidate pool row {index} contains existing labels or "
                f"AI suggestions in {sorted(populated)}. Use a fresh "
                "unlabelled pool; do not turn prior/candidate labels into "
                "a blind calibration sample."
            )


def _write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _workbook_rows(
    selected: list[dict[str, str]],
    *,
    order_seed: int,
) -> list[dict[str, str]]:
    ordered = list(selected)
    random.Random(order_seed).shuffle(ordered)
    return [
        {
            "ticket_id": row["ticket_id"],
            "annotation_guideline_version": GUIDELINE_VERSION,
            "conversation_id": row["conversation_id"],
            "text": row["text"],
            "intent": "",
            "secondary_intents": "",
            "secondary_intent_notes": "",
            "urgency": "",
            "intent_confidence": "",
            "urgency_confidence": "",
            "annotation_status": "pending",
            "annotation_notes": "",
        }
        for row in ordered
    ]


def build_guideline_calibration(
    candidate_pool_path: Path | str,
    previous_pilot_path: Path | str,
    output_dir: Path | str,
    *,
    sample_size: int = 50,
    seed: int = 20261224,
    guidelines_path: Path | str | None = None,
) -> dict[str, Any]:
    """Build two independently ordered, blind v2.0.0 annotation workbooks."""
    candidate_pool_path = Path(candidate_pool_path).expanduser().resolve()
    previous_pilot_path = Path(previous_pilot_path).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()

    if sample_size < 2:
        raise ValueError("sample_size must be at least 2.")
    if candidate_pool_path == previous_pilot_path:
        raise ValueError("Candidate pool and previous pilot must be different files.")
    if output_dir.exists():
        raise FileExistsError(
            f"Output directory already exists: {output_dir}. "
            "Choose a new versioned directory to preserve previous annotations."
        )

    if guidelines_path is None:
        repo_root = Path(__file__).resolve().parents[2]
        guidelines_path = repo_root / "docs" / "annotation_guidelines.md"
    guidelines_path = Path(guidelines_path).expanduser().resolve()
    if not guidelines_path.is_file():
        raise FileNotFoundError(f"Guidelines v2.0.0 not found: {guidelines_path}")

    pool_rows, pool_fields = _read_csv(candidate_pool_path)
    pilot_rows, pilot_fields = _read_csv(previous_pilot_path)

    missing_pool = sorted(REQUIRED_FIELDS - set(pool_fields))
    missing_pilot = sorted(REQUIRED_FIELDS - set(pilot_fields))
    if missing_pool:
        raise ValueError(f"Candidate pool is missing columns: {missing_pool}")
    if missing_pilot:
        raise ValueError(f"Previous pilot is missing columns: {missing_pilot}")
    if not pool_rows or not pilot_rows:
        raise ValueError("Candidate pool and previous pilot must both contain rows.")

    _validate_pool_is_unlabelled(pool_rows, set(pool_fields))

    pilot_ticket_ids: set[str] = set()
    pilot_conversation_ids: set[str] = set()
    pilot_text_hashes: set[str] = set()
    for line, row in enumerate(pilot_rows, start=2):
        ticket_id = (row.get("ticket_id") or "").strip()
        conversation_id = (row.get("conversation_id") or "").strip()
        text = (row.get("text") or "").strip()
        if not ticket_id or not conversation_id or not text:
            raise ValueError(
                f"Previous pilot row {line} is missing ticket_id, "
                "conversation_id or text."
            )
        if ticket_id in pilot_ticket_ids:
            raise ValueError(f"Duplicate ticket_id in previous pilot: {ticket_id}")
        pilot_ticket_ids.add(ticket_id)
        pilot_conversation_ids.add(conversation_id)
        masked, _ = _mask_review_text(text)
        pilot_text_hashes.add(normalize_for_hash(masked))

    counts: Counter[str] = Counter()
    seen_pool_ticket_ids: set[str] = set()
    seen_candidate_conversations: set[str] = set()
    seen_candidate_texts: set[str] = set()
    eligible: list[dict[str, str]] = []

    for line, row in enumerate(pool_rows, start=2):
        ticket_id = (row.get("ticket_id") or "").strip()
        conversation_id = (row.get("conversation_id") or "").strip()
        text = (row.get("text") or "").strip()

        if not ticket_id or not conversation_id or not text:
            counts["missing_required_values"] += 1
            continue
        if ticket_id in seen_pool_ticket_ids:
            raise ValueError(f"Duplicate ticket_id in candidate pool: {ticket_id}")
        seen_pool_ticket_ids.add(ticket_id)

        if ticket_id in pilot_ticket_ids:
            counts["excluded_previous_ticket_id"] += 1
            continue
        if conversation_id in pilot_conversation_ids:
            counts["excluded_previous_conversation"] += 1
            continue

        masked_text, pii_categories = _mask_review_text(text)
        normalized_hash = normalize_for_hash(masked_text)
        if normalized_hash in pilot_text_hashes:
            counts["excluded_previous_text_duplicate"] += 1
            continue
        if conversation_id in seen_candidate_conversations:
            counts["excluded_repeat_candidate_conversation"] += 1
            continue
        if normalized_hash in seen_candidate_texts:
            counts["excluded_candidate_text_duplicate"] += 1
            continue

        seen_candidate_conversations.add(conversation_id)
        seen_candidate_texts.add(normalized_hash)
        counts["eligible_after_exclusions"] += 1
        for category in pii_categories:
            counts[f"pii_masked_{category}"] += 1

        eligible.append({
            "ticket_id": ticket_id,
            "conversation_id": conversation_id,
            "source": (row.get("source") or "Customer Support on Twitter (Kaggle thoughtvector)").strip(),
            "text": masked_text,
        })

    if sample_size > len(eligible):
        raise ValueError(
            f"Requested {sample_size} calibration records but only "
            f"{len(eligible)} unique eligible conversations remain after "
            "excluding the previous pilot. Increase the unlabelled candidate "
            "pool size; do not reuse previously annotated pilot records."
        )

    selected = random.Random(seed).sample(eligible, sample_size)
    selected_ids = [row["ticket_id"] for row in selected]
    if len(selected_ids) != len(set(selected_ids)):
        raise RuntimeError("Internal error: selected ticket IDs are not unique.")

    temp_parent = output_dir.parent
    temp_parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=f".{output_dir.name}.tmp.", dir=temp_parent))

    try:
        admin_dir = temp_dir / "admin"
        annotator_1_dir = temp_dir / "annotator_1"
        annotator_2_dir = temp_dir / "annotator_2"
        admin_dir.mkdir()
        annotator_1_dir.mkdir()
        annotator_2_dir.mkdir()

        _write_csv(
            admin_dir / "calibration_master.csv",
            ["ticket_id", "conversation_id", "source", "text"],
            selected,
        )

        workbook_1 = _workbook_rows(selected, order_seed=seed + 1)
        workbook_2 = _workbook_rows(selected, order_seed=seed + 2)
        _write_csv(annotator_1_dir / "annotator_1.csv", WORKBOOK_FIELDS, workbook_1)
        _write_csv(annotator_2_dir / "annotator_2.csv", WORKBOOK_FIELDS, workbook_2)

        guideline_text = guidelines_path.read_text(encoding="utf-8")
        (annotator_1_dir / "annotation_guidelines.md").write_text(
            guideline_text, encoding="utf-8"
        )
        (annotator_2_dir / "annotation_guidelines.md").write_text(
            guideline_text, encoding="utf-8"
        )

        reviewer_instructions = (
            "# Blind annotation instructions\n\n"
            "- Annotate independently. Do not discuss individual tickets or labels.\n"
            "- Do not use AI/model suggestions, source labels or another reviewer's workbook.\n"
            "- Use the attached authoritative Human Annotation Guidelines v2.0.0.\n"
            "- Assign one primary intent, zero or more supported secondary intents, and one urgency.\n"
            "- Add a concise evidence-based primary rationale in annotation_notes.\n"
            "- When secondary intents are used, explain them in secondary_intent_notes.\n"
            "- Use needs_context or out_of_scope with labels left blank when appropriate.\n"
            "- Do not enter personal information in notes.\n"
            "- Preserve ticket_id, conversation_id, text and annotation_guideline_version.\n"
            "- Return only your completed CSV to the project owner.\n"
        )
        (annotator_1_dir / "READ_ME_FIRST.md").write_text(reviewer_instructions, encoding="utf-8")
        (annotator_2_dir / "READ_ME_FIRST.md").write_text(reviewer_instructions, encoding="utf-8")

        manifest = {
            "schema_version": "1.0",
            "purpose": "blind_inter_annotator_guideline_calibration",
            "guideline_version": GUIDELINE_VERSION,
            "candidate_pool_file": candidate_pool_path.name,
            "candidate_pool_sha256": _sha256_file(candidate_pool_path),
            "previous_pilot_file": previous_pilot_path.name,
            "previous_pilot_sha256": _sha256_file(previous_pilot_path),
            "candidate_pool_rows": len(pool_rows),
            "previous_pilot_rows": len(pilot_rows),
            "previous_pilot_ticket_ids_excluded": len(pilot_ticket_ids),
            "previous_pilot_conversations_excluded": len(pilot_conversation_ids),
            "eligible_unique_conversations": len(eligible),
            "sample_size": sample_size,
            "random_seed": seed,
            "selection": "uniform random sample from the prepared unlabelled candidate pool after excluding previous pilot ticket IDs, conversation IDs, normalized text duplicates, repeated candidate conversations and candidate text duplicates",
            "one_ticket_per_conversation": True,
            "same_ticket_set_for_both_annotators": True,
            "workbook_orders_independently_shuffled": True,
            "previous_labels_in_workbooks": False,
            "ai_suggestions_in_workbooks": False,
            "labels_preset": False,
            "pii_masking_applied_again": True,
            "pii_mask_counts": {
                key.removeprefix("pii_masked_"): value
                for key, value in sorted(counts.items())
                if key.startswith("pii_masked_")
            },
            "selection_exclusion_counts": dict(sorted(counts.items())),
            "selected_ticket_ids_admin_only": selected_ids,
            "outputs": {
                "annotator_1": "annotator_1/annotator_1.csv",
                "annotator_2": "annotator_2/annotator_2.csv",
                "admin_master": "admin/calibration_master.csv",
            },
            "privacy_note": (
                "PII masking is pattern-based, not certified de-identification. "
                "A human privacy review is required before distributing workbooks."
            ),
            "agreement_note": (
                "This is intended for two independent human annotators under the same "
                "guideline version. It is not a self-relabel sample."
            ),
        }
        (admin_dir / "selection_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        # Refuse to overwrite if the target appeared while artifacts were prepared.
        if output_dir.exists():
            raise FileExistsError(f"Output directory appeared during generation: {output_dir}")
        os.replace(temp_dir, output_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    result = dict(manifest)
    result["output_dir"] = str(output_dir)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=Path, required=True, help="Fresh unlabelled pool from prepare_twcs.py")
    parser.add_argument("--pilot", type=Path, required=True, help="Previous 200-row pilot annotation CSV to exclude")
    parser.add_argument("--out-dir", type=Path, required=True, help="New, non-existing calibration output directory")
    parser.add_argument("--size", type=int, default=50)
    parser.add_argument("--seed", type=int, default=20261224)
    parser.add_argument("--guidelines", type=Path, default=None)
    args = parser.parse_args()

    report = build_guideline_calibration(
        args.pool,
        args.pilot,
        args.out_dir,
        sample_size=args.size,
        seed=args.seed,
        guidelines_path=args.guidelines,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
