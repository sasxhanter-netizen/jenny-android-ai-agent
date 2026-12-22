from __future__ import annotations

import hashlib

import pytest

from jenny.agent.memory_provenance import (
    append_observation,
    fingerprint,
    observations_for,
    sidecar_path,
)


def test_reading_uninitialized_sidecar_does_not_create_it(tmp_path):
    assert observations_for(tmp_path, "USER.md#entry-1") == []
    assert not sidecar_path(tmp_path).exists()


def test_observations_are_append_only_and_store_metadata_only(tmp_path):
    memory_file = tmp_path / "USER.md"
    memory_file.write_text("- [said] I prefer Python\n", encoding="utf-8")
    before = memory_file.read_bytes()

    first = append_observation(
        tmp_path,
        memory_ref="USER.md#entry-1",
        source_kind="user_turn",
        source_ref="session:abc",
        attribution="said",
        confidence=1.0,
        content_hash=fingerprint("- [said] I prefer Python"),
        observed_at="2026-12-22T12:00:00+00:00",
    )
    second = append_observation(
        tmp_path,
        memory_ref="USER.md#entry-1",
        source_kind="dream_review",
        attribution="inferred",
        confidence=0.6,
        observed_at="2026-12-22T12:05:00+00:00",
    )

    rows = observations_for(tmp_path, "USER.md#entry-1")
    assert [row["id"] for row in rows] == [first, second]
    assert [row["attribution"] for row in rows] == ["said", "inferred"]
    assert rows[0]["confidence"] == 1.0
    assert rows[1]["confidence"] == 0.6
    assert memory_file.read_bytes() == before

    import sqlite3

    with sqlite3.connect(sidecar_path(tmp_path)) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(observations)")}
        stored = " ".join(str(row) for row in db.execute(
            "SELECT * FROM observations"
        ))
    assert "content" not in columns
    assert "I prefer Python" not in stored


@pytest.mark.parametrize(
    "kwargs",
    [
        {"memory_ref": "", "source_kind": "user_turn"},
        {"memory_ref": "x", "source_kind": ""},
        {"memory_ref": "x", "source_kind": "user_turn", "attribution": "trusted"},
        {"memory_ref": "x", "source_kind": "user_turn", "confidence": 1.1},
        {"memory_ref": "x", "source_kind": "user_turn", "confidence": -0.1},
        {"memory_ref": "x", "source_kind": "user_turn", "status": "final"},
    ],
)
def test_invalid_observation_is_rejected(tmp_path, kwargs):
    with pytest.raises(ValueError):
        append_observation(tmp_path, **kwargs)


def test_fingerprint_is_stable_sha256():
    assert fingerprint("memory") == hashlib.sha256(b"memory").hexdigest()
