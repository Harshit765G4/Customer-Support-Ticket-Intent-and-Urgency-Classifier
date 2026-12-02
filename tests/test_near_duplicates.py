import csv
import json
from pathlib import Path

from src.data.audit_near_duplicates import audit


def _write(path: Path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["ticket_id", "source", "text"])
        writer.writeheader()
        writer.writerows(rows)


def test_cross_source_duplicate_audit_reports_exact_and_near_pairs(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    _write(a, [
        {"ticket_id": "a1", "source": "A", "text": "My payment was charged twice"},
        {"ticket_id": "a2", "source": "A", "text": "I cannot sign in to my account"},
    ])
    _write(b, [
        {"ticket_id": "b1", "source": "B", "text": "  MY PAYMENT WAS CHARGED TWICE "},
        {"ticket_id": "b2", "source": "B", "text": "I cannot sign in to my account today"},
    ])
    out = tmp_path / "audit.json"
    report = audit([a, b], out, threshold=0.65)
    assert report["exact_duplicate_pair_count"] == 1
    assert report["near_duplicate_pair_count"] >= 1
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["automatic_deletion"] is False
