"""Fixtures for the plus tests: build a throwaway vault, run one check, assert.

Every check gets a vault that should pass and a vault that should fail, so a
rule that stops firing is as visible as one that starts firing wrongly. The
checks are run one at a time through `_only`, which also covers the flag.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.registry import run

#: Pinned so date-based checks (C17, E27, E30) never depend on the wall clock.
TODAY = dt.date(2026, 12, 1)

#: The ledger's default column names.
LEDGER_COLUMNS = ["页名", "行号", "写的内容", "链接", "抓取日期", "快照文件", "原文摘句"]

#: Filler long enough that a quote placed between them is outside the
#: head/tail window B7 checks (200 chars by default).
FILLER = "导航导航导航导航导航导航导航导航导航导航" * 12


def make_vault(tmp_path: Path, files: dict[str, str], name: str = "vault") -> Path:
    """Write a vault from `{relative path: text}`."""
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def snapshot(
    root: Path,
    rel: str,
    *,
    url: str = "https://example.com/a",
    text: str = "",
    fetched_at: str = "2026-11-29",
    published_at: str = "页面没写",
) -> str:
    """Write a JSON snapshot with the three header facts and its text."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"url": url, "fetched_at": fetched_at, "published_at": published_at, "text": text}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return rel


def write_ledger(
    root: Path,
    rows: list[list[Any]],
    *,
    name: str = "逐条.csv",
    columns: list[str] | None = None,
) -> str:
    """Write a source ledger with the default column names."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns or LEDGER_COLUMNS)
        writer.writerows(rows)
    return name


def ledger_config(name: str = "逐条.csv") -> dict[str, Any]:
    """The minimum config B7/B8 need: where the ledger is."""
    return {"tables": {"globs": [name]}}


def findings(root: Path, check_id: str, config: dict[str, Any] | None = None) -> list:
    """Findings from exactly one check."""
    merged = plus_config.merge(config or {}, {"_only": [check_id]})
    return run(root, merged, today=TODAY).findings


def messages(root: Path, check_id: str, config: dict[str, Any] | None = None) -> list[str]:
    return [item.message for item in findings(root, check_id, config)]