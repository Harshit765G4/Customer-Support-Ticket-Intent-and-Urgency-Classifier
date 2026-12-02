"""Find near-duplicate text pairs across one or more prepared CSV exports.

Pairs are flagged for review; this utility never deletes rows automatically.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

from src.data.common import normalize_for_hash


def audit(paths: list[Path], output_path: Path, text_column: str = "text", threshold: float = 0.90) -> dict:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    records: list[dict] = []
    for path in paths:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or [])
            if text_column not in columns:
                raise ValueError(f"{path}: missing text column {text_column!r}")
            for row in reader:
                text = row.get(text_column, "") or ""
                normalized = normalize_for_hash(text)
                if normalized:
                    records.append({
                        "source_file": path.name,
                        "ticket_id": row.get("ticket_id", ""),
                        "source": row.get("source", ""),
                        "text": text,
                        "normalized": normalized,
                    })
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if len(records) < 2:
        result = {"rows": len(records), "near_duplicate_pairs": [], "threshold": threshold}
        output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result

    exact_groups: dict[str, list[int]] = {}
    for idx, row in enumerate(records):
        exact_groups.setdefault(row["normalized"], []).append(idx)
    exact_pairs: list[dict] = []
    for group_indices in exact_groups.values():
        if len(group_indices) < 2:
            continue
        for pos, left_idx in enumerate(group_indices):
            for right_idx in group_indices[pos + 1:]:
                left, right = records[left_idx], records[right_idx]
                exact_pairs.append({
                    "ticket_id_a": left["ticket_id"], "source_file_a": left["source_file"],
                    "ticket_id_b": right["ticket_id"], "source_file_b": right["source_file"],
                    "review_action": "remove_or_exclude_duplicate_before_combining_sources"
                })

    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, dtype=np.float32)
    matrix = vectorizer.fit_transform([r["normalized"] for r in records])
    neighbors = NearestNeighbors(metric="cosine", algorithm="brute", n_neighbors=min(6, len(records)))
    neighbors.fit(matrix)
    distances, indices = neighbors.kneighbors(matrix)

    pairs: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for left_idx, (row_distances, row_indices) in enumerate(zip(distances, indices)):
        for distance, right_idx in zip(row_distances, row_indices):
            right_idx = int(right_idx)
            if left_idx == right_idx:
                continue
            pair_key = tuple(sorted((left_idx, right_idx)))
            if pair_key in seen:
                continue
            seen.add(pair_key)
            left = records[pair_key[0]]
            right = records[pair_key[1]]
            # Exclude exact normalized duplicates; they are handled by exact dedup.
            if left["normalized"] == right["normalized"]:
                continue
            similarity = 1.0 - float(distance)
            if similarity >= threshold:
                pairs.append({
                    "ticket_id_a": left["ticket_id"],
                    "source_file_a": left["source_file"],
                    "source_a": left["source"],
                    "ticket_id_b": right["ticket_id"],
                    "source_file_b": right["source_file"],
                    "source_b": right["source"],
                    "similarity": round(similarity, 5),
                    "review_action": "manual_review_before_split_or_merge"
                })
    pairs.sort(key=lambda item: item["similarity"], reverse=True)
    result = {
        "rows": len(records),
        "threshold": threshold,
        "method": "character n-gram TF-IDF cosine similarity; top 5 neighbors per row",
        "exact_duplicate_pair_count": len(exact_pairs),
        "exact_duplicate_pairs": exact_pairs,
        "near_duplicate_pair_count": len(pairs),
        "near_duplicate_pairs": pairs,
        "automatic_deletion": False
    }
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--text-col", default="text")
    parser.add_argument("--threshold", type=float, default=0.90)
    parser.add_argument("--out", type=Path, default=Path("data/interim/near_duplicate_audit.json"))
    args = parser.parse_args()
    result = audit(args.inputs, args.out, args.text_col, args.threshold)
    print(json.dumps({k: v for k, v in result.items() if k not in {"near_duplicate_pairs", "exact_duplicate_pairs"}}, indent=2))


if __name__ == "__main__":
    main()
