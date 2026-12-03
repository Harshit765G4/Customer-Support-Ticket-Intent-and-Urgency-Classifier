"""Conservative source-label mapping for the customer support classifier.

Candidate mappings are suggestions, not approved training labels.
This module does not modify source datasets or create gold annotations.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from src.data.label_schema import INTENTS

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "configs" / "source_label_mapping.yaml"

# Candidate statuses are deliberately distinct from approved statuses.
CANDIDATE_MAPPING_STATUSES = {
    "candidate_provisional",
    "candidate_direct",
    "candidate_high_confidence",
}

REVIEW_MAPPING_STATUSES = {
    "needs_review",
    "candidate_needs_review",
}

APPROVED_MAPPING_STATUSES = {
    "direct",
    "mapped_high_confidence",
    "human_adjudicated",
}

NON_TRAINING_MAPPING_STATUSES = {
    "excluded",
    "unmapped",
}

ALLOWED_MAPPING_STATUSES = (
    CANDIDATE_MAPPING_STATUSES
    | REVIEW_MAPPING_STATUSES
    | APPROVED_MAPPING_STATUSES
    | NON_TRAINING_MAPPING_STATUSES
)

ALLOWED_ACTIVATION_STATUSES = {
    "not_approved_for_training",
    "approved_for_training",
}


def _validate_non_empty_string(
    value: Any,
    field_name: str,
    context: str,
) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{field_name} must be a non-empty string in {context}."
        )


def _validate_mapping_entry(
    entry: Any,
    context: str,
    *,
    excluded_section: bool = False,
) -> None:
    """Validate a candidate, excluded, or fallback mapping entry."""
    if not isinstance(entry, dict):
        raise ValueError(f"Invalid mapping entry: {context}")

    if "mapping_status" not in entry:
        raise ValueError(
            f"Missing mapping_status in mapping entry: {context}"
        )

    status = entry["mapping_status"]
    if not isinstance(status, str) or status not in ALLOWED_MAPPING_STATUSES:
        raise ValueError(
            f"Unsupported mapping_status {status!r} in {context}. "
            f"Allowed statuses: {sorted(ALLOWED_MAPPING_STATUSES)}"
        )

    if "canonical_intent" not in entry:
        raise ValueError(
            f"Missing canonical_intent in mapping entry: {context}"
        )

    target = entry["canonical_intent"]

    if target is not None:
        if not isinstance(target, str) or target not in INTENTS:
            raise ValueError(
                f"Invalid canonical intent {target!r} in {context}."
            )

    if excluded_section and status != "excluded":
        raise ValueError(
            f"Entries in the excluded section must use status 'excluded': "
            f"{context}"
        )

    if status == "excluded" and not excluded_section:
        raise ValueError(
            f"Status 'excluded' must appear in the excluded section: "
            f"{context}"
        )

    if status in REVIEW_MAPPING_STATUSES | NON_TRAINING_MAPPING_STATUSES:
        if target is not None:
            raise ValueError(
                f"Status {status!r} must not have a canonical target: "
                f"{context}"
            )

    if status in APPROVED_MAPPING_STATUSES | CANDIDATE_MAPPING_STATUSES:
        if target is None:
            raise ValueError(
                f"Status {status!r} requires a canonical target: {context}"
            )

    rationale = entry.get("rationale", "")
    if not isinstance(rationale, str):
        raise ValueError(f"rationale must be a string in {context}.")

    rule_id = entry.get("mapping_rule_id")
    if rule_id is not None and (
        not isinstance(rule_id, str) or not rule_id.strip()
    ):
        raise ValueError(
            f"mapping_rule_id must be a non-empty string when provided: "
            f"{context}"
        )


def load_mapping_config(
    config_path: Path | str = DEFAULT_CONFIG_PATH,
) -> dict[str, Any]:
    """Load and strictly validate the source-label mapping configuration."""
    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Mapping configuration not found: {path}"
        )

    with path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    if not isinstance(config, dict):
        raise ValueError(
            "Mapping configuration must be a YAML mapping."
        )

    mapping_version = config.get("mapping_version")
    _validate_non_empty_string(
        mapping_version,
        "mapping_version",
        "root configuration",
    )

    activation_status = config.get("activation_status")
    if (
        not isinstance(activation_status, str)
        or activation_status not in ALLOWED_ACTIVATION_STATUSES
    ):
        raise ValueError(
            f"Unsupported activation_status {activation_status!r}. "
            f"Allowed values: {sorted(ALLOWED_ACTIVATION_STATUSES)}"
        )

    configured_intents = config.get("canonical_intents")
    if configured_intents is not None:
        if (
            not isinstance(configured_intents, list)
            or not all(isinstance(item, str) for item in configured_intents)
        ):
            raise ValueError(
                "canonical_intents must be a list of strings."
            )

        if set(configured_intents) != set(INTENTS):
            raise ValueError(
                "canonical_intents in the mapping config must match the "
                f"project intent schema. Config={sorted(configured_intents)}; "
                f"schema={sorted(INTENTS)}"
            )

    sources = config.get("sources")
    if not isinstance(sources, dict) or not sources:
        raise ValueError(
            "Mapping configuration must define a non-empty sources mapping."
        )

    for source_id, source in sources.items():
        _validate_non_empty_string(
            source_id,
            "source identifier",
            "sources",
        )

        if not isinstance(source, dict):
            raise ValueError(
                f"Invalid configuration for source: {source_id}"
            )

        source_version = source.get("mapping_version")
        if source_version is not None:
            _validate_non_empty_string(
                source_version,
                "mapping_version",
                f"source {source_id}",
            )

        candidates = source.get("candidates", {})
        excluded = source.get("excluded", {})

        if not isinstance(candidates, dict) or not isinstance(excluded, dict):
            raise ValueError(
                f"Candidates and exclusions must be mappings: {source_id}"
            )

        overlap = set(candidates) & set(excluded)
        if overlap:
            raise ValueError(
                f"Labels cannot be both mapped and excluded in {source_id}: "
                f"{sorted(overlap)}"
            )

        for section_name, entries in (
            ("candidates", candidates),
            ("excluded", excluded),
        ):
            for source_label, entry in entries.items():
                _validate_non_empty_string(
                    source_label,
                    "source label",
                    f"{source_id}.{section_name}",
                )
                _validate_mapping_entry(
                    entry,
                    f"{source_id}.{source_label}",
                    excluded_section=(section_name == "excluded"),
                )

        fallback = source.get("fallback")
        if fallback is not None:
            _validate_mapping_entry(
                fallback,
                f"{source_id}.fallback",
            )

        # Sources such as TWCS may intentionally have no source-label
        # candidates because they use project human annotation instead.
        if source.get("candidates") is None:
            raise ValueError(
                f"candidates must be a mapping when provided: {source_id}"
            )

    return config


def _unmapped_result(
    source_dataset: str,
    source_label: str | None,
    mapping_version: str,
    urgency_status: str = "not_provided",
) -> dict[str, Any]:
    """Build a safe result for an unknown source or source label."""
    label_for_rule = source_label if source_label else "missing_label"

    return {
        "source_dataset": source_dataset,
        "source_label": source_label,
        "canonical_intent": None,
        "mapping_status": "unmapped",
        "mapping_rule_id": (
            f"{source_dataset}.{label_for_rule}.{mapping_version}"
        ),
        "mapping_version": mapping_version,
        "rationale": "No matching source-label mapping rule was found.",
        "training_eligible": False,
        "canonical_urgency": None,
        "urgency_mapping_status": urgency_status,
    }


def map_source_intent(
    source_dataset: str,
    source_label: str | None,
    config_path: Path | str = DEFAULT_CONFIG_PATH,
) -> dict[str, Any]:
    """Resolve a source label without silently assigning unknown labels.

    Exact source-label matching is intentional. Original label spelling
    and capitalization are preserved.
    """
    if not isinstance(source_dataset, str) or not source_dataset.strip():
        raise ValueError(
            "source_dataset must be a non-empty string."
        )

    # Validate before source lookup so malformed labels are rejected even
    # when the requested source dataset is unknown.
    if source_label is not None and not isinstance(source_label, str):
        raise ValueError(
            "source_label must be a string or None."
        )

    source_id = source_dataset.strip().lower()
    config = load_mapping_config(config_path)

    global_version = config["mapping_version"]
    source = config["sources"].get(source_id)

    if source is None:
        return _unmapped_result(
            source_id,
            source_label,
            global_version,
        )

    mapping_version = source.get("mapping_version", global_version)
    urgency_status = source.get("urgency_status", "not_provided")

    if source_label is None or not source_label.strip():
        return _unmapped_result(
            source_id,
            source_label,
            mapping_version,
            urgency_status,
        )

    original_label = source_label
    label = source_label.strip()

    candidates = source.get("candidates", {})
    excluded = source.get("excluded", {})
    fallback = source.get(
        "fallback",
        {
            "canonical_intent": None,
            "mapping_status": "unmapped",
            "rationale": "No matching source-label mapping rule was found.",
        },
    )

    if label in excluded:
        entry = excluded[label]
    elif label in candidates:
        entry = candidates[label]
    else:
        entry = fallback

    # Config validation has already checked entry shape and status.
    status = entry["mapping_status"]
    canonical_intent = entry["canonical_intent"]
    rationale = entry.get("rationale", "")

    global_activation = config["activation_status"]
    training_eligible = (
        global_activation == "approved_for_training"
        and status in APPROVED_MAPPING_STATUSES
        and canonical_intent is not None
    )

    return {
        "source_dataset": source_id,
        "source_label": original_label,
        "canonical_intent": canonical_intent,
        "mapping_status": status,
        "mapping_rule_id": (
            entry.get("mapping_rule_id")
            or f"{source_id}.{label}.{mapping_version}"
        ),
        "mapping_version": mapping_version,
        "rationale": rationale,
        "training_eligible": training_eligible,
        "canonical_urgency": None,
        "urgency_mapping_status": urgency_status,
    }
