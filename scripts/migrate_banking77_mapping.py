
from __future__ import annotations

import argparse
import json
import shutil
import textwrap
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

JSON_PATH = ROOT / "configs" / "banking77_mapping.json"
YAML_PATH = ROOT / "configs" / "source_label_mapping.yaml"
LABELS_PATH = ROOT / "configs" / "labels.yaml"

# These decisions disagree with the existing YAML or require
# semantic inspection. Do not automatically approve them.
REVIEW_LABELS = {
    "card_payment_not_recognised":
        "Potential unauthorized transaction; requires semantic and policy review.",
    "cash_withdrawal_not_recognised":
        "Potential unauthorized withdrawal; requires semantic and policy review.",
    "declined_card_payment":
        "Could reflect funds, risk controls, merchant acceptance or a technical failure.",
    "failed_transfer":
        "Could be transaction-related or technical; inspect the message.",
    "top_up_failed":
        "Could be a payment failure or a technical failure; inspect the message.",
    "transfer_timing":
        "Existing configurations disagree; inspect examples to distinguish routine timing information from a transaction problem.",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the migrated YAML after creating a backup.",
    )
    args = parser.parse_args()

    json_doc = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    labels_doc = yaml.safe_load(LABELS_PATH.read_text(encoding="utf-8"))
    yaml_text = YAML_PATH.read_text(encoding="utf-8")

    mapping = json_doc["mapping"]
    excluded = json_doc["excluded"]

    canonical_intents = {
        item["id"] for item in labels_doc["intent"]
    }

    all_source_labels = set(mapping) | set(excluded)

    if len(mapping) != 73 or len(excluded) != 4:
        raise ValueError(
            "Unexpected legacy mapping dimensions. "
            "Expected 73 mapped and 4 excluded labels."
        )

    if len(all_source_labels) != 77:
        raise ValueError("Duplicate source labels detected.")

    if not set(REVIEW_LABELS).issubset(mapping):
        raise ValueError("A review label is missing from the JSON mapping.")

    yaml_doc = yaml.safe_load(yaml_text)
    banking = yaml_doc["sources"]["banking77"]

    old_candidates = banking.get("candidates", {})

    candidates = {}
    status_counts = Counter()

    for source_label, entry in sorted(mapping.items()):
        old_entry = old_candidates.get(source_label, {})
        target = entry["target_intent"]

        if target not in canonical_intents:
            raise ValueError(
                f"Invalid canonical target for {source_label}: {target}"
            )

        if source_label in REVIEW_LABELS:
            candidate = {
                "canonical_intent": None,
                "mapping_status": "needs_review",
                "rationale": REVIEW_LABELS[source_label],
            }
        else:
            candidate = {
                "canonical_intent": target,
                "mapping_status": "candidate_provisional",
                "rationale": (
                    old_entry.get("rationale")
                    or entry.get("reason")
                    or "Provisional mapping retained from the legacy configuration; manual sample review is pending."
                ),
            }

        candidates[source_label] = candidate
        status_counts[candidate["mapping_status"]] += 1

    excluded_entries = {}

    for source_label, entry in sorted(excluded.items()):
        excluded_entries[source_label] = {
            "canonical_intent": None,
            "mapping_status": "excluded",
            "rationale": entry["reason"],
        }

    # Preserve the existing source metadata and replace its
    # incomplete mapping with the complete candidate taxonomy.
    banking["mapping_version"] = "1.0.2-candidate"
    banking["candidates"] = candidates
    banking["excluded"] = excluded_entries
    banking["fallback"] = {
        "canonical_intent": None,
        "mapping_status": "unmapped",
    }

    updated_text = yaml.safe_dump(
        {"banking77": banking},
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )

    updated_text = textwrap.indent(updated_text, "  ")

    start = yaml_text.find("  banking77:")
    end = yaml_text.find("  twcs:", start)

    if start < 0 or end < 0:
        raise ValueError(
            "Could not safely locate the Banking77 section in YAML."
        )

    migrated_text = (
        yaml_text[:start]
        + updated_text
        + "\n"
        + yaml_text[end:]
    )

    # Validate the complete result before writing anything.
    validated_doc = yaml.safe_load(migrated_text)
    validated = validated_doc["sources"]["banking77"]

    if set(validated["candidates"]) != set(mapping):
        raise ValueError("Mapped label coverage validation failed.")

    if set(validated["excluded"]) != set(excluded):
        raise ValueError("Excluded label coverage validation failed.")

    if validated["fallback"]["mapping_status"] != "unmapped":
        raise ValueError("Unknown-label fallback validation failed.")

    for source_label in REVIEW_LABELS:
        item = validated["candidates"][source_label]
        if item["canonical_intent"] is not None:
            raise ValueError(
                f"Review label was accidentally mapped: {source_label}"
            )

    print("BANKING77 MAPPING MIGRATION AUDIT")
    print("--------------------------------")
    print("Mapped source labels:", len(candidates))
    print("Excluded source labels:", len(excluded_entries))
    print("Total source labels:", len(all_source_labels))
    print("Mapping status counts:", dict(status_counts))
    print("Excluded status:", len(excluded_entries))
    print("Review labels:", sorted(REVIEW_LABELS))
    print("Unknown-label fallback: unmapped")
    print("Global activation status:", yaml_doc["activation_status"])

    if not args.apply:
        print("\nDRY RUN: No files were changed.")
        print("Run with --apply to write the migrated YAML.")
        return

    backup_path = YAML_PATH.with_suffix(".yaml.bak")

    if backup_path.exists():
        raise FileExistsError(
            f"Backup already exists: {backup_path}. "
            "Inspect it before proceeding."
        )

    shutil.copy2(YAML_PATH, backup_path)

    temporary_path = YAML_PATH.with_suffix(".yaml.tmp")
    temporary_path.write_text(migrated_text, encoding="utf-8")
    temporary_path.replace(YAML_PATH)

    print("\nMigration applied successfully.")
    print("Backup:", backup_path)
    print("Updated:", YAML_PATH)


if __name__ == "__main__":
    main()
