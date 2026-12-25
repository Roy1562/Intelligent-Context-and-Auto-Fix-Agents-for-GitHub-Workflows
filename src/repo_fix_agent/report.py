from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from .context import IssueRecord, RepositoryContext, run_command


def infer_verification(root: Path) -> list[str]:
    if (root / "pyproject.toml").exists() or (root / "setup.cfg").exists():
        directories = [
            str(directory.relative_to(root))
            for directory in (root / "src", root / "tests")
            if directory.is_dir()
        ]
        targets = " ".join(directories) if directories else "."
        return [f"python3 -m compileall -q {targets}"]
    if (root / "package.json").exists():
        return ["npm test -- --runInBand"]
    if (root / "go.mod").exists():
        return ["go test ./..."]
    if (root / "Cargo.toml").exists():
        return ["cargo test"]
    return ["git diff --check"]


def run_verification(root: Path, commands: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for command in commands:
        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=root,
                text=True,
                capture_output=True,
                timeout=300,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            results.append({"command": command, "status": "error", "exit_code": None, "output": str(exc)})
            continue
        combined = "\n".join(part for part in [completed.stdout.strip(), completed.stderr.strip()] if part)
        results.append({
            "command": command,
            "status": "passed" if completed.returncode == 0 else "failed",
            "exit_code": completed.returncode,
            "output": combined[:8000],
        })
    return results


def render_markdown(
    issue: IssueRecord,
    context: RepositoryContext,
    keywords: list[str],
    relevant_files: list[tuple[str, int]],
    similar_history: list[str],
    commit_matches: list[dict],
    verification: list[dict[str, Any]],
    memory_entries: list[dict[str, Any]],
) -> str:
    lines = [
        f"# 修復草稿：#{issue.number} {issue.title}",
        "",
        "## Issue 摘要",
        "",
        issue.body.strip() or "未提供 Issue 正文。",
        "",
        "### 分析關鍵字",
        "",
        ", ".join(f"`{keyword}`" for keyword in keywords) or "無明確關鍵字",
        "",
        "## 根因假設與調查方向",
        "",
        "請先確認 Issue 描述中的可重現步驟，並依下列相關檔案縮小問題範圍：",
        "",
    ]
    if relevant_files:
        lines.extend(f"- [{path}]({path})（關聯分數：{score}）" for path, score in relevant_files)
    else:
        lines.append("- 未找到明確關聯檔案；請確認關鍵字或提供 Issue 重現步驟。")

    lines += ["", "## 修復草稿", "", "1. 實作前先建立回歸測試，固定重現 Issue 的輸入與預期輸出。",
              "2. 保留既有公開介面與錯誤處理慣例，只修改能直接消除根因的區塊。",
              "3. 以最小差異修正問題，避免順手重構無關程式碼。",
              "4. 補上與專案既有模式一致的單元或整合測試。",
              "5. 修正後執行相關測試、靜態檢查與完整差異檢視。",
              "",
              "### 為什麼採用此方案",
              "",
              "此草稿優先採用最小化、可回歸且可由現有測試保護的修正方式；"
              "同時保留專案既有介面與風格，降低相依模組受到意外變更的風險。",
              "",
              "### 替代方案比較",
              "",
              "- **局部修正**：變更小、風險較低；若根因跨越多個模組，可能需要更多回歸測試。",
              "- **較大範圍重構**：短期成本高且容易混入無關變更，除非歷史與測試證明既有設計本身有缺陷。",
              "- **僅增加容錯/預設值**：可能掩蓋錯誤來源，不應在確認根因前採用。",
              "",
              "## 歷史脈絡", ""]
    if similar_history:
        lines.extend(f"- {item}" for item in similar_history)
    else:
        lines.append("- 未找到具有相同關鍵字的已關閉 Issue 或 PR。")
    if commit_matches:
        lines += ["", "### 相關提交", ""]
        for match in commit_matches:
            files = ", ".join(match["files"][:5]) if match["files"] else "無檔案列表"
            lines.append(f"- `{match['sha'][:12]}` {match['subject']}（{match['date']}；{files}）")

    if memory_entries:
        lines += ["", "## 過往修復記憶", ""]
        for entry in memory_entries:
            lines.append(
                f"- {entry['outcome']}：{entry['notes']} "
                f"（Issue #{entry['issue_number']}，{entry['created_at']}）"
            )

    lines += ["", "## 初步驗證", ""]
    if verification:
        for result in verification:
            icon = "PASS" if result["status"] == "passed" else "FAIL" if result["status"] == "failed" else "ERROR"
            lines.append(f"- **{icon}** `{result['command']}`（exit {result['exit_code']}）")
            if result["output"]:
                lines.extend(["", "```text", result["output"][:4000], "```", ""])
    else:
        lines.append("- 尚未執行驗證。請使用 `--verify-command` 指定專案驗證命令。")

    lines += [
        "", "## 已知限制與人工確認項目", "",
        "- 此 MVP 尚未直接生成或套用可編譯的 patch；需由開發者依草稿與相關檔案實作。",
        "- 歷史關聯與檔案評分採關鍵字啟發式方法，可能漏掉語意相近的設計決策。",
        "- 修正前應確認 Issue 討論、既有測試與 PR 審查意見。",
        "",
        "## 建議後續步驟", "",
        "1. 新增能重現問題的最小測試。",
        "2. 實作修正並執行相關測試。",
        "3. 提交 PR 草稿並附上此報告。",
        "4. 使用 `repo-fix-agent feedback` 記錄接受、修改或拒絕決策。",
        "",
    ]
    return "\n".join(lines)

