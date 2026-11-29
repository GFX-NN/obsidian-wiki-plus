"""Shared state and readers for the plus checks: config, ledger, snapshots.

Every check gets one `CheckContext`. It owns the vault model, the effective
config, today's date, and the two things that are expensive to build twice: the
parsed source ledger (`逐条.csv` and friends) and the page snapshots the ledger
points at.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.model import Finding, Page, Vault, norm_space

_DATE_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$")


def parse_date(value: str) -> dt.date | None:
    """`2026-11-30` / `2026/11/30` -> date. Anything else is None, not a guess."""
    match = _DATE_RE.match((value or "").strip())
    if not match:
        return None
    try:
        return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


@dataclass
class TableRow:
    """One ledger row, with the column names already mapped away."""

    page: str
    line: int
    content: str
    link: str
    fetched_at: str
    snapshot: str
    quote: str
    source: str  # ledger file, vault-relative
    row_number: int  # 1-based data row number inside that file

    def as_report_line(self) -> str:
        return f"{self.source}#{self.row_number}"


class SnapshotIndex:
    """Page snapshots, read on demand and cached by resolved path.

    A snapshot is either JSON (`url`/`fetched_at`/`published_at` plus the page
    text) or plain text/Markdown with the same three facts in the first lines.
    JSON bodies are flattened to text so a quote can be matched verbatim; the
    keys are tried in order because snapshots come from several fetchers.
    """

    TEXT_KEYS = ("text", "body", "content", "markdown", "raw", "html", "result")

    def __init__(self, roots: Iterable[Path]) -> None:
        self.roots = [Path(root) for root in roots]
        self._cache: dict[str, tuple[str | None, str | None]] = {}

    def candidates(self, raw: str) -> list[Path]:
        """Every place a ledger's snapshot path could resolve to."""
        cleaned = (raw or "").strip().strip('"').replace("\\", "/")
        if not cleaned:
            return []
        out: list[Path] = []
        direct = Path(cleaned)
        if direct.is_absolute():
            return [direct]
        for root in self.roots:
            out.append(root / cleaned)
        return out

    def resolve(self, raw: str) -> Path | None:
        return next((path for path in self.candidates(raw) if path.is_file()), None)

    def read(self, raw: str) -> tuple[str | None, str | None]:
        """(normalised text, error). `(None, reason)` when the file cannot be read."""
        path = self.resolve(raw)
        key = str(path) if path else f"missing::{raw}"
        if key not in self._cache:
            self._cache[key] = (norm_space(_snapshot_text(path)), None) if path else (None, "snapshot not found")
        return self._cache[key]

    def header_fields(self, raw: str) -> dict[str, str] | None:
        """URL / fetch date / publish date from the snapshot itself, or None."""
        path = self.resolve(raw)
        if path is None:
            return None
        text = read_text_any(path)
        if text is None:
            return None
        if path.suffix.lower() == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                return {}
            if not isinstance(data, dict):
                return {}
            lowered = {str(key).lower(): value for key, value in data.items()}
            return {
                "url": str(lowered.get("url", "") or ""),
                "fetched_at": str(lowered.get("fetched_at", "") or ""),
                "published_at": str(lowered.get("published_at", "") or ""),
            }
        head = text.replace("\r\n", "\n").split("\n")[:8]
        found = {"url": "", "fetched_at": "", "published_at": ""}
        for line in head:
            for key, aliases in (
                ("url", ("网址", "url")),
                ("fetched_at", ("抓取日期", "抓取时间", "fetched_at")),
                ("published_at", ("发布日期", "published_at")),
            ):
                for alias in aliases:
                    match = re.match(rf"^\s*{re.escape(alias)}\s*[:：]\s*(.*)$", line, re.IGNORECASE)
                    if match and not found[key]:
                        found[key] = match.group(1).strip()
        return found


