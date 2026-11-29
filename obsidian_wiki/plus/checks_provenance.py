"""乙组: the source-ledger rules — the checks that need a per-line citation table.

These are the project's hard rules (整句核、摘句最多 300 字、句中每个数字都要在
摘句里、没出处 0) turned into a program. `verify2.py` in `任务/库重核_1129/`
did this per job with the paths hand-edited in; B7–B13 is the same logic driven
by config, with every finding pointing at the ledger row and the page line.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.context import CheckContext, TableRow, parse_date
from obsidian_wiki.plus.model import Finding, Page, is_callout_header, norm_space

GROUP = "乙"

_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_DATE_RE = re.compile(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}")
_YEAR_RE = re.compile(r"(?<![\d,.])(?:19|20)\d{2}(?![\d,.])")
_FOOTNOTE_REF_RE = re.compile(r"\[\d+\]")
_HTTP_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_LOCAL_PATH_RE = re.compile(
    # A drive letter needs a boundary: `https://example.com` contains "s:/".
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|/Users/|/home/|\\\\[A-Za-z0-9._-]+\\)"
)
_UNIT_MULTIPLIERS = (("万", 1e4), ("亿", 1e8), ("M", 1e6), ("K", 1e3))


# ── number extraction (shared with the tests in test_plus_numbers.py) ────────


def numbers_in(text: str) -> set[float]:
    """Every standalone number a sentence states, normalised to a float.

    Dates and four-digit years are dropped: a sentence citing "2026-11-29 抓取"
    is not claiming a fact that the quote must repeat. A number glued to an
    ASCII letter (`RevShare2`, `fc2`) is an identifier, not a figure, and the
    multiplier suffixes (万/亿/M/K) are applied so "1.2万" and the quote's
    "12000" compare equal.
    """
    if not text:
        return set()
    cleaned = _DATE_RE.sub(" ", text)
    cleaned = _YEAR_RE.sub(" ", cleaned)
    out: set[float] = set()
    for match in _NUMBER_RE.finditer(cleaned):
        start, end = match.start(), match.end()
        before = cleaned[start - 1] if start else ""
        after = cleaned[end] if end < len(cleaned) else ""
        if re.match(r"[A-Za-z]", before) or re.match(r"[A-Za-z]", after):
            continue
        try:
            value = float(match.group(0).replace(",", ""))
        except ValueError:
            continue
        for suffix, multiplier in _UNIT_MULTIPLIERS:
            if cleaned[end: end + len(suffix)] == suffix:
                value *= multiplier
                break
        out.add(round(value, 6))
    return out


def _quote_segments(quote: str, separator: str) -> list[str]:
    return [norm_space(part) for part in norm_space(quote).split(separator) if norm_space(part)]


# ── B7 ──────────────────────────────────────────────────────────────────────


def check_b7(ctx: CheckContext) -> list[Finding]:
    """Per ledger row: is the snapshot there, the quote verbatim, the numbers covered?"""
    cfg = ctx.settings("B7")
    if not plus_config.as_list(ctx.config.get("tables", {}).get("globs")):
        return []
    limit = int(cfg.get("maxQuoteChars", 300))
    window = int(cfg.get("headTailWindow", 200))
    separator = str(cfg.get("separator", " … "))
    out: list[Finding] = list(ctx.row_problems)
    for row in ctx.rows:
        out.extend(_check_row(ctx, row, limit, window, separator))
    return out


def _check_row(ctx: CheckContext, row: TableRow, limit: int, window: int, separator: str) -> list[Finding]:
    def add(message: str, fix: str, snippet: str = "") -> Finding:
        return ctx.finding("B7", GROUP, "逐条表核对", row.source, 0, row.as_report_line(), message, snippet or row.quote, fix)

    out: list[Finding] = []
    if not row.link.lower().startswith(("http://", "https://")):
        out.append(add(f"没出处：链接不是网址（{row.link or '空'}）", "把「链接」一栏改成抓取那一页的网址"))
    text, error = ctx.snapshots.read(row.snapshot)
    if error or text is None:
        out.append(add(f"快照文件不存在或读不了：{row.snapshot or '空'}", "把快照存进配置 tables.roots 找得到的地方，并把路径写进「快照文件」栏"))
        return out
    if not row.quote.strip():
        out.append(add("摘句为空：这一行没有原文摘句撑住", "从快照里复制能撑住这句话的那一段"))
        return out
    segments = _quote_segments(row.quote, separator)
    for segment in segments:
        if len(segment) > limit:
            out.append(add(f"摘句超 {limit} 字（这段 {len(segment)} 字）", f"删到 {limit} 字以内，删掉的部分另起一行"))
        if segment not in text:
            out.append(add("原文没有这段：摘句在快照正文里找不到", "回到快照原文重新摘，词语和顺序都要一致", segment))
    missing = sorted(numbers_in(_FOOTNOTE_REF_RE.sub("", row.content)) - numbers_in(row.quote))
    if missing:
        shown = "、".join(f"{value:g}" for value in missing[:6])
        out.append(add(f"句中数字不在摘句：{shown}", "把带这些数字的原句补进摘句，或者改正文里的数字"))
    if window > 0 and segments and _in_head_or_tail(text, segments[0], window):
        out.append(add(f"摘句落在快照页首或页尾 {window} 字内（多半是导航、标题）", "改摘正文中间那一段", segments[0]))
    return out


def _in_head_or_tail(text: str, segment: str, window: int) -> bool:
    """True when the quote sits inside the first or last `window` characters.

    A position test, not a substring test: a 240-character quote can never be a
    substring of a 200-character head, yet it still starts at the page top. A
    page shorter than two windows has no distinguishable head or tail, so it is
    never flagged — otherwise every short snapshot would report every quote.
    """
    if len(text) <= window * 2:
        return False
    start = text.find(segment)
    if start < 0:
        return False
    if start < window:
        return True
    return text.rfind(segment) + len(segment) > len(text) - window


# ── B8 ──────────────────────────────────────────────────────────────────────


def _is_table_separator(text: str) -> bool:
    return text.strip().startswith("|") and set(text.strip()) <= set("|-: ")


def fact_lines(page: Page, skip_prefixes: Iterable[str], skip_sections: Iterable[str]) -> list[int]:
    """Absolute line numbers of body lines that state something.

    Table body rows, `- ` items and plain paragraphs state facts. Headings,
    blank lines, code fences, callout headers, table header/separator rows and
    the source block itself are not claims — the source block *is* the
    citation, so demanding a ledger row for it would be circular.
    """
    skip_sections_norm = {norm_space(str(item)) for item in skip_sections if str(item).strip()}
    prefixes = tuple(str(item) for item in skip_prefixes)
    numbered = list(page.body_numbered())
    out: list[int] = []
    in_fence = False
    section: str | None = None
    for index, (number, text) in enumerate(numbered):
        if _FENCE_RE.match(text):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = _HEADING_RE.match(text)
        if heading:
            section = norm_space(heading.group(2))
            continue
        if section in skip_sections_norm:
            continue
        stripped = text.strip()
        if not stripped or is_callout_header(stripped):
            continue
        if prefixes and stripped.startswith(prefixes):
            continue
        if stripped.startswith("|"):
            # Skip a header row: its value is the column name, and the row under
            # it is the separator. Without this every table reports its header.
            following = numbered[index + 1][1] if index + 1 < len(numbered) else ""
            if _is_table_separator(stripped) or _is_table_separator(following):
                continue
            out.append(number)
            continue
        if stripped.startswith(("- ", "* ", "+ ", "---")):
            out.append(number)
            continue
        if re.fullmatch(r"[>\s]*", stripped):
            continue
        out.append(number)
    return out


def check_b8(ctx: CheckContext) -> list[Finding]:
    """Every fact-bearing line must be claimed by a ledger row."""
    cfg = ctx.settings("B8")
    if not plus_config.as_list(ctx.config.get("tables", {}).get("globs")):
        return []
    prefixes = [str(item) for item in plus_config.as_list(cfg.get("excludePrefixes"))]
    sections = [str(item) for item in plus_config.as_list(cfg.get("skipSections"))]
    by_page: dict[str, list[TableRow]] = {}
    for row in ctx.rows:
        by_page.setdefault(row.page.lower(), []).append(row)
    out: list[Finding] = []
    skip_pages = [str(item) for item in plus_config.as_list(cfg.get("skipPages"))]
    for page in ctx.vault.pages:
        if skip_pages and plus_config.glob_match(page.rel, skip_pages):
            continue  # a 目录/导航 page states no facts of its own
        rows = by_page.get(page.name.lower(), [])
        if not rows and not page.links and not page.body.strip():
            continue
        covered_lines = {row.line for row in rows}
        covered_text = {norm_space(row.content) for row in rows if row.content}
        for number in fact_lines(page, prefixes, sections):
            if number in covered_lines or norm_space(page.line(number)) in covered_text:
                continue
            out.append(
                ctx.finding(
                    "B8", GROUP, "漏列：正文这行没有逐条行", page.rel, number, page.name,
                    "这一行带事实，但逐条表里没有对应行", page.line(number),
                    "在逐条表加一行（页名＝" + page.name + "，行号＝" + str(number) + "），并写上快照与摘句",
                )
            )
    return out


# ── B9 ──────────────────────────────────────────────────────────────────────


def check_b9(ctx: CheckContext) -> list[Finding]:
    """Every snapshot states where it came from: URL, fetch date, publish date."""
    cfg = ctx.settings("B9")
    targets: list[str] = [row.snapshot for row in ctx.rows if row.snapshot.strip()]
    for pattern in plus_config.as_list(cfg.get("globs")):
        targets.extend(str(path) for path in sorted(ctx.vault.root.glob(str(pattern).replace("\\", "/"))))
    seen: set[str] = set()
    out: list[Finding] = []
    for raw in targets:
        path = ctx.snapshots.resolve(raw)
        key = str(path) if path else f"missing::{raw}"
        if key in seen:
            continue
        seen.add(key)
        if path is None:
            out.append(ctx.finding("B9", GROUP, "快照文件头", raw, 0, raw, "快照文件不存在，读不了文件头", "", "先存快照再引用"))
            continue
        fields = ctx.snapshots.header_fields(raw) or {}
        missing = [label for key_name, label in (
            ("url", "网址"), ("fetched_at", "抓取日期"), ("published_at", "发布日期"),
        ) if not fields.get(key_name, "").strip()]
        if missing:
            out.append(
                ctx.finding(
                    "B9", GROUP, "快照文件头", _rel(ctx, path), 1, raw,
                    "文件头缺：" + "、".join(missing),
                    str(fields), "文件头补上 网址／抓取日期／发布日期 三行（.json 用 url／fetched_at／published_at）",
                )
            )
    return out


def _rel(ctx: CheckContext, path) -> str:
    try:
        return path.relative_to(ctx.vault.root).as_posix()
    except ValueError:
        return path.name


# ── B10 ─────────────────────────────────────────────────────────────────────


def check_b10(ctx: CheckContext) -> list[Finding]:
    """Judgement words in ordinary prose, with no 推断 marker and not a quote."""
    cfg = ctx.settings("B10")
    words = [str(item) for item in plus_config.as_list(cfg.get("words"))]
    marker = str(cfg.get("marker", "推断"))
    if not words:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        in_fence = False
        for number, text in page.body_numbered():
            if _FENCE_RE.match(text):
                in_fence = not in_fence
                continue
            if in_fence or not text.strip():
                continue
            if marker and marker in text:
                continue
            if text.lstrip().startswith(">"):
                continue  # blockquote / callout body is quoted material
            hits = [word for word in words if word in text]
            if not hits:
                continue
            out.append(
                ctx.finding(
                    "B10", GROUP, "判断词", page.rel, number, "、".join(hits),
                    "出现判断词但同一行没标「" + marker + "」：" + "、".join(hits), text,
                    "改成事实描述，或者在本行标「推断」",
                )
            )
    return out


# ── B11 ─────────────────────────────────────────────────────────────────────


def check_b11(ctx: CheckContext) -> list[Finding]:
    """A citation that points at this machine's disk instead of a web page."""
    cfg = ctx.settings("B11")
    patterns = [str(item) for item in plus_config.as_list(cfg.get("patterns"))] or ["D:\\", "C:\\", "/Users/"]
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for number, text in page.body_numbered():
            hit = next((pattern for pattern in patterns if pattern in text), None)
            if hit is None and _LOCAL_PATH_RE.search(text):
                hit = _LOCAL_PATH_RE.search(text).group(0)
            if hit is None:
                continue
            out.append(
                ctx.finding(
                    "B11", GROUP, "出处是本地路径", page.rel, number, hit,
                    "正文引用了本机路径：" + hit, text,
                    "换成那页的网址＋抓取日期，或者把内容存成快照再引用快照路径",
                )
            )
    return out


