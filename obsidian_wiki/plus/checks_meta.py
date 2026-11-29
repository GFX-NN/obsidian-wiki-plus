"""甲组: the checks upstream's `lint` cannot make, because it hardcodes a schema.

Numbered A1–A6 to match README_PLUS.md. Field mapping, ambiguous links, empty
sections, stale index pages and heading/block link resolution follow
claude-obsidian's `wiki-lint` (`lint_engine.py`, MIT — see THIRD_PARTY.md); the
implementation here is independent, driven by config instead of fixed rules.
"""

from __future__ import annotations

from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.context import CheckContext
from obsidian_wiki.plus.model import Finding, Page, norm_anchor

GROUP = "甲"


def check_a1(ctx: CheckContext) -> list[Finding]:
    """Required frontmatter fields, looked up under the vault's own names.

    `required: [title, category]` plus `map: {title: summary, category: type}`
    means a page satisfies "title" by carrying `summary`. Without the map,
    upstream reports every page of a vault that names things differently as
    missing all six fields, and the finding is useless.
    """
    cfg = ctx.settings("A1")
    required = [str(item) for item in plus_config.as_list(cfg.get("required"))]
    mapping = {str(key): str(value) for key, value in (cfg.get("map") or {}).items()}
    out: list[Finding] = []
    if not required:
        return out
    for page in ctx.vault.pages:
        present = {key.lower() for key, value in page.frontmatter.items() if value not in (None, "", [])}
        missing: list[str] = []
        for name in required:
            mapped = mapping.get(name) or mapping.get(name.lower())
            candidates = {name.lower()} | ({mapped.lower()} if mapped else set())
            if candidates & present:
                continue
            missing.append(f"{name}（映射为 {mapped}）" if mapped else name)
        if missing:
            out.append(
                ctx.finding(
                    "A1", GROUP, "必须字段（字段名可映射）", page.rel, 1, "", "缺字段：" + "、".join(missing),
                    "已有字段：" + "、".join(page.frontmatter) if page.frontmatter else "页顶没有字段",
                    "在页顶补上这些字段，或在配置 checks.A1.required / checks.A1.map 里改成本库的字段名",
                )
            )
    return out


def check_a2(ctx: CheckContext) -> list[Finding]:
    """Links whose target matches more than one page.

    `[[目录]]` when both `平台/目录.md` and `对标网站/目录.md` exist navigates
    somewhere the author did not choose. Obsidian resolves it silently; this
    check asks for a path-qualified link instead.
    """
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for link in page.links:
            matches = ctx.vault.resolve(link.target, page)
            if len(matches) < 2:
                continue
            out.append(
                ctx.finding(
                    "A2", GROUP, "有歧义的链接", page.rel, link.line, link.target,
                    f"[[{link.target}]] 对得上 {len(matches)} 个页：" + "、".join(item.rel for item in matches[:4]),
                    page.line(link.line),
                    "把链接改成带文件夹的写法，例如 [[平台/" + matches[0].name + "]]",
                )
            )
    return out


def check_a3(ctx: CheckContext) -> list[Finding]:
    """A section with no content of its own, before the next sibling heading.

    A heading whose next line is a deeper heading is a container (a page title
    above `## sections`), not an empty section, so the range stops at the next
    heading of the same or a higher level.
    """
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for heading in page.headings:
            body = page.body_lines[
                heading.line - page.body_first_line + 1: heading.end_line - page.body_first_line + 1
            ]
            if any(line.strip() for line in body):
                continue
            out.append(
                ctx.finding(
                    "A3", GROUP, "空段落", page.rel, heading.line, heading.text,
                    f"标题「{heading.text}」下面没有内容", page.line(heading.line),
                    "补内容，或者把这个标题删掉",
                )
            )
    return out