def read_text_any(path: Path) -> str | None:
    """Decode a snapshot whatever its encoding, or None when it cannot be read.

    Snapshots come from several fetchers and editors: UTF-8 with a BOM, plain
    UTF-8, UTF-16 from a PowerShell redirect, and occasionally GB18030. Decoding
    a UTF-16 file as UTF-8 does not error out loudly — it produces mojibake, and
    then every quote "is not in the snapshot", which is a false finding and the
    worst kind of bug in a tool whose job is to be believed. So the BOM decides
    first, and the strict attempts come before any lossy fallback.
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")



def _snapshot_text(path: Path) -> str | None:
    """The searchable text of one snapshot: page text for JSON, the file for text."""
    text = read_text_any(path)
    if text is None:
        return None
    if path.suffix.lower() != ".json":
        return text
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(data, dict):
        lowered = {str(key).lower(): value for key, value in data.items()}
        for key in SnapshotIndex.TEXT_KEYS:
            value = lowered.get(key)
            if isinstance(value, str) and value.strip():
                return value
        return json.dumps(data, ensure_ascii=False)
    return json.dumps(data, ensure_ascii=False)


class CheckContext:
    """Everything one run needs: vault, config, today, ledger, snapshots."""

    def __init__(
        self,
        vault: Vault,
        config: dict[str, Any],
        *,
        today: dt.date | None = None,
        config_dir: Path | None = None,
    ) -> None:
        self.vault = vault
        self.config = config
        self.today = today or dt.date.today()
        self.config_dir = config_dir or vault.root
        self._rows: list[TableRow] | None = None
        self._row_problems: list[Finding] | None = None
        self.snapshots = SnapshotIndex(self._snapshot_roots())

    # ── config ───────────────────────────────────────────────────────────
    def settings(self, check_id: str) -> dict[str, Any]:
        return plus_config.settings(self.config, check_id)

    def enabled(self, check_id: str) -> bool:
        return plus_config.enabled(self.config, check_id)

    # ── paths ────────────────────────────────────────────────────────────
    def _snapshot_roots(self) -> list[Path]:
        roots = [self.vault.root]
        for raw in plus_config.as_list(self.config.get("tables", {}).get("roots")):
            candidate = Path(str(raw))
            roots.append(candidate if candidate.is_absolute() else self.config_dir / candidate)
        return roots

    def ledger_files(self) -> list[Path]:
        """Every ledger file the config's globs match, sorted."""
        out: list[Path] = []
        for pattern in plus_config.as_list(self.config.get("tables", {}).get("globs")):
            pat = str(pattern).replace("\\", "/")
            if Path(pat).is_absolute() or re.match(r"^[A-Za-z]:/", pat):
                candidate = Path(pat)
                if candidate.is_file():
                    out.append(candidate)
                continue
            base = self.vault.root
            if not any(char in pat for char in "*?["):
                candidate = base / pat
                if candidate.is_file():
                    out.append(candidate)
                continue
            out.extend(sorted(base.glob(pat)))
        return sorted({path for path in out if path.is_file()})

    # ── ledger ───────────────────────────────────────────────────────────
    @property
    def rows(self) -> list[TableRow]:
        if self._rows is None:
            self._rows, self._row_problems = self._load_rows()
        return self._rows

    @property
    def row_problems(self) -> list[Finding]:
        if self._row_problems is None:
            self._rows, self._row_problems = self._load_rows()
        return self._row_problems

    def _load_rows(self) -> tuple[list[TableRow], list[Finding]]:
        columns = plus_config.merge(
            plus_config.DEFAULTS["tables"]["columns"],
            self.config.get("tables", {}).get("columns", {}),
        )
        #: column key -> every name this config would accept for it
        wanted = {
            key: ([value] if isinstance(value, str) else list(value or []))
            for key, value in columns.items()
        }
        rows: list[TableRow] = []
        problems: list[Finding] = []
        for path in self.ledger_files():
            try:
                rel = path.relative_to(self.vault.root).as_posix()
            except ValueError:
                rel = path.as_posix()
            try:
                text = path.read_text(encoding="utf-8-sig")
            except OSError as exc:
                problems.append(self.finding("B7", "乙", "逐条表核对", rel, 0, "", f"逐条表读不了：{exc}", "", "检查文件权限或换一个路径"))
                continue
            reader = csv.DictReader(io.StringIO(text))
            header = reader.fieldnames or []
            resolved = {key: next((name for name in names if name in header), None) for key, names in wanted.items()}
            missing = [key for key, name in resolved.items() if name is None]
            if missing:
                detail = "；".join(f"{key} 找不到 {'/'.join(wanted[key])}" for key in missing)
                problems.append(
                    self.finding(
                        "B7", "乙", "逐条表核对", rel, 1, "", f"逐条表缺列：{detail}", "、".join(header),
                        "在配置 tables.columns 里改成这张表实际的列名",
                    )
                )
                continue
            columns = {key: name for key, name in resolved.items()}
            for index, record in enumerate(reader, start=2):
                if not (record.get(columns["page"]) or "").strip():
                    continue
                rows.append(
                    TableRow(
                        page=(record.get(columns["page"]) or "").strip(),
                        line=_int(record.get(columns["line"])),
                        content=(record.get(columns["content"]) or "").strip(),
                        link=(record.get(columns["link"]) or "").strip(),
                        fetched_at=(record.get(columns["fetchedAt"]) or "").strip(),
                        snapshot=(record.get(columns["snapshot"]) or "").strip(),
                        quote=(record.get(columns["quote"]) or "").strip(),
                        source=rel,
                        row_number=index,
                    )
                )
        return rows, problems

    def rows_for_page(self, page: Page) -> list[TableRow]:
        name = page.name.lower()
        return [row for row in self.rows if row.page.lower() == name]

    # ── findings ─────────────────────────────────────────────────────────
    def finding(
        self,
        check: str,
        group: str,
        title: str,
        page: str,
        line: int,
        target: str,
        message: str,
        snippet: str,
        fix: str,
    ) -> Finding:
        return Finding(
            check=check,
            group=group,
            title=title,
            page=page,
            line=line,
            target=target,
            message=message,
            snippet=norm_space(snippet)[:180],
            fix=fix,
        )


def _int(raw: Any) -> int:
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return 0