# ── B12 ─────────────────────────────────────────────────────────────────────


def check_b12(ctx: CheckContext) -> list[Finding]:
    """Each line of the source block carries URL, fetch date and a source level."""
    cfg = ctx.settings("B12")
    heading = str(cfg.get("heading", "出处"))
    levels = [str(item) for item in plus_config.as_list(cfg.get("levels"))]
    out: list[Finding] = []
    for page in ctx.vault.pages:
        lines = page.section_lines(heading)
        if lines is None:
            continue
        start = next(heading_item.line for heading_item in page.headings if norm_space(heading_item.text) == norm_space(heading))
        for offset, text in enumerate(lines[1:], start=1):
            stripped = text.strip()
            if not stripped or stripped.startswith(("#", ">", "|")) or _HEADING_RE.match(stripped):
                continue
            number = start + offset
            missing: list[str] = []
            if not _HTTP_RE.search(stripped):
                missing.append("网址")
            if not parse_date(_extract_date(stripped)):
                missing.append("抓取日期")
            if levels and not any(level in stripped for level in levels):
                missing.append("等级（" + "｜".join(levels) + "）")
            if missing:
                out.append(
                    ctx.finding(
                        "B12", GROUP, "出处行写全", page.rel, number, heading,
                        "出处这行缺：" + "、".join(missing), text,
                        "补成「网址＋抓取日期＋等级」三样，等级用 " + "／".join(levels),
                    )
                )
    return out


