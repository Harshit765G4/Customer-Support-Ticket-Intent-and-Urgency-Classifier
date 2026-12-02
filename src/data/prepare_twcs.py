
"""
Build a PII-masked, inbound-only assisted-annotation queue
from the Customer Support on Twitter dataset.

The script deliberately does not download Kaggle data.

Users must obtain the dataset under its applicable terms
and place twcs.csv in data/raw/.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sqlite3
import tempfile

from pathlib import Path

from src.data.common import (
    mask_pii,
    review_flags,
    stable_id,
    raw_text_sha256,
)


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_INPUT = (
    ROOT / "data" / "raw" / "twcs.csv"
)

DEFAULT_OUT = (
    ROOT / "data" / "interim" / "twcs_annotation_queue.csv"
)

REQUIRED_COLUMNS = {
    "tweet_id",
    "author_id",
    "inbound",
    "created_at",
    "text",
    "response_tweet_id",
    "in_response_to_tweet_id",
}


# ============================================================
# HELPERS
# ============================================================

def as_bool(value: str) -> bool:
    """Convert TWCS inbound values to boolean."""

    return str(value).strip().casefold() in {
        "true",
        "1",
        "yes",
        "y",
    }


def conversation_root(
    connection: sqlite3.Connection,
    tweet_id: str,
    max_hops: int = 10000,
) -> str:
    """
    Resolve a tweet to its earliest reachable conversation node.

    Behaviour:

    1. Follow in_response_to_tweet_id parent pointers.
    2. Stop at missing parents.
    3. Handle cycles deterministically.
    4. Raise an error for excessively long chains.

    For cyclic references, the lexicographically smallest
    member of the detected cycle is used as a fallback.

    This fallback is for malformed graph data, not proof
    that the corresponding conversation is valid.
    """

    current = str(tweet_id).strip()

    if not current:
        raise ValueError("tweet_id cannot be empty")

    path: list[str] = []
    positions: dict[str, int] = {}

    for _ in range(max_hops):

        # Detect an existing cycle.
        if current in positions:

            cycle_start = positions[current]
            cycle_nodes = path[cycle_start:]

            return min(cycle_nodes)

        positions[current] = len(path)
        path.append(current)

        row = connection.execute(
            """
            SELECT parent_id
            FROM tweet_links
            WHERE tweet_id = ?
            """,
            (current,),
        ).fetchone()

        # Reached a root or a node without a parent.
        if not row or not row[0]:
            return current

        parent = str(row[0]).strip()

        if not parent:
            return current

        current = parent

    raise RuntimeError(
        f"Conversation chain exceeded {max_hops} hops "
        f"for tweet {tweet_id}"
    )


# ============================================================
# MAIN DATA PREPARATION
# ============================================================

def prepare(
    input_path: Path,
    output_path: Path,
    sample_size: int = 2000,
    seed: int = 42,
) -> dict:
    """
    Prepare an inbound-only TWCS annotation queue.

    Processing:

    1. Validate the input file and schema.
    2. Build the tweet-parent graph in temporary SQLite.
    3. Filter inbound messages.
    4. Validate message IDs and text.
    5. Apply PII masking.
    6. Track PII incidence by inbound row.
    7. Deduplicate using original text hashes.
    8. Select a reservoir sample.
    9. Resolve conversation IDs.
    10. Export an unlabelled annotation queue.
    11. Generate a machine-readable audit report.
    """

    if not input_path.exists():
        raise FileNotFoundError(
            f"TWCS file not found: {input_path}. "
            "Download it manually from Kaggle after reviewing "
            "its terms, then place it at data/raw/twcs.csv."
        )

    if sample_size < 1:
        raise ValueError("sample_size must be >= 1")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Reproducible random sampling.
    rng = random.Random(seed)

    # Reservoir sample.
    sample: list[dict] = []

    # Audit counters.
    rows_seen = 0
    inbound_seen = 0
    unique_inbound = 0

    exact_duplicates = 0
    empty_text_rows = 0
    missing_tweet_id_rows = 0
    duplicate_tweet_id_rows = 0

    pii_rows_by_category: dict[str, int] = {}

    # ========================================================
    # TEMPORARY DATABASE
    # ========================================================

    with tempfile.TemporaryDirectory(
        prefix="twcs_phase1_"
    ) as tmpdir:

        db_path = Path(tmpdir) / "links.sqlite3"

        connection = sqlite3.connect(db_path)

        try:

            connection.execute(
                "PRAGMA journal_mode=WAL"
            )

            connection.execute(
                """
                CREATE TABLE tweet_links (
                    tweet_id TEXT PRIMARY KEY,
                    parent_id TEXT
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE seen_raw_texts (
                    text_hash TEXT PRIMARY KEY
                )
                """
            )

            # =================================================
            # READ DATASET
            # =================================================

            with input_path.open(
                "r",
                newline="",
                encoding="utf-8-sig",
            ) as handle:

                reader = csv.DictReader(handle)

                columns = set(reader.fieldnames or [])

                missing = sorted(
                    REQUIRED_COLUMNS - columns
                )

                if missing:
                    raise ValueError(
                        f"TWCS schema mismatch. "
                        f"Missing columns: {missing}"
                    )

                for row in reader:

                    rows_seen += 1

                    tweet_id = str(
                        row.get("tweet_id") or ""
                    ).strip()

                    parent_id = str(
                        row.get("in_response_to_tweet_id") or ""
                    ).strip()

                    # -----------------------------------------
                    # BUILD CONVERSATION GRAPH
                    # -----------------------------------------

                    if tweet_id:

                        cursor = connection.execute(
                            """
                            INSERT OR IGNORE INTO tweet_links
                            (tweet_id, parent_id)
                            VALUES (?, ?)
                            """,
                            (
                                tweet_id,
                                parent_id or None,
                            ),
                        )

                        if cursor.rowcount == 0:
                            duplicate_tweet_id_rows += 1

                    # -----------------------------------------
                    # FILTER INBOUND MESSAGES
                    # -----------------------------------------

                    if not as_bool(row.get("inbound", "")):
                        continue

                    inbound_seen += 1

                    # A missing tweet ID prevents reliable
                    # ticket identity and conversation mapping.
                    if not tweet_id:
                        missing_tweet_id_rows += 1
                        continue

                    raw_text = row.get("text") or ""

                    if not raw_text.strip():
                        empty_text_rows += 1
                        continue

                    # -----------------------------------------
                    # HASH ORIGINAL TEXT BEFORE MASKING
                    # -----------------------------------------

                    raw_digest = raw_text_sha256(
                        raw_text
                    )

                    # -----------------------------------------
                    # PII MASKING
                    # -----------------------------------------

                    masked_text, pii_categories = mask_pii(
                        raw_text
                    )

                    if not masked_text:
                        empty_text_rows += 1
                        continue

                    # Count rows containing each PII category.
                    # Count BEFORE deduplication, exactly once.
                    for category in pii_categories:

                        pii_rows_by_category[category] = (
                            pii_rows_by_category.get(category, 0) + 1
                        )

                    # -----------------------------------------
                    # EXACT ORIGINAL-TEXT DEDUPLICATION
                    # -----------------------------------------

                    cursor = connection.execute(
                        """
                        INSERT OR IGNORE INTO seen_raw_texts
                        (text_hash)
                        VALUES (?)
                        """,
                        (raw_digest,),
                    )

                    if cursor.rowcount == 0:

                        exact_duplicates += 1
                        continue

                    unique_inbound += 1

                    # -----------------------------------------
                    # RESERVOIR SAMPLING
                    # -----------------------------------------

                    candidate = {
                        "tweet_id": tweet_id,
                        "text": masked_text,
                        "parent_id": parent_id,
                        "pii_categories": pii_categories,
                    }

                    if len(sample) < sample_size:

                        sample.append(candidate)

                    else:

                        index = rng.randrange(
                            unique_inbound
                        )

                        if index < sample_size:
                            sample[index] = candidate

                    # Periodic database commits.
                    if rows_seen % 100000 == 0:
                        connection.commit()

            connection.commit()

            # =================================================
            # EXPORT ANNOTATION QUEUE
            # =================================================

            fieldnames = [
                "ticket_id",
                "conversation_id",
                "source",
                "text",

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
                "ai_assist_model",

                "review_flags",
                "annotation_status",
            ]

            with output_path.open(
                "w",
                newline="",
                encoding="utf-8",
            ) as out_handle:

                writer = csv.DictWriter(
                    out_handle,
                    fieldnames=fieldnames,
                    extrasaction="raise",
                )

                writer.writeheader()

                for item in sample:

                    # Resolve conversation root.
                    root_id = conversation_root(
                        connection,
                        item["tweet_id"],
                    )

                    # Generate annotation review hints.
                    flags = review_flags(
                        item["text"],
                        item["pii_categories"],
                    )

                    writer.writerow({

                        "ticket_id": (
                            f"twcs_{stable_id('tweet', item['tweet_id'])}"
                        ),

                        "conversation_id": (
                            f"twcsconv_{stable_id('conversation', root_id)}"
                        ),

                        "source": (
                            "Customer Support on Twitter "
                            "(Kaggle thoughtvector)"
                        ),

                        "text": item["text"],

                        # Human annotation fields.
                        "intent_annotator_1": "",
                        "urgency_annotator_1": "",

                        "intent_annotator_2": "",
                        "urgency_annotator_2": "",

                        # Final adjudicated labels.
                        "adjudicated_intent": "",
                        "adjudicated_urgency": "",

                        "secondary_intents": "",
                        "secondary_intent_notes": "",

                        # AI-assisted suggestions.
                        "ai_assist_intent": "",
                        "ai_assist_urgency": "",
                        "ai_assist_rationale": "",
                        "ai_assist_model": "",

                        # Review metadata.
                        "review_flags": flags,
                        "annotation_status": "unlabelled",
                    })

        finally:
            connection.close()

    # ========================================================
    # AUDIT REPORT
    # ========================================================

    audit = {

        "source": (
            "Kaggle thoughtvector/customer-support-on-twitter"
        ),

        "input_file": str(input_path),

        "license_declared_by_kaggle": "CC BY-NC-SA 4.0",

        "commercial_use_note": (
            "Review the dataset's applicable terms and obtain "
            "appropriate permission before public or commercial "
            "deployment of derived artifacts."
        ),

        "rows_seen": rows_seen,

        "inbound_rows_seen": inbound_seen,

        "unique_exact_text_inbound_rows": unique_inbound,

        "exact_raw_text_duplicates_skipped": exact_duplicates,

        "empty_text_rows_skipped": empty_text_rows,

        "missing_tweet_id_rows_skipped": missing_tweet_id_rows,

        "duplicate_tweet_id_rows_in_source": duplicate_tweet_id_rows,

        "sample_size_requested": sample_size,

        "sample_size_written": len(sample),

        "random_seed": seed,

        "deduplication_method": (
            "SHA-256 of original unmasked text. "
            "Exact duplicates only; case, whitespace and URL "
            "differences are preserved."
        ),

        "conversation_ids": (
            "Computed by following in_response_to_tweet_id "
            "parent pointers. Missing parents terminate at the "
            "missing parent ID. Cycles use the lexicographically "
            "smallest cycle member as a deterministic fallback."
        ),

        "inbound_rows_with_pii_by_category": dict(
            sorted(pii_rows_by_category.items())
        ),

        "labels_assigned_automatically": False,

        "output": str(output_path),
    }

    # Save audit report.
    audit_path = output_path.with_suffix(
        ".audit.json"
    )

    audit_path.write_text(
        json.dumps(audit, indent=2) + "\n",
        encoding="utf-8",
    )

    return audit


# ============================================================
# COMMAND-LINE INTERFACE
# ============================================================

def main() -> None:

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
    )

    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
    )

    parser.add_argument(
        "--sample-size",
        type=int,
        default=2000,
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    args = parser.parse_args()

    audit = prepare(
        input_path=args.input,
        output_path=args.out,
        sample_size=args.sample_size,
        seed=args.seed,
    )

    print(
        json.dumps(
            audit,
            indent=2
        )
    )


if __name__ == "__main__":
    main()
