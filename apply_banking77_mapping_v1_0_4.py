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

YAML_REPLACEMENTS = {
    "automatic_top_up": '''      automatic_top_up:
        canonical_intent: general
        mapping_status: candidate_provisional
        rationale: "Reviewed examples primarily request instructions for enabling or managing automatic top-ups; the main support action is routine feature guidance rather than financial resolution."''',
    "top_up_limits": '''      top_up_limits:
        canonical_intent: general
        mapping_status: candidate_provisional
        rationale: "Reviewed examples primarily ask about top-up limits, allowances, and rules rather than requesting resolution of a financial transaction."''',
}

NEW_TESTS = {
    "test_apple_pay_or_google_pay_remains_unresolved_due_to_mixed_intents": '''def test_apple_pay_or_google_pay_remains_unresolved_due_to_mixed_intents():
    result = map_source_intent("banking77", "apple_pay_or_google_pay")

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"
    assert result["training_eligible"] is False
''',
    "test_automatic_top_up_is_provisional_general_guidance": '''def test_automatic_top_up_is_provisional_general_guidance():
    result = map_source_intent("banking77", "automatic_top_up")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False
''',
    "test_top_up_limits_is_provisional_general_guidance": '''def test_top_up_limits_is_provisional_general_guidance():
    result = map_source_intent("banking77", "top_up_limits")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False
''',
    "test_get_physical_card_retains_general_with_pin_rationale": '''def test_get_physical_card_retains_general_with_pin_rationale():
    result = map_source_intent("banking77", "get_physical_card")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert "pin" in result["rationale"].lower()
    assert result["training_eligible"] is False
''',
}


def read_text_preserve_newlines(path: Path) -> tuple[str, str]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, newline


def candidate_section_bounds(lines: list[str]) -> tuple[int, int]:
    banking_start = next(
        (i for i, line in enumerate(lines) if line.rstrip("\r\n") == "  banking77:"),
        None,
    )
    if banking_start is None:
        raise ValueError("Could not find sources.banking77 in mapping YAML.")

    banking_end = len(lines)
    for i in range(banking_start + 1, len(lines)):
        raw = lines[i].rstrip("\r\n")
        if raw and len(raw) - len(raw.lstrip(" ")) == 2 and raw.endswith(":"):
            banking_end = i
            break

    candidates_start = next(
        (
            i for i in range(banking_start + 1, banking_end)
            if lines[i].rstrip("\r\n") == "    candidates:"
        ),
        None,
    )
    if candidates_start is None:
        raise ValueError("Could not find sources.banking77.candidates in mapping YAML.")
    return candidates_start + 1, banking_end


def replace_candidate_block(
    lines: list[str], start: int, end: int, label: str, replacement: str
) -> list[str]:
    key = f"      {label}:"
    matches = [i for i in range(start, end) if lines[i].rstrip("\r\n") == key]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one Banking77 candidate entry for {label}; found {len(matches)}."
        )

    block_start = matches[0]
    block_end = end
    for i in range(block_start + 1, end):
        raw = lines[i].rstrip("\r\n")
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent == 6 and raw.endswith(":"):
            block_end = i
            break
        if indent <= 4:
            block_end = i
            break

    replacement_lines = [line + "\n" for line in replacement.split("\n")]
    return lines[:block_start] + replacement_lines + lines[block_end:]


