from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Iterable

from .context import IssueRecord, RepositoryContext


STOP_WORDS = {
    "about", "after", "also", "and", "are", "because", "been", "but", "can", "for",
    "from", "have", "issue", "must", "should", "that", "the", "their", "then", "this",
    "when", "with", "would", "your",
}


def extract_keywords(issue: IssueRecord) -> list[str]:
    text = " ".join([issue.title, issue.body, *issue.labels])
    words = re.findall(r"[A-Za-z][A-Za-z0-9_.-]{2,}", text.lower())
    counts = Counter(word for word in words if word not in STOP_WORDS)
    return [word for word, _ in counts.most_common(12)]


def rank_relevant_files(root: Path, context: RepositoryContext, keywords: list[str]) -> list[tuple[str, int]]:
    ranked: list[tuple[str, int]] = []
    for relative in context.files:
        path = root / relative
        if path.suffix.lower() not in {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".md", ".yml", ".yaml", ".toml", ".json"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        score = sum(3 if keyword in relative.lower() else 1 for keyword in keywords if keyword in text or keyword in relative.lower())
        if score:
            ranked.append((relative, score))
    return sorted(ranked, key=lambda item: (-item[1], item[0]))[:15]


def find_similar_history(issue: IssueRecord, context: RepositoryContext, keywords: list[str]) -> list[str]:
    needle = set(keywords)
    matches: list[tuple[int, str]] = []
    for record in context.closed_issues + context.pull_requests:
        haystack = f"{getattr(record, 'title', '')} {getattr(record, 'body', '')}".lower()
        overlap = len(needle.intersection(set(re.findall(r"[a-z][a-z0-9_.-]{2,}", haystack))))
        if overlap:
            kind = "Issue" if hasattr(record, "labels") else "PR"
            url = getattr(record, "url", "")
            matches.append((
                overlap,
                f"{kind} #{record.number}: {record.title}" + (f" ({url})" if url else ""),
            ))
    ranked = sorted(matches, key=lambda item: (-item[0], item[1]))
    return [match for _, match in ranked[:10]]


def find_commit_matches(context: RepositoryContext, keywords: list[str]) -> list[dict]:
    matches: list[dict] = []
    lowered = [word.lower() for word in keywords]
    for commit in context.commits:
        haystack = " ".join([commit.subject, *commit.files]).lower()
        if any(keyword in haystack for keyword in lowered):
            matches.append({
                "sha": commit.sha,
                "subject": commit.subject,
                "date": commit.date,
                "files": commit.files,
            })
    return matches[:10]

