from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class CommitRecord:
    sha: str
    subject: str
    author: str
    date: str
    files: list[str]


@dataclass
class IssueRecord:
    number: int
    title: str
    body: str
    state: str
    labels: list[str]
    url: str = ""
    comments: list[str] | None = None


@dataclass
class PullRequestRecord:
    number: int
    title: str
    state: str
    merged: bool
    body: str
    url: str = ""


@dataclass
class RepositoryContext:
    root: str
    remote: str
    branch: str
    commits: list[CommitRecord]
    files: list[str]
    open_issues: list[IssueRecord]
    closed_issues: list[IssueRecord]
    pull_requests: list[PullRequestRecord]

    def to_dict(self) -> dict:
        return asdict(self)


def run_command(args: list[str], cwd: Path, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(args, 127, "", f"{args[0]}: {exc}")
    except subprocess.TimeoutExpired as exc:
        return subprocess.CompletedProcess(args, 124, "", f"{args[0]}: timed out")


def collect_commits(root: Path, limit: int = 30) -> list[CommitRecord]:
    result = run_command(
        ["git", "log", f"-n{limit}", "--format=%H%x1f%s%x1f%an%x1f%aI"],
        root,
    )
    if result.returncode != 0:
        return []
    commits: list[CommitRecord] = []
    for line in result.stdout.splitlines():
        parts = line.split("\x1f")
        if len(parts) != 4:
            continue
        sha, subject, author, date = parts
        changed = run_command(
            ["git", "show", "--format=", "--name-only", "--root", "--diff-merges=first-parent", sha],
            root,
        )
        files = [item for item in changed.stdout.splitlines() if item]
        commits.append(CommitRecord(sha, subject, author, date, files))
    return commits


def collect_files(root: Path, limit: int = 2000) -> list[str]:
    ignored_dirs = {".git", "__pycache__", ".pytest_cache", "node_modules", "dist", "build", ".venv", "vendor"}
    files: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in ignored_dirs for part in path.parts):
            continue
        files.append(path.relative_to(root).as_posix())
        if len(files) >= limit:
            break
    return sorted(files)


def github_json(args: list[str], root: Path) -> list[dict] | dict | None:
    result = run_command(["gh", *args, "--json"], root)
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def collect_github(root: Path) -> tuple[list[IssueRecord], list[IssueRecord], list[PullRequestRecord]]:
    open_issues: list[IssueRecord] = []
    closed_issues: list[IssueRecord] = []
    pull_requests: list[PullRequestRecord] = []

    issue_fields = "number,title,body,state,labels,url"
    for state, destination in (("open", open_issues), ("closed", closed_issues)):
        result = run_command(["gh", "issue", "list", "--state", state, "--limit", "100", "--json", issue_fields], root)
        if result.returncode != 0:
            continue
        try:
            rows = json.loads(result.stdout)
        except json.JSONDecodeError:
            continue
        for row in rows:
            labels = [label["name"] for label in row.get("labels", [])]
            destination.append(IssueRecord(
                number=row["number"],
                title=row.get("title", ""),
                body=row.get("body") or "",
                state=row.get("state", state),
                labels=labels,
                url=row.get("url", ""),
            ))

    pr_fields = "number,title,state,mergedAt,body,url"
    result = run_command(["gh", "pr", "list", "--state", "all", "--limit", "100", "--json", pr_fields], root)
    if result.returncode == 0:
        try:
            rows = json.loads(result.stdout)
        except json.JSONDecodeError:
            rows = []
        for row in rows:
            pull_requests.append(PullRequestRecord(
                number=row["number"],
                title=row.get("title", ""),
                state=row.get("state", ""),
                merged=bool(row.get("mergedAt")),
                body=row.get("body") or "",
                url=row.get("url", ""),
            ))
    return open_issues, closed_issues, pull_requests


def fetch_issue(root: Path, issue: str) -> IssueRecord:
    if issue.isdigit():
        fields = "number,title,body,state,labels,url"
        result = run_command(["gh", "issue", "view", issue, "--json", fields], root)
        if result.returncode == 0:
            try:
                row = json.loads(result.stdout)
            except json.JSONDecodeError:
                row = {}
            comments_result = run_command(
                ["gh", "issue", "view", issue, "--json", "comments"],
                root,
            )
            comments: list[str] = []
            if comments_result.returncode == 0:
                try:
                    comments = [
                        comment.get("body", "")
                        for comment in json.loads(comments_result.stdout).get("comments", [])
                        if comment.get("body")
                    ]
                except json.JSONDecodeError:
                    pass
            if row:
                return IssueRecord(
                    number=int(row["number"]),
                    title=row.get("title", ""),
                    body=row.get("body") or "",
                    state=row.get("state", ""),
                    labels=[label["name"] for label in row.get("labels", [])],
                    url=row.get("url", ""),
                    comments=comments,
                )
    title = " ".join(issue.splitlines()).strip()
    if len(title) > 120:
        title = title[:117].rstrip() + "..."
    return IssueRecord(number=0, title=title or "Issue supplied from prompt", body=issue, state="open", labels=[], comments=[])


def collect_context(root: Path, include_github: bool = True) -> RepositoryContext:
    remote_result = run_command(["git", "remote", "get-url", "origin"], root)
    branch_result = run_command(["git", "branch", "--show-current"], root)
    open_issues: list[IssueRecord] = []
    closed_issues: list[IssueRecord] = []
    pull_requests: list[PullRequestRecord] = []
    if include_github:
        open_issues, closed_issues, pull_requests = collect_github(root)
    return RepositoryContext(
        root=str(root.resolve()),
        remote=remote_result.stdout.strip() if remote_result.returncode == 0 else "",
        branch=branch_result.stdout.strip() if branch_result.returncode == 0 else "",
        commits=collect_commits(root),
        files=collect_files(root),
        open_issues=open_issues,
        closed_issues=closed_issues,
        pull_requests=pull_requests,
    )