def update_yaml_text(original: str) -> str:
    parsed = yaml.safe_load(original)
    if not isinstance(parsed, dict):
        raise ValueError("Mapping YAML root is not a mapping.")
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
            f"Expected Banking77 version {OLD_VERSION!r}; found {banking.get('mapping_version')!r}."
        )

    candidates = banking.get("candidates")
    if not isinstance(candidates, dict):
        raise ValueError("sources.banking77.candidates must be a mapping.")

    counts = Counter(entry.get("mapping_status") for entry in candidates.values())
    expected_counts = Counter({"candidate_provisional": 66, "needs_review": 7})
    if counts != expected_counts:
        raise ValueError(
            "Expected the already-partially-reviewed 66 provisional / 7 needs_review state; "
            f"found {dict(counts)}. Refusing to continue."
        )

    expected_current = {
        "automatic_top_up": ("billing", "candidate_provisional"),
        "top_up_limits": ("billing", "candidate_provisional"),
        "apple_pay_or_google_pay": (None, "needs_review"),
        "get_physical_card": ("general", "candidate_provisional"),
    }
    for label, expected in expected_current.items():
        entry = candidates.get(label)
        actual = (
            (entry.get("canonical_intent"), entry.get("mapping_status"))
            if isinstance(entry, dict) else None
        )
        if actual != expected:
            raise ValueError(f"Unexpected current mapping for {label}: expected {expected}, found {actual}.")

    physical_rationale = candidates["get_physical_card"].get("rationale", "")
    if "pin" not in physical_rationale.lower():
        raise ValueError("get_physical_card rationale does not document the verified PIN-related examples.")

    apple_rationale = candidates["apple_pay_or_google_pay"].get("rationale", "")
    if "mixed" not in apple_rationale.lower() and "single source-level" not in apple_rationale.lower():
        raise ValueError("apple_pay_or_google_pay rationale does not document the mixed-category review decision.")

    lines = original.splitlines(keepends=True)
    for label, replacement in YAML_REPLACEMENTS.items():
        cand_start, banking_end = candidate_section_bounds(lines)
        lines = replace_candidate_block(lines, cand_start, banking_end, label, replacement)

    # Update only the Banking77 mapping version.
    banking_start = next(i for i, line in enumerate(lines) if line.rstrip("\r\n") == "  banking77:")
    _, banking_end = candidate_section_bounds(lines)
    version_matches = [
        i for i in range(banking_start + 1, banking_end)
        if re.fullmatch(r"    mapping_version:\s*['\"]?1\.0\.3-candidate['\"]?\s*", lines[i].rstrip("\r\n"))
    ]
    if len(version_matches) != 1:
        raise ValueError(f"Expected one Banking77 mapping_version line; found {len(version_matches)}.")
    lines[version_matches[0]] = "    mapping_version: 1.0.4-candidate\n"

    updated = "".join(lines)
    after = yaml.safe_load(updated)
    after_banking = after["sources"]["banking77"]
    after_counts = Counter(
        entry.get("mapping_status") for entry in after_banking["candidates"].values()
    )
    if after_counts != expected_counts:
        raise ValueError(f"Post-update status counts changed unexpectedly: {dict(after_counts)}")
    if after.get("activation_status") != EXPECTED_ACTIVATION:
        raise ValueError("Global activation status changed unexpectedly.")
    if after_banking.get("mapping_version") != NEW_VERSION:
        raise ValueError("Banking77 mapping version was not updated correctly.")
    for label, expected_intent in (("automatic_top_up", "general"), ("top_up_limits", "general")):
        entry = after_banking["candidates"][label]
        if (entry.get("canonical_intent"), entry.get("mapping_status")) != (
            expected_intent, "candidate_provisional"
        ):
            raise ValueError(f"Post-update validation failed for {label}.")
    return updated


