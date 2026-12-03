from __future__ import annotations

import argparse
import ast
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

import yaml

OLD_VERSION = "1.0.4-candidate"
NEW_VERSION = "1.0.5-candidate"
EXPECTED_ACTIVATION = "not_approved_for_training"
MAPPING_PATH = Path("configs/source_label_mapping.yaml")
TEST_PATH = Path("tests/test_label_mapping.py")
BACKUP_SUFFIX = ".bak_v1_0_5"

TARGET_RATIONALE = (
    "Reviewed examples ask how to initiate or move money into an account. "
    "They are procedural transfer how-to requests without a failed, pending, "
    "disputed, or charged transaction; this fits general account guidance."
)

NEW_TEST_NAME = "test_transfer_into_account_is_provisional_general_guidance"
NEW_TEST = '''def test_transfer_into_account_is_provisional_general_guidance():
    result = map_source_intent("banking77", "transfer_into_account")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
'''


def read_text_preserve_newlines(path: Path) -> tuple[str, str, bool]:
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, newline, has_bom


def _line_body(line: str) -> str:
    return line.rstrip("\r\n")


def _indent(line: str) -> int:
    body = _line_body(line)
    return len(body) - len(body.lstrip(" "))


def banking_section_bounds(lines: list[str]) -> tuple[int, int]:
    starts = [i for i, line in enumerate(lines) if _line_body(line) == "  banking77:"]
    if len(starts) != 1:
        raise ValueError(f"Expected one sources.banking77 section; found {len(starts)}.")
    start = starts[0]
    end = len(lines)
    for i in range(start + 1, len(lines)):
        body = _line_body(lines[i])
        if body and _indent(lines[i]) == 2 and body.endswith(":"):
            end = i
            break
    return start, end


def candidates_section_bounds(lines: list[str]) -> tuple[int, int]:
    banking_start, banking_end = banking_section_bounds(lines)
    starts = [
        i for i in range(banking_start + 1, banking_end)
        if _line_body(lines[i]) == "    candidates:"
    ]
    if len(starts) != 1:
        raise ValueError(f"Expected one sources.banking77.candidates section; found {len(starts)}.")
    start = starts[0] + 1
    end = banking_end
    for i in range(start, banking_end):
        body = _line_body(lines[i])
        if body and _indent(lines[i]) == 4 and body.endswith(":"):
            end = i
            break
    return start, end


def replace_candidate_block(lines: list[str], label: str, replacement: str, newline: str) -> list[str]:
    start, end = candidates_section_bounds(lines)
    key = f"      {label}:"
    matches = [i for i in range(start, end) if _line_body(lines[i]) == key]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one Banking77 candidate entry for {label}; found {len(matches)}.")

    block_start = matches[0]
    block_end = end
    for i in range(block_start + 1, end):
        body = _line_body(lines[i])
        if not body.strip():
            continue
        indentation = _indent(lines[i])
        if indentation == 6 and body.endswith(":"):
            block_end = i
            break
        if indentation <= 4:
            block_end = i
            break

    replacement_lines = [part + newline for part in replacement.split("\n")]
    return lines[:block_start] + replacement_lines + lines[block_end:]


