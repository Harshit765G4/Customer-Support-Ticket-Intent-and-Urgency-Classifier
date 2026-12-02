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

    if len(intents) != len(set(intents)):
        raise ValueError("Duplicate intent labels found")

    if len(urgencies) != len(set(urgencies)):
        raise ValueError("Duplicate urgency labels found")

    if len(intents) != 4 or len(urgencies) != 4:
        raise ValueError(
            "Expected exactly four intent and four urgency classes"
        )

    return {
        "intents": frozenset(intents),
        "urgencies": tuple(urgencies),
        "schema_version": config.get("schema_version"),
    }


SCHEMA = load_label_schema()

INTENTS = SCHEMA["intents"]
URGENCIES = SCHEMA["urgencies"]
SCHEMA_VERSION = SCHEMA["schema_version"]