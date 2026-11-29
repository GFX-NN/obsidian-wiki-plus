"""Output: a Chinese table for the terminal, JSON for tools, Markdown to hand to a person.

The report is a 待修清单 — page name, line number, which check, the offending
text, and what to change — because a finding nobody can act on is noise. Rows
are ordered by check id and then by page, so two runs on the same vault produce
the same report.
"""

from __future__ import annotations

import unicodedata
from typing import Any

from obsidian_wiki.plus.registry import TITLES, Result

GROUP_NAMES = {
    "甲": "甲组 · 原版增强",
    "乙": "乙组 · 出处核对",
    "丙": "丙组 · 按页面类型的规矩",
    "丁": "丁组 · 图谱",
    "戊": "戊组 · 社区成熟做法",
}


def display_width(text: str) -> int:
    """Terminal columns `text` occupies (CJK and fullwidth count double)."""
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - display_width(text))


def terminal(result: Result, *, detail_limit: int = 10) -> str:
    """The human-readable summary printed at the end of a run."""
    lines: list[str] = []
    lines.append(f"obsidian-wiki-plus lint-plus  库：{result.vault}")
    lines.append(
        f"页数：{result.pages}　跑：{len(result.checks_run)} 项　跳过：{len(result.checks_skipped)} 项　用时：{result.seconds:.2f}s"
    )
    lines.append("")
    lines.append(pad("项", 4) + pad("组", 4) + pad("检查项", 40) + "条数")
    lines.append("-" * 58)
    for check_id in result.checks_run:
        group, title = TITLES[check_id]
        lines.append(pad(check_id, 4) + pad(group, 4) + pad(title, 40) + str(result.count_of(check_id)))
    lines.append("-" * 58)
    total_line = f"合计：{len(result.findings)} 条"
    if result.allowed:
        total_line += f"（另有 {len(result.allowed)} 条在允许清单里，不再列出）"
    lines.append(total_line)
    if result.checks_skipped:
        lines.append("跳过：" + "、".join(result.checks_skipped) + "（配置里关了或 --only/--skip）")
    if detail_limit and result.findings:
        lines.append("")
        lines.append(f"--- 明细（每项最多 {detail_limit} 条，全量用 --report 出 Markdown）---")
        for check_id in result.checks_run:
            items = [item for item in result.findings if item.check == check_id]
            for item in items[:detail_limit]:
                place = f"{item.page}:{item.line}" if item.line else item.page
                lines.append(f"{check_id} {place}  {item.message}")
            if len(items) > detail_limit:
                lines.append(f"{check_id} …… 还有 {len(items) - detail_limit} 条，见 --report")
    return "\n".join(lines)


def markdown(result: Result, *, allowed_note: bool = True) -> str:
    """The 待修清单: one table per check, nothing summarised away."""
    lines: list[str] = ["# 待修清单", ""]
    lines.append(f"- 库：`{result.vault}`")
    lines.append(f"- 生成时间：{result.generated}")
    lines.append(f"- 页数：{result.pages}　用时：{result.seconds:.2f}s")
    lines.append(f"- 合计：{len(result.findings)} 条")
    if allowed_note and result.allowed:
        lines.append(f"- 允许清单里另有 {len(result.allowed)} 条，未列出（按配置 checks 收的）")
    if result.checks_skipped:
        lines.append(f"- 跳过：{'、'.join(result.checks_skipped)}")
    lines.append("")
    last_group = ""
    for check_id in result.checks_run:
        items = [item for item in result.findings if item.check == check_id]
        group, title = TITLES[check_id]
        if group != last_group:
            lines.append(f"## {GROUP_NAMES.get(group, group)}")
            lines.append("")
            last_group = group
        lines.append(f"### {check_id} {title} — {len(items)} 条")
        lines.append("")
        if not items:
            lines.append("没有发现问题。")
            lines.append("")
            continue
        lines.append("| 页名 | 行号 | 哪一项 | 原文 | 怎么改 |")
        lines.append("|---|---|---|---|---|")
        for item in items:
            lines.append(
                "| "
                + " | ".join(
                    [_cell(item.page), _cell(str(item.line) if item.line else ""), _cell(item.message),
                     _cell(item.snippet), _cell(item.fix)]
                )
                + " |"
            )
        lines.append("")
    return "\n".join(lines)


def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def json_payload(result: Result) -> dict[str, Any]:
    return result.as_dict()