def update_yaml_text(original: str, newline: str) -> str:
    parsed = yaml.safe_load(original)
    if not isinstance(parsed, dict):
        raise ValueError("Mapping YAML root must be a mapping.")
    if parsed.get("activation_status") != EXPECTED_ACTIVATION:
        raise ValueError(
            f"Global activation must remain {EXPECTED_ACTIVATION!r}; "
            f"found {parsed.get('activation_status')!r}."
        )

    banking = parsed.get("sources", {}).get("banking77")
    if not isinstance(banking, dict):
        raise ValueError("sources.banking77 is missing or invalid.")
    if banking.get("mapping_version") != OLD_VERSION:
        raise ValueError(
            f"Expected Banking77 version {OLD_VERSION!r}; "
            f"found {banking.get('mapping_version')!r}."
        )

    candidates = banking.get("candidates")
    if not isinstance(candidates, dict):
        raise ValueError("sources.banking77.candidates must be a mapping.")

    status_counts = Counter(entry.get("mapping_status") for entry in candidates.values())
    expected_counts = Counter({"candidate_provisional": 66, "needs_review": 7})
    if status_counts != expected_counts:
        raise ValueError(
            "Expected 66 provisional / 7 needs_review before this revision; "
            f"found {dict(status_counts)}. Refusing to continue."
        )

    current = candidates.get("transfer_into_account")
    if not isinstance(current, dict):
        raise ValueError("transfer_into_account mapping is missing or invalid.")
    current_state = (current.get("canonical_intent"), current.get("mapping_status"))
    allowed_current_states = {
        ("billing", "candidate_provisional"),
        ("general", "candidate_provisional"),
    }
    if current_state not in allowed_current_states:
        raise ValueError(
            "Expected transfer_into_account to be billing or general with "
            "candidate_provisional status; "
            f"found {current_state}."
        )

    lines = original.splitlines(keepends=True)
    replacement = (
        "      transfer_into_account:\n"
        "        canonical_intent: general\n"
        "        mapping_status: candidate_provisional\n"
        f"        rationale: {TARGET_RATIONALE!r}"
    )
    # YAML supports single-quoted scalars; escape any embedded single quotes safely.
    replacement = replacement.replace(f"rationale: {TARGET_RATIONALE!r}",
                                      "rationale: '" + TARGET_RATIONALE.replace("'", "''") + "'")
    lines = replace_candidate_block(lines, "transfer_into_account", replacement, newline)

    banking_start, banking_end = banking_section_bounds(lines)
    version_matches = [
        i for i in range(banking_start + 1, banking_end)
        if re.fullmatch(r"    mapping_version:\s*['\"]?1\.0\.4-candidate['\"]?\s*", _line_body(lines[i]))
    ]
    if len(version_matches) != 1:
        raise ValueError(f"Expected one Banking77 mapping_version line; found {len(version_matches)}.")
    lines[version_matches[0]] = f"    mapping_version: {NEW_VERSION}{newline}"

    updated = "".join(lines)
    after = yaml.safe_load(updated)
    after_banking = after["sources"]["banking77"]
    after_candidates = after_banking["candidates"]
    after_counts = Counter(entry.get("mapping_status") for entry in after_candidates.values())

    if after_counts != expected_counts:
        raise ValueError(f"Post-update mapping-status counts changed: {dict(after_counts)}")
    if after.get("activation_status") != EXPECTED_ACTIVATION:
        raise ValueError("Global activation status changed unexpectedly.")
    if after_banking.get("mapping_version") != NEW_VERSION:
        raise ValueError("Banking77 mapping version was not updated correctly.")
    updated_entry = after_candidates["transfer_into_account"]
    if (updated_entry.get("canonical_intent"), updated_entry.get("mapping_status")) != (
        "general", "candidate_provisional"
    ):
        raise ValueError("Updated transfer_into_account mapping failed validation.")
    if "initiate or move money into an account" not in updated_entry.get("rationale", ""):
        raise ValueError("Updated transfer_into_account rationale failed validation.")

    # Preserve the other three decisions introduced in v1.0.4.
    expected_unchanged = {
        "automatic_top_up": ("general", "candidate_provisional"),
        "top_up_limits": ("general", "candidate_provisional"),
        "apple_pay_or_google_pay": (None, "needs_review"),
        "get_physical_card": ("general", "candidate_provisional"),
    }
    for label, expected in expected_unchanged.items():
        entry = after_candidates.get(label)
        actual = (entry.get("canonical_intent"), entry.get("mapping_status")) if isinstance(entry, dict) else None
        if actual != expected:
            raise ValueError(f"Unexpected v1.0.4 mapping for {label}: expected {expected}, found {actual}.")

    return updated


