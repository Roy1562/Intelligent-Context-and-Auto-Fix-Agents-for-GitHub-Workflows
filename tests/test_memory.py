from pathlib import Path

from repo_fix_agent.memory import MemoryStore


def test_memory_records_and_finds_feedback(tmp_path: Path):
    store = MemoryStore(tmp_path / "memory.sqlite3")
    store.record("/repo", 12, "Fix session retry timeout", "modified", "Keep the change local")
    matches = store.similar("/repo", ["session", "retry"])
    assert len(matches) == 1
    assert matches[0]["issue_number"] == 12
    assert matches[0]["outcome"] == "modified"


def test_memory_wildcards_are_literal(tmp_path: Path):
    store = MemoryStore(tmp_path / "memory.sqlite3")
    store.record("/repo", 12, "Fix sessionXid timeout", "rejected", "Wildcard check")
    store.record("/repo", 13, "Fix session_id timeout", "accepted", "Literal match")
    matches = store.similar("/repo", ["session_id"])
    assert [match["issue_number"] for match in matches] == [13]