def update_tests_text(original: str) -> tuple[str, list[str]]:
    if "map_source_intent" not in original:
        raise ValueError("Could not verify that test_label_mapping.py uses map_source_intent.")

    old_count = re.compile(
        r'(?m)^(?P<indent>[ \t]*)assert counts == \{\n'
        r'(?P=indent)[ \t]*"candidate_provisional": 67,\n'
        r'(?P=indent)[ \t]*"needs_review": 6,\n'
        r'(?P=indent)\}'
    )
    new_count = re.compile(
        r'(?m)^(?P<indent>[ \t]*)assert counts == \{\n'
        r'(?P=indent)[ \t]*"candidate_provisional": 66,\n'
        r'(?P=indent)[ \t]*"needs_review": 7,\n'
        r'(?P=indent)\}'
    )

    old_matches = list(old_count.finditer(original))
    new_matches = list(new_count.finditer(original))
    if len(old_matches) == 1 and not new_matches:
        updated = old_count.sub(
            lambda m: (
                f'{m.group("indent")}assert counts == {{\n'
                f'{m.group("indent")}    "candidate_provisional": 66,\n'
                f'{m.group("indent")}    "needs_review": 7,\n'
                f'{m.group("indent")}}}'
            ),
            original,
            count=1,
        )
    elif len(new_matches) == 1 and not old_matches:
        updated = original
    else:
        raise ValueError(
            "Could not safely identify exactly one mapping-count assertion in either 67/6 or 66/7 form. "
            f"Found old={len(old_matches)}, new={len(new_matches)}."
        )

    existing_names = set(re.findall(r"(?m)^def (test_[A-Za-z0-9_]+)\(", updated))
    added: list[str] = []
    for name, function in NEW_TESTS.items():
        if name in existing_names:
            continue
        updated = updated.rstrip() + "\n\n\n" + function + "\n"
        added.append(name)

    ast.parse(updated)
    return updated, added


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak_v1_0_4")


def write_temp(path: Path, text: str, newline: str) -> Path:
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    temp_path = Path(name)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
        handle.write(text.replace("\n", newline))
    return temp_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Complete the partially applied Banking77 1.0.4 candidate mapping revision."
    )
    parser.add_argument("--apply", action="store_true", help="Write changes; default is preview only.")
    args = parser.parse_args()

    if not MAPPING_PATH.is_file() or not TEST_PATH.is_file():
        print("ERROR: Run from the project root containing configs/ and tests/.", file=sys.stderr)
        return 2

    yaml_original, yaml_newline = read_text_preserve_newlines(MAPPING_PATH)
    tests_original, tests_newline = read_text_preserve_newlines(TEST_PATH)

    yaml_updated = update_yaml_text(yaml_original)
    tests_updated, added_tests = update_tests_text(tests_original)

    print("Banking77 mapping revision preview")
    print("  Banking77 version: 1.0.3-candidate -> 1.0.4-candidate")
    print("  Existing status counts: 66 provisional / 7 needs_review (unchanged)")
    print("  automatic_top_up: billing -> general (provisional)")
    print("  top_up_limits: billing -> general (provisional)")
    print("  apple_pay_or_google_pay: already needs_review; retained")
    print("  get_physical_card: already general with PIN rationale; retained")
    print("  Global activation: not_approved_for_training (unchanged)")
    print("  Regression tests added:", len(added_tests))
    for name in added_tests:
        print("   -", name)

    if not args.apply:
        print("\nPREVIEW ONLY: no files were changed. Use --apply after reviewing this preview.")
        return 0

    for path in (MAPPING_PATH, TEST_PATH):
        backup = backup_path(path)
        if backup.exists():
            raise FileExistsError(f"Backup already exists; refusing to overwrite: {backup}")

    yaml_temp = write_temp(MAPPING_PATH, yaml_updated, yaml_newline)
    tests_temp = write_temp(TEST_PATH, tests_updated, tests_newline)
    backups_created: list[Path] = []
    try:
        for path in (MAPPING_PATH, TEST_PATH):
            backup = backup_path(path)
            shutil.copy2(path, backup)
            backups_created.append(backup)
        os.replace(yaml_temp, MAPPING_PATH)
        os.replace(tests_temp, TEST_PATH)
    except Exception:
        for path, backup in zip((MAPPING_PATH, TEST_PATH), backups_created):
            if backup.exists():
                shutil.copy2(backup, path)
        raise
    finally:
        for temp in (yaml_temp, tests_temp):
            if temp.exists():
                temp.unlink()

    print("\nAPPLIED. Backups created:")
    print(" ", backup_path(MAPPING_PATH))
    print(" ", backup_path(TEST_PATH))
    print("\nNext run:")
    print("  python -m pytest tests/test_label_mapping.py -v")
    print("  python -m pytest -ra")
    print("  python -m src.data.prepare_banking77")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
