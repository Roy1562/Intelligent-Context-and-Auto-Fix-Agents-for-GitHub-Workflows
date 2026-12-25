from pathlib import Path

from repo_fix_agent.cli import main


def test_analyze_free_text_no_github(tmp_path: Path, capsys):
    memory = tmp_path / "memory.sqlite3"
    output = tmp_path / "proposal.md"
    exit_code = main([
        "analyze",
        "Session retry should refresh an expired token",
        "--repo",
        str(tmp_path),
        "--no-github",
        "--memory",
        str(memory),
        "--output",
        str(output),
        "--verify-command",
        "python3 -c \"print('ok')\"",
    ])
    assert exit_code == 0
    assert output.exists()
    assert "修復草稿" in output.read_text(encoding="utf-8")
