# Repository-aware Fix Agent

A local, zero-dependency Python CLI that builds repository context, analyzes a GitHub Issue or prompt, and produces a traceable fix proposal with verification results.

> This MVP does not claim to automatically generate a correct patch for every Issue. It deliberately separates deterministic repository analysis from human implementation and provides explicit limitations.

## Features

- Collects recent Git commits and changed files.
- Indexes open/closed Issues and Pull Requests with `gh` when authenticated.
- Extracts Issue keywords and ranks likely source files.
- Searches commit subjects and historical Issues/PRs for similar work.
- Produces a Markdown proposal explaining root-cause hypotheses, alternatives, impact, and next steps.
- Runs optional or inferred verification commands.
- Stores accepted, modified, and rejected feedback in SQLite for future proposals.

## Requirements

- Python 3.10+
- Git
- Optional: GitHub CLI `gh` for Issue/PR indexing and Issue number fetching

No third-party Python packages are required.

## Install

```bash
python3 -m pip install -e .
```

## Usage

Index local and GitHub history:

```bash
repo-fix-agent index --repo .
repo-fix-agent index --repo . --no-github --output context.json
```

Analyze a GitHub Issue:

```bash
repo-fix-agent analyze 123 --repo . --output proposal.md
```

Analyze free-form Issue text:

```bash
repo-fix-agent analyze "A 404 response occurs after retrying an expired session" --json
```

Use an explicit verification command:

```bash
repo-fix-agent analyze 123 --verify-command "python3 -m pytest -q" --verify-command "python3 -m compileall src"
```

When no command is supplied, the CLI uses a lightweight command inferred from the repository:

- Python: `python3 -m compileall src tests`
- Node.js: `npm test -- --runInBand`
- Go: `go test ./...`
- Rust: `cargo test`
- Other: `git diff --check`

Record developer feedback:

```bash
repo-fix-agent feedback 123 accepted "The proposed fix matched the project conventions."
repo-fix-agent feedback 123 modified "Kept the fix local and added a retry test."
repo-fix-agent feedback 123 rejected "The reported behavior was intentional."
```

Feedback is stored at `.repo-fix-agent/memory.sqlite3` by default.

## Proposal structure

Each proposal includes:

- Issue summary and keywords
- Relevant files and commit matches
- Similar historical Issues/PRs
- Root-cause hypotheses
- Educational rationale
- Alternative approaches
- Verification status
- Known risks and manual review items
- Prior feedback relevant to the repository

## Architecture

- `context.py`: Git and GitHub history collection
- `analyzer.py`: deterministic keyword and relevance analysis
- `memory.py`: SQLite feedback history
- `report.py`: verification and Markdown rendering
- `cli.py`: command-line orchestration

## Production extension points

Replace or supplement `analyzer.py` with an LLM provider to generate and apply patches. `context.py` can also be extended to maintain an incremental cross-repository index and collect PR review comments. GitHub operations remain isolated behind CLI functions, making provider replacement straightforward.