def update_test_text(original: str, newline: str) -> tuple[str, bool]:
    if "map_source_intent" not in original:
        raise ValueError("Test file does not appear to use map_source_intent; refusing to modify it.")
    if "test_banking77_mapping_status_counts" not in original:
        raise ValueError("Could not find the Banking77 mapping-status test; refusing to modify the test file.")

    existing = re.search(rf"(?m)^def\s+{re.escape(NEW_TEST_NAME)}\s*\(", original)
    if existing:
        # Idempotent only when the existing regression test checks both target values.
        start = existing.start()
        next_function = re.search(r"(?m)^def\s+test_[A-Za-z0-9_]+\s*\(", original[existing.end():])
        end = existing.end() + next_function.start() if next_function else len(original)
        body = original[start:end]
        if 'result["canonical_intent"] == "general"' not in body or 'result["mapping_status"] == "candidate_provisional"' not in body:
            raise ValueError(f"Existing {NEW_TEST_NAME} does not assert the expected mapping; refusing to continue.")
        ast.parse(original)
        return original, False

    updated = original.rstrip("\r\n") + newline * 2 + NEW_TEST.replace("\n", newline) + newline
    ast.parse(updated)
    return updated, True


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + BACKUP_SUFFIX)


def write_temp(path: Path, text: str, newline: str, has_bom: bool) -> Path:
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    temp_path = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            payload = text.replace("\r\n", "\n").replace("\n", newline).encode("utf-8")
            if has_bom:
                payload = b"\xef\xbb\xbf" + payload
            handle.write(payload)
        return temp_path
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply Banking77 candidate mapping revision 1.0.5 safely.")
    parser.add_argument("--apply", action="store_true", help="Write changes; default is preview only.")
    args = parser.parse_args()

    if not MAPPING_PATH.is_file() or not TEST_PATH.is_file():
        print("ERROR: Run from the project root containing configs/ and tests/.", file=sys.stderr)
        return 2

    yaml_original, yaml_newline, yaml_bom = read_text_preserve_newlines(MAPPING_PATH)
    tests_original, tests_newline, tests_bom = read_text_preserve_newlines(TEST_PATH)

    parsed_before = yaml.safe_load(yaml_original)
    prior_intent = parsed_before["sources"]["banking77"]["candidates"]["transfer_into_account"]["canonical_intent"]
    yaml_updated = update_yaml_text(yaml_original, yaml_newline)
    tests_updated, test_added = update_test_text(tests_original, tests_newline)

    print("Banking77 mapping revision preview")
    print(f"  Version: {OLD_VERSION} -> {NEW_VERSION}")
    print(f"  transfer_into_account: {prior_intent} -> general (still candidate_provisional)")
    print("  Candidate status counts: 66 provisional / 7 needs_review (unchanged)")
    print("  Other v1.0.4 mapping decisions: preserved")
    print(f"  Regression test {'added' if test_added else 'already present'}: {NEW_TEST_NAME}")
    print(f"  Global activation: {EXPECTED_ACTIVATION} (unchanged)")

    if not args.apply:
        print("\nPREVIEW ONLY: no files were changed. Re-run with --apply after reviewing.")
        return 0

    for path in (MAPPING_PATH, TEST_PATH):
        backup = backup_path(path)
        if backup.exists():
            raise FileExistsError(f"Backup already exists; refusing to overwrite: {backup}")

    yaml_temp = write_temp(MAPPING_PATH, yaml_updated, yaml_newline, yaml_bom)
    tests_temp = write_temp(TEST_PATH, tests_updated, tests_newline, tests_bom)
    backups: list[tuple[Path, Path]] = []
    try:
        for path in (MAPPING_PATH, TEST_PATH):
            backup = backup_path(path)
            shutil.copy2(path, backup)
            backups.append((path, backup))
        os.replace(yaml_temp, MAPPING_PATH)
        os.replace(tests_temp, TEST_PATH)
    except Exception:
        rollback_errors = []
        for path, backup in reversed(backups):
            try:
                if backup.exists():
                    shutil.copy2(backup, path)
            except Exception as rollback_error:  # pragma: no cover - environment-specific failure
                rollback_errors.append(f"{path}: {rollback_error}")
        if rollback_errors:
            print("ROLLBACK WARNING:", "; ".join(rollback_errors), file=sys.stderr)
        raise
    finally:
        yaml_temp.unlink(missing_ok=True)
        tests_temp.unlink(missing_ok=True)

    print("\nAPPLIED. Backups created:")
    print(" ", backup_path(MAPPING_PATH))
    print(" ", backup_path(TEST_PATH))
    print("\nNext validation commands:")
    print("  python -m pytest tests/test_label_mapping.py -v")
    print("  python -m pytest -ra")
    print("  python -m src.data.prepare_banking77 --out data/interim/banking77_train_mapping_audit_v4.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
