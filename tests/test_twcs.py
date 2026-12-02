import csv
import json
from pathlib import Path

from src.data.prepare_twcs import prepare


def _write_twcs(path: Path):
    fields = [
        "tweet_id", "author_id", "inbound", "created_at", "text",
        "response_tweet_id", "in_response_to_tweet_id"
    ]
    rows = [
        ["1", "company", "false", "2017-10-01", "How can we help?", "2", ""],
        ["2", "customer", "true", "2017-10-01", "I was charged twice. Email a@example.com", "3", "1"],
        ["3", "company", "false", "2017-10-01", "We can investigate.", "4", "2"],
        ["4", "customer", "true", "2017-10-01", "The payment was charged twice", "", "3"],
        ["5", "customer", "true", "2017-10-02", "Login is not working, call +1 212 555 0199", "", ""],
        ["6", "customer", "true", "2017-10-02", "I was charged twice. Email a@example.com", "", ""],
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)


def test_twcs_prepare_filters_inbound_masks_deduplicates_and_groups(tmp_path):
    raw = tmp_path / "twcs.csv"
    out = tmp_path / "annotation.csv"
    _write_twcs(raw)
    report = prepare(raw, out, sample_size=10, seed=11)
    with out.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3  # Exact original-text duplicate removed
    assert report["rows_seen"] == 6
    assert report["inbound_rows_seen"] == 4
    assert report["exact_raw_text_duplicates_skipped"] == 1
    assert all(row["intent_annotator_1"] == "" for row in rows)
    assert all(row["adjudicated_intent"] == "" for row in rows)
    assert all(row["ai_assist_intent"] == "" for row in rows)
    assert any("[EMAIL]" in row["text"] for row in rows)
    assert any("[PHONE]" in row["text"] for row in rows)
    same_thread = [r for r in rows if "charged twice" in r["text"]]
    assert len(same_thread) == 2
    assert same_thread[0]["conversation_id"] == same_thread[1]["conversation_id"]
    audit = json.loads(out.with_suffix(".audit.json").read_text(encoding="utf-8"))
    assert audit["labels_assigned_automatically"] is False