def check_a4(ctx: CheckContext) -> list[Finding]:
    """Index pages that list a page that is gone, or miss a page that exists.

    Which pages count as "the index" and which pages it must cover are both
    config, because "every page must be on the home page" is only true for
    small vaults.
    """
    cfg = ctx.settings("A4")
    index_globs = [str(item) for item in plus_config.as_list(cfg.get("pages"))]
    scope_globs = [str(item) for item in plus_config.as_list(cfg.get("scope"))]
    if not index_globs:
        return []
    out: list[Finding] = []
    index_pages = [page for page in ctx.vault.pages if plus_config.glob_match(page.rel, index_globs)]
    covered: set[str] = set()
    for page in index_pages:
        for link in page.links:
            matches = ctx.vault.resolve(link.target, page)
            if not matches and ctx.vault.exists(link.target, page):
                continue  # an excluded page or an attachment is not a stale entry
            if not matches:
                out.append(
                    ctx.finding(
                        "A4", GROUP, "目录过期", page.rel, link.line, link.target,
                        f"目录列了不存在的页：{link.target}", page.line(link.line),
                        "把这个条目改成现有页，或者删掉",
                    )
                )
                continue
            covered.update(item.rel for item in matches)
    scope = [page for page in ctx.vault.pages if plus_config.glob_match(page.rel, scope_globs)] if scope_globs else list(ctx.vault.pages)
    for page in scope:
        if page in index_pages or page.rel in covered:
            continue
        out.append(
            ctx.finding(
                "A4", GROUP, "目录过期", index_pages[0].rel if index_pages else page.rel, 0, page.rel,
                f"目录漏了存在的页：{page.rel}", "", "在目录页加一条链接，或者把该页从 checks.A4.scope 里排除",
            )
        )
    return out


def check_a5(ctx: CheckContext) -> list[Finding]:
    """`[[page#heading]]` and `[[page#^block]]` whose anchor does not exist."""
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for link in page.links:
            if not link.anchor:
                continue
            targets = ctx.vault.resolve(link.target, page) if link.target else [page]
            if not targets:
                continue  # a plain missing target is upstream's dead-link check
            for target in targets:
                if _anchor_exists(target, link.anchor, link.anchor_kind):
                    continue
                kind = "块" if link.anchor_kind == "block" else "标题"
                out.append(
                    ctx.finding(
                        "A5", GROUP, "链接到标题/块对不上", page.rel, link.line, link.target,
                        f"{target.rel} 里没有这个{kind}：{link.anchor}", page.line(link.line),
                        "改成目标页真实存在的标题或块 id",
                    )
                )
    return out


def _anchor_exists(page: Page, anchor: str, kind: str | None) -> bool:
    if kind == "block" or anchor.startswith("^"):
        return anchor.lstrip("^").lower() in page.block_ids()
    wanted = norm_anchor(anchor)
    return any(norm_anchor(heading.text) == wanted for heading in page.headings)


def check_a6(ctx: CheckContext) -> list[Finding]:
    """A6's own finding: an exclude/allowlist rule that matches nothing.

    A typo in an exclude glob is invisible otherwise — the folder it was meant
    to skip keeps reporting findings, and the rule looks like it works. The
    suppression itself happens in the runner; the allowlisted counts appear in
    the summary instead of as findings.
    """
    out: list[Finding] = []
    exclude = [str(item) for item in plus_config.as_list(ctx.config.get("exclude"))]
    for pattern in exclude:
        matched = [page.rel for page in ctx.vault.pages] + list(ctx.vault.excluded)
        if not any(plus_config.glob_match(rel, [pattern]) for rel in matched):
            out.append(
                ctx.finding(
                    "A6", GROUP, "排除与允许清单", ".obsidian-wiki-plus.yaml", 0, pattern,
                    f"排除规则没有匹配到任何页：{pattern}", "", "改成能匹配的 glob，或者删掉这条规则",
                )
            )
    return out


CHECKS: list[tuple[str, str, str, Any]] = [
    ("A1", GROUP, "必须字段（字段名可映射）", check_a1),
    ("A2", GROUP, "有歧义的链接", check_a2),
    ("A3", GROUP, "空段落", check_a3),
    ("A4", GROUP, "目录过期", check_a4),
    ("A5", GROUP, "链接到标题/块对不上", check_a5),
    ("A6", GROUP, "排除与允许清单", check_a6),
]