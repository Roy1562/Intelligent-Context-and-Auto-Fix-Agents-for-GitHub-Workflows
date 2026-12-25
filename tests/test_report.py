from repo_fix_agent.context import IssueRecord, RepositoryContext
from repo_fix_agent.report import infer_verification, render_markdown


def test_render_markdown_contains_explanation_sections():
    issue = IssueRecord(
        number=7,
        title="Retry fails",
        body="An expired session should be retried.",
        state="open",
        labels=["bug"],
    )
    context = RepositoryContext(
        root="/repo",
        remote="",
        branch="main",
        commits=[],
        files=[],
        open_issues=[],
        closed_issues=[],
        pull_requests=[],
    )
    markdown = render_markdown(
        issue,
        context,
        ["retry", "session"],
        [],
        [],
        [],
        [],
        [],
    )
    assert "# 修復草稿：#7 Retry fails" in markdown
    assert "為什麼採用此方案" in markdown
    assert "替代方案比較" in markdown
    assert "過往修復記憑" not in markdown


def test_infer_verification_for_python(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    assert infer_verification(tmp_path) == ["python3 -m compileall -q ."]


def test_infer_verification_for_python_layout(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    assert infer_verification(tmp_path) == ["python3 -m compileall -q src tests"]