def _extract_date(text: str) -> str:
    match = re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", text)
    return match.group(0) if match else ""


# ── B13 ─────────────────────────────────────────────────────────────────────


def check_b13(ctx: CheckContext) -> list[Finding]:
    """A sentence about money needs a confidence label on it or in its paragraph."""
    cfg = ctx.settings("B13")
    keywords = [str(item) for item in plus_config.as_list(cfg.get("keywords"))]
    labels = [str(item) for item in plus_config.as_list(cfg.get("labels"))]
    if not keywords or not labels:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        paragraphs = _paragraphs(page)
        for lines in paragraphs:
            joined = " ".join(text for _, text in lines)
            if not any(label in joined for label in labels):
                hits = [line for line in lines if any(word in line[1] for word in keywords)]
                if hits:
                    number, text = hits[0]
                    out.append(
                        ctx.finding(
                            "B13", GROUP, "涉及钱的句子要带等级标签", page.rel, number, "、".join(
                                word for word in keywords if word in text
                            )[:60],
                            "这句涉及钱，但同一行和整段都没有等级标签：" + "／".join(labels), text,
                            "在这句后面加「（" + labels[0] + "）」这类标签",
                        )
                    )
                    continue
            for number, text in lines:
                if any(word in text for word in keywords) and not any(label in text for label in labels):
                    out.append(
                        ctx.finding(
                            "B13", GROUP, "涉及钱的句子要带等级标签", page.rel, number, "、".join(
                                word for word in keywords if word in text
                            )[:60],
                            "这句涉及钱，同一行没带等级标签：" + "／".join(labels), text,
                            "在这句后面加「（" + labels[0] + "）」这类标签",
                        )
                    )
    return out


def _paragraphs(page: Page) -> list[list[tuple[int, str]]]:
    """Body split into paragraphs (blank-line separated, headings break them)."""
    out: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    in_fence = False
    for number, text in page.body_numbered():
        if _FENCE_RE.match(text):
            in_fence = not in_fence
        if in_fence:
            if current:
                out.append(current)
                current = []
            continue
        if not text.strip() or _HEADING_RE.match(text):
            if current:
                out.append(current)
                current = []
            continue
        current.append((number, text))
    if current:
        out.append(current)
    return out


CHECKS: list[tuple[str, str, str, Any]] = [
    ("B7", GROUP, "逐条表核对", check_b7),
    ("B8", GROUP, "漏列：正文带事实的行", check_b8),
    ("B9", GROUP, "快照文件头", check_b9),
    ("B10", GROUP, "判断词", check_b10),
    ("B11", GROUP, "出处是本地路径", check_b11),
    ("B12", GROUP, "出处行写全", check_b12),
    ("B13", GROUP, "涉及钱的句子要带等级标签", check_b13),
]