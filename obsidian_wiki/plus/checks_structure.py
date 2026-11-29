"""丙组: per-page-type rules, all of them written in the config.

A vault of business research has page types — 平台, 项目, 对标网站 — and each
type owes the reader certain sections and certain closed vocabularies. Doing
that with fixed code would only fit one vault, so the rules live in
`checks.C14.sections` / `checks.C15.enums`; `presets/business-research.yaml`
ships one ready-made set.
"""

from __future__ import annotations

import re
from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.context import CheckContext, parse_date
from obsidian_wiki.plus.model import Finding, norm_space

GROUP = "丙"

_WIKILINK_INNER_RE = re.compile(r"\[\[([^\[\]|#]+)")


def check_c14(ctx: CheckContext) -> list[Finding]:
    """Required sections for each page type."""
    cfg = ctx.settings("C14")
    type_field = str(cfg.get("typeField", "type"))
    sections: dict[str, list[str]] = {
        str(key): [str(item) for item in plus_config.as_list(value)]
        for key, value in (cfg.get("sections") or {}).items()
    }
    if not sections:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        page_type = norm_space(page.field_text(type_field))
        if page_type not in sections:
            continue
        for title in sections[page_type]:
            if page.has_section(title):
                continue
            out.append(
                ctx.finding(
                    "C14", GROUP, "按页面类型必须有的段落", page.rel, 1, page_type,
                    f"type: {page_type} 的页缺「{title}」这一段", page.field_text(type_field),
                    f"补一个「## {title}」段落",
                )
            )
    return out


def check_c15(ctx: CheckContext) -> list[Finding]:
    """Closed vocabularies, and the evidence some values must bring with them."""
    cfg = ctx.settings("C15")
    enums: dict[str, list[str]] = {
        str(key): [str(item) for item in plus_config.as_list(value)]
        for key, value in (cfg.get("enums") or {}).items()
    }
    conditionals: dict[str, dict] = {
        str(key): dict(value or {}) for key, value in (cfg.get("conditionals") or {}).items()
    }
    if not enums and not conditionals:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for field_name, allowed in enums.items():
            value = norm_space(page.field_text(field_name))
            if not value:
                continue
            if value not in allowed:
                out.append(
                    ctx.finding(
                        "C15", GROUP, "页顶属性取值", page.rel, 1, field_name,
                        f"{field_name} 的值「{value}」不在允许范围：{'／'.join(allowed)}", page.field_text(field_name),
                        f"改成 {'／'.join(allowed)} 之一",
                    )
                )
                continue
            rule = conditionals.get(value) or {}
            for title in plus_config.as_list(rule.get("sections")):
                if page.has_section(str(title)):
                    continue
                out.append(
                    ctx.finding(
                        "C15", GROUP, "页顶属性取值", page.rel, 1, field_name,
                        f"{field_name} 写成「{value}」时必须有「{title}」这一段", page.field_text(field_name),
                        f"补一个「## {title}」段落，说明为什么是「{value}」",
                    )
                )
        for value, rule in conditionals.items():
            if "fields" not in rule:
                continue
            for field_name in plus_config.as_list(rule.get("fields")):
                if norm_space(page.field_text(field_name)) != value:
                    continue
                for title in plus_config.as_list(rule.get("sections")):
                    if page.has_section(str(title)):
                        continue
                    out.append(
                        ctx.finding(
                            "C15", GROUP, "页顶属性取值", page.rel, 1, field_name,
                            f"{field_name} 写成「{value}」时必须有「{title}」这一段", page.field_text(field_name),
                            f"补一个「## {title}」段落",
                        )
                    )
    return out


def check_c16(ctx: CheckContext) -> list[Finding]:
    """Relation fields must be `[[links]]` that resolve to a real page."""
    cfg = ctx.settings("C16")
    fields = [str(item) for item in plus_config.as_list(cfg.get("fields"))]
    if not fields:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for field_name in fields:
            value = page.field(field_name)
            if value in (None, "", []):
                continue
            items = value if isinstance(value, list) else [item for item in str(value).split(",") if item.strip()]
            for item in items:
                text = str(item).strip()
                if not text:
                    continue
                targets = _WIKILINK_INNER_RE.findall(text)
                if not targets:
                    out.append(
                        ctx.finding(
                            "C16", GROUP, "关系属性必须是链接且对得上", page.rel, 1, field_name,
                            f"{field_name} 的值不是 [[链接]]：{text}", text,
                            f"改成 [[页名]] 的写法",
                        )
                    )
                    continue
                for target in targets:
                    if ctx.vault.resolve(target.strip(), page):
                        continue
                    out.append(
                        ctx.finding(
                            "C16", GROUP, "关系属性必须是链接且对得上", page.rel, 1, field_name,
                            f"{field_name} 指向的页不存在：{target.strip()}", text,
                            "把这页建出来，或者改成一个存在的页名",
                        )
                    )
    return out


def check_c17(ctx: CheckContext) -> list[Finding]:
    """Review dates that have already passed. Reported, never changed."""
    cfg = ctx.settings("C17")
    fields = [str(item) for item in plus_config.as_list(cfg.get("fields"))]
    if not fields:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for field_name in fields:
            raw = page.field_text(field_name)
            due = parse_date(raw)
            if due is None or due >= ctx.today:
                continue
            out.append(
                ctx.finding(
                    "C17", GROUP, "到期复查", page.rel, 1, field_name,
                    f"{field_name} 到期了：{raw}（今天 {ctx.today.isoformat()}）", page.field_text(field_name),
                    "复查这页后把日期改成下一次复查日（本命令只报不改）",
                )
            )
    return out


CHECKS: list[tuple[str, str, str, Any]] = [
    ("C14", GROUP, "按页面类型必须有的段落", check_c14),
    ("C15", GROUP, "页顶属性取值", check_c15),
    ("C16", GROUP, "关系属性必须是链接且对得上", check_c16),
    ("C17", GROUP, "到期复查", check_c17),
]