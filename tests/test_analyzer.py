from pathlib import Path

from repo_fix_agent.analyzer import extract_keywords, rank_relevant_files
from repo_fix_agent.context import IssueRecord, RepositoryContext


def test_extract_keywords_prefers_specific_words():
    issue = IssueRecord(
        number=1,
        title="Session retry returns timeout",
        body="The authentication retry should refresh the expired token",
        state="open",
        labels=["bug", "authentication"],
    )
    keywords = extract_keywords(issue)
    assert "authentication" in keywords
    assert "retry" in keywords
    assert "the" not in keywords


def test_rank_relevant_files(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "session.py").write_text(
        "def retry_session():\n    return 'expired token'\n",
        encoding="utf-8",
    )
    context = RepositoryContext(
        root=str(tmp_path),
        remote="",
        branch="main",
        commits=[],
        files=["src/session.py"],
        open_issues=[],
        closed_issues=[],
        pull_requests=[],
    )
    ranked = rank_relevant_files(tmp_path, context, ["session", "retry", "token"])
    assert ranked[0][0] == "src/session.py"
    assert ranked[0][1] > 0
