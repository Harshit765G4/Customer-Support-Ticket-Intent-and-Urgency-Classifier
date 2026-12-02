
import sqlite3

from src.data.common import (
    mask_pii,
    raw_text_sha256,
)

from src.data.prepare_twcs import conversation_root


def test_social_handle_uses_typed_placeholder():
    text = "@company123 My payment is not working."

    masked, categories = mask_pii(text)

    assert "@company123" not in masked
    assert "[SOCIAL_HANDLE]" in masked
    assert "social_handle" in categories


def test_different_handles_have_different_raw_hashes():
    text_1 = "@customer123 My payment is not working."
    text_2 = "@customer456 My payment is not working."

    assert raw_text_sha256(text_1) != raw_text_sha256(text_2)


def test_identical_original_text_has_same_raw_hash():
    text = "My payment is not working."

    assert raw_text_sha256(text) == raw_text_sha256(text)


def test_different_urls_have_different_raw_hashes():
    text_1 = "Please check https://example.com/a"
    text_2 = "Please check https://example.com/b"

    assert raw_text_sha256(text_1) != raw_text_sha256(text_2)


def create_connection(edges):
    connection = sqlite3.connect(":memory:")

    connection.execute(
        """
        CREATE TABLE tweet_links (
            tweet_id TEXT PRIMARY KEY,
            parent_id TEXT
        )
        """
    )

    connection.executemany(
        """
        INSERT INTO tweet_links(tweet_id, parent_id)
        VALUES (?, ?)
        """,
        edges,
    )

    return connection


def test_conversation_root_resolves_parent_chain():
    connection = create_connection([
        ("100", None),
        ("101", "100"),
        ("102", "101"),
    ])

    assert conversation_root(connection, "102") == "100"


def test_missing_parent_terminates_consistently():
    connection = create_connection([
        ("101", "999"),
        ("102", "101"),
    ])

    assert conversation_root(connection, "101") == "999"
    assert conversation_root(connection, "102") == "999"


def test_cycle_uses_deterministic_root():
    connection = create_connection([
        ("100", "101"),
        ("101", "100"),
    ])

    assert conversation_root(connection, "100") == "100"
    assert conversation_root(connection, "101") == "100"
