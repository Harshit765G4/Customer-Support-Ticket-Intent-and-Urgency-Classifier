"""Centralized project taxonomy loaded from labels.yaml."""

from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "configs" / "labels.yaml"


def load_label_schema():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Label configuration not found: {CONFIG_PATH}"
        )

    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    if not isinstance(config, dict):
        raise ValueError("Invalid labels.yaml structure")

    intent_items = config.get("intent", [])
    urgency_items = config.get("urgency", [])

    intents = [
        item["id"] for item in intent_items
    ]

    urgency_items = sorted(
        urgency_items,
        key=lambda item: item["ordinal"]
    )

    urgencies = [
        item["id"] for item in urgency_items
    ]

    annotation_config = config.get("annotation", {})
    secondary_intents_enabled = annotation_config.get("secondary_intents_enabled")
    secondary_intents_format = annotation_config.get("secondary_intents_format")
    secondary_may_include_primary = annotation_config.get("secondary_intents_may_include_primary")
    adjudication_config = annotation_config.get("adjudication", {})
    scope_outcome_items = adjudication_config.get("scope_outcomes", [])

    scope_outcomes = [
        item["id"] for item in scope_outcome_items
    ]

    if len(intents) != len(set(intents)):
        raise ValueError("Duplicate intent labels found")

    if len(urgencies) != len(set(urgencies)):
        raise ValueError("Duplicate urgency labels found")

    if len(scope_outcomes) != len(set(scope_outcomes)):
        raise ValueError("Duplicate adjudication scope outcomes found")

    if len(intents) != 4 or len(urgencies) != 4:
        raise ValueError(
            "Expected exactly four intent and four urgency classes"
        )

    expected_scope_outcomes = {
        "in_scope",
        "out_of_scope",
        "needs_context",
    }

    if set(scope_outcomes) != expected_scope_outcomes:
        raise ValueError(
            "Expected adjudication scope outcomes: "
            "in_scope, out_of_scope, needs_context"
        )

    if not isinstance(secondary_intents_enabled, bool):
        raise ValueError("secondary_intents_enabled must be a boolean")
    if secondary_intents_format != "pipe_delimited":
        raise ValueError("secondary_intents_format must be pipe_delimited")
    if secondary_may_include_primary is not False:
        raise ValueError("Secondary intents must not include the primary intent")

    return {
        "intents": frozenset(intents),
        "urgencies": tuple(urgencies),
        "scope_outcomes": frozenset(scope_outcomes),
        "schema_version": config.get("schema_version"),
        "secondary_intents_enabled": secondary_intents_enabled,
        "secondary_intents_format": secondary_intents_format,
    }


SCHEMA = load_label_schema()

INTENTS = SCHEMA["intents"]
URGENCIES = SCHEMA["urgencies"]
SCOPE_OUTCOMES = SCHEMA["scope_outcomes"]
SCHEMA_VERSION = SCHEMA["schema_version"]


def parse_secondary_intents(value: str, *, primary_intent: str = "") -> tuple[str, ...]:
    """Validate and normalize pipe-delimited secondary intent labels."""
    normalized = (value or "").strip()
    if not normalized:
        return ()
    labels = tuple(label.strip() for label in normalized.split("|"))
    if any(not label for label in labels):
        raise ValueError("Secondary intents must use non-empty pipe-delimited labels")
    if len(labels) != len(set(labels)):
        raise ValueError("Secondary intents must not contain duplicates")
    invalid = sorted(set(labels) - INTENTS)
    if invalid:
        raise ValueError(f"Invalid secondary intent labels: {invalid}")
    if primary_intent and primary_intent in labels:
        raise ValueError("Secondary intents must not repeat the primary intent")
    return labels
