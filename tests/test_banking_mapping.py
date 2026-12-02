import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_banking77_mapping_covers_published_77_labels_without_complaint():
    doc = json.loads((ROOT / "configs" / "banking77_mapping.json").read_text(encoding="utf-8"))
    entries = doc["mapping"]
    excluded = doc["excluded"]
    assert len(entries) + len(excluded) == 77
    assert set(entries).isdisjoint(excluded)
    assert {v["target_intent"] for v in entries.values()} <= {"billing", "technical", "general"}
    assert not any(v["target_intent"] == "complaint" for v in entries.values())
    assert {"compromised_card", "lost_or_stolen_card", "lost_or_stolen_phone", "card_swallowed"} == set(excluded)
    assert all(v["reason"] for v in entries.values())
    assert all(v["reason"] for v in excluded.values())
