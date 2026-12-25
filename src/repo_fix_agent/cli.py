from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyzer import extract_keywords, find_commit_matches, find_similar_history, rank_relevant_files
from .context import collect_context, fetch_issue
from .memory import MemoryStore
from .report import infer_verification, render_markdown, run_verification


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repo-fix-agent")
    subcommands = parser.add_subparsers(dest="command", required=True)

    index = subcommands.add_parser("index", help="Index repository and GitHub history")
    index.add_argument("--repo", default=".", help="Repository path")
    index.add_argument("--no-github", action="store_true", help="Skip GitHub API collection")
    index.add_argument("--output", help="Write context JSON to this path")

    analyze = subcommands.add_parser("analyze", help="Analyze an issue and draft a fix proposal")
    analyze.add_argument("issue", help="GitHub issue number or Issue text")
    analyze.add_argument("--repo", default=".", help="Repository path")
    analyze.add_argument("--no-github", action="store_true", help="Skip GitHub API collection")
    analyze.add_argument("--verify-command", action="append", help="Verification command; repeatable")
    analyze.add_argument("--output", help="Write proposal Markdown to this path")
    analyze.add_argument("--json", action="store_true", help="Also print structured proposal JSON")
    analyze.add_argument("--memory", default=".repo-fix-agent/memory.sqlite3", help="Memory database path")

    feedback = subcommands.add_parser("feedback", help="Record accepted, modified, or rejected feedback")
    feedback.add_argument("issue", type=int, help="Issue number")
    feedback.add_argument("outcome", choices=["accepted", "modified", "rejected"])
    feedback.add_argument("notes", help="Developer feedback")
    feedback.add_argument("--repo", default=".", help="Repository path")
    feedback.add_argument("--title", default="", help="Issue title")
    feedback.add_argument("--memory", default=".repo-fix-agent/memory.sqlite3", help="Memory database path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo = Path(args.repo).resolve()

    if args.command == "index":
        context = collect_context(repo, include_github=not args.no_github)
        payload = json.dumps(context.to_dict(), ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload, encoding="utf-8")
        print(payload)
        return 0

    if args.command == "feedback":
        memory = MemoryStore(Path(args.memory))
        memory.record(str(repo), args.issue, args.title, args.outcome, args.notes)
        print(f"Recorded {args.outcome} feedback for issue #{args.issue}")
        return 0

    context = collect_context(repo, include_github=not args.no_github)
    issue = fetch_issue(repo, args.issue)
    keywords = extract_keywords(issue)
    relevant_files = rank_relevant_files(repo, context, keywords)
    similar_history = find_similar_history(issue, context, keywords)
    commit_matches = find_commit_matches(context, keywords)

    memory = MemoryStore(Path(args.memory))
    memory_entries = memory.similar(str(repo), keywords)
    commands = args.verify_command or infer_verification(repo)
    verification = run_verification(repo, commands)
    markdown = render_markdown(
        issue,
        context,
        keywords,
        relevant_files,
        similar_history,
        commit_matches,
        verification,
        memory_entries,
    )

    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(markdown, encoding="utf-8")

    if args.json:
        payload = {
            "issue": {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body,
                "labels": issue.labels,
                "url": issue.url,
            },
            "keywords": keywords,
            "relevant_files": [{"path": path, "score": score} for path, score in relevant_files],
            "similar_history": similar_history,
            "commit_matches": commit_matches,
            "verification": verification,
            "memory": memory_entries,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
