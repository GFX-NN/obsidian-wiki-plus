"""戊组: what mature community practice already does, folded into the same report.

Each check names who it follows in README_PLUS.md's table; the citations are in
`讨论/检查程序同类比较_1130/plus要加什么_调研.md` for the project and in
THIRD_PARTY.md for the repo. Nothing here copies code — the behaviours are
reimplemented against the config.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus import schema_io, urls
from obsidian_wiki.plus.context import CheckContext, parse_date
from obsidian_wiki.plus.model import Finding, norm_space

GROUP = "戊"

_DATE_FORMATS = (
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "YYYY-MM-DD"),
    (re.compile(r"^\d{4}/\d{1,2}/\d{1,2}$"), "YYYY/M/D"),
    (re.compile(r"^\d{4}年\d{1,2}月\d{1,2}日$"), "YYYY年M月D日"),
)
_HTTP_RE = re.compile(r"https?://[^\s)\]>\"']+")


def _key_norm(text: str) -> str:
    return re.sub(r"[\s_\-]+", "", str(text).lower())


def check_e23(ctx: CheckContext) -> list[Finding]:
    """fileClass / Metadata Menu rule files: do they say the same as the config?"""
    cfg = ctx.settings("E23")
    paths = [str(item) for item in plus_config.as_list(cfg.get("fileclass"))]
    if not paths:
        return []
    classes, errors = schema_io.load_fileclass(paths)
    out: list[Finding] = []
    for message in errors:
        out.append(ctx.finding("E23", GROUP, "规则文件互通", message, 0, "", message, "", "修好这个规则文件，或者从 checks.E23.fileclass 里去掉"))
    enums = {
        str(key): [str(item) for item in plus_config.as_list(value)]
        for key, value in (plus_config.settings(ctx.config, "C15").get("enums") or {}).items()
    }
    for name, fields in sorted(classes.items()):
        for field_name, options in sorted(fields.items()):
            if not options:
                continue
            if field_name not in enums:
                out.append(
                    ctx.finding(
                        "E23", GROUP, "规则文件互通", name, 0, field_name,
                        f"fileClass「{name}」给 {field_name} 定了 {len(options)} 个取值，但配置 checks.C15.enums 里没有这个字段",
                        "、".join(options[:6]),
                        f"把 {field_name} 的取值补进 checks.C15.enums，或者删掉 fileClass 里的这条",
                    )
                )
                continue
            missing = [value for value in options if value not in enums[field_name]]
            if missing:
                out.append(
                    ctx.finding(
                        "E23", GROUP, "规则文件互通", name, 0, field_name,
                        f"fileClass「{name}」允许 {field_name} = " + "、".join(missing) + "，配置 C15 不允许",
                        "、".join(enums[field_name]),
                        "两边对齐：改 fileClass 的 options，或者改 checks.C15.enums",
                    )
                )
    return out


def check_e24(ctx: CheckContext) -> list[Finding]:
    """No type rules at all on a vault with pages: offer `infer-schema`."""
    cfg = ctx.settings("E24")
    minimum = int(cfg.get("minPages", 1))
    if len(ctx.vault.pages) < minimum:
        return []
    c14 = plus_config.settings(ctx.config, "C14")
    c15 = plus_config.settings(ctx.config, "C15")
    if c14.get("sections") or c15.get("enums"):
        return []
    return [
        ctx.finding(
            "E24", GROUP, "规则还是空的（可跑 infer-schema）", ".obsidian-wiki-plus.yaml", 0, "",
            "配置里没有 C14 段落规则也没有 C15 取值规则，丙组实际上是空跑", f"{len(ctx.vault.pages)} 页",
            "跑 obsidian-wiki lint-plus infer-schema --vault <库> 生成一份初始规则，改过再粘进配置",
        )
    ]


def check_e25(ctx: CheckContext) -> list[Finding]:
    """Frontmatter drift: lookalike keys, near-duplicate values, mixed date formats.

    Two kinds of lookalike key: spellings that normalise to the same key
    (	ags / Tags), and the same idea under two names — 状态 and status,
    which only the config can know are the same field. liases supplies the
    second kind.
    """
    cfg = ctx.settings("E25")
    aliases = {
        str(key): [str(item) for item in plus_config.as_list(value)]
        for key, value in (cfg.get("aliases") or {}).items()
    }
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for canonical, variants in aliases.items():
            present = [
                name for name in [canonical, *variants]
                if page.field(name) not in (None, "", [])
            ]
            if len(present) < 2:
                continue
            out.append(
                ctx.finding(
                    "E25", GROUP, "页顶字段走样", page.rel, 1, "、".join(present),
                    "同一个意思写了两个字段：" + "、".join(present), "",
                    "只留 " + canonical + "，把另一个的值并过来",
                )
            )
    keys_by_norm: dict[str, Counter] = {}
    for page in ctx.vault.pages:
        seen: dict[str, list[str]] = {}
        for key in page.frontmatter:
            seen.setdefault(_key_norm(key), []).append(key)
            keys_by_norm.setdefault(_key_norm(key), Counter())[key] += 1
        for group in seen.values():
            if len(group) < 2:
                continue
            out.append(
                ctx.finding(
                    "E25", GROUP, "页顶字段走样", page.rel, 1, "、".join(group),
                    "同一页出现相似键名：" + "、".join(group), "",
                    "只留一个名字，其余的值并过去",
                )
            )
    for norm_key, spellings in sorted(keys_by_norm.items()):
        if len(spellings) < 2:
            continue
        majority = spellings.most_common(1)[0][0]
        for page in ctx.vault.pages:
            odd = [key for key in page.frontmatter if _key_norm(key) == norm_key and key != majority]
            for key in odd:
                out.append(
                    ctx.finding(
                        "E25", GROUP, "页顶字段走样", page.rel, 1, key,
                        f"键名写法不统一：这页用「{key}」，库里多数用「{majority}」", "",
                        f"改成「{majority}」",
                    )
                )
    out.extend(_value_drift(ctx))
    return out


def _value_drift(ctx: CheckContext) -> list[Finding]:
    """Same value spelled two ways, and the same field in two date formats."""
    out: list[Finding] = []
    formats: dict[str, Counter] = {}
    per_page: dict[tuple[str, str], str] = {}
    for page in ctx.vault.pages:
        for key in page.frontmatter:
            text = norm_space(page.field_text(key))
            if not text:
                continue
            per_page[(page.rel, key)] = text
            for pattern, label in _DATE_FORMATS:
                if pattern.match(text):
                    formats.setdefault(key, Counter())[label] += 1
    for key in sorted({key for _, key in per_page}):
        raw: Counter = Counter()
        for (rel, field_name), text in per_page.items():
            if field_name == key:
                raw[text] += 1
        if len(raw) < 2:
            continue
        canonical: dict[str, list[str]] = {}
        for text, count in raw.items():
            canonical.setdefault(text.replace("，", "、").replace("／", "/"), []).append(text)
        for spellings in canonical.values():
            if len(spellings) < 2:
                continue
            keep = max(spellings, key=lambda item: raw[item])
            for text in spellings:
                if text == keep:
                    continue
                pages = [rel for (rel, field_name), value in per_page.items() if field_name == key and value == text]
                for rel in sorted(pages)[:3]:
                    out.append(
                        ctx.finding(
                            "E25", GROUP, "页顶字段走样", rel, 1, key,
                            f"同一个值有两种写法：这页写「{text}」，多数写「{keep}」", "",
                            f"改成「{keep}」",
                        )
                    )
    for key, counter in sorted(formats.items()):
        if len(counter) < 2:
            continue
        keep = counter.most_common(1)[0][0]
        for (rel, field_name), text in per_page.items():
            if field_name != key:
                continue
            for pattern, label in _DATE_FORMATS:
                if pattern.match(text) and label != keep:
                    out.append(
                        ctx.finding(
                            "E25", GROUP, "页顶字段走样", rel, 1, key,
                            f"日期格式不统一：这页是 {label}，库里多数是 {keep}", text,
                            f"改成 {keep} 格式",
                        )
                    )
    return out


def check_e26(ctx: CheckContext) -> list[Finding]:
    """Symmetric relations written one way only."""
    cfg = ctx.settings("E26")
    fields = [str(item) for item in plus_config.as_list(cfg.get("fields"))]
    if not fields:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for field_name in fields:
            value = page.field(field_name)
            if value in (None, "", []):
                continue
            items = value if isinstance(value, list) else [value]
            for item in items:
                for target_name in re.findall(r"\[\[([^\[\]|#]+)", str(item)):
                    for target in ctx.vault.resolve(target_name.strip(), page):
                        back = target.field(field_name)
                        back_items = back if isinstance(back, list) else ([back] if back else [])
                        back_names = {
                            name.strip().lower()
                            for entry in back_items
                            for name in re.findall(r"\[\[([^\[\]|#]+)", str(entry))
                        }
                        if page.name.lower() in back_names:
                            continue
                        out.append(
                            ctx.finding(
                                "E26", GROUP, "双向关系只写了一边", page.rel, 1, field_name,
                                f"{field_name} 是对称关系：这页写了 [[{target.name}]]，那页没写回 [[{page.name}]]", "",
                                f"在 {target.rel} 的 {field_name} 里加上 [[{page.name}]]",
                            )
                        )
    return out


def check_e27(ctx: CheckContext) -> list[Finding]:
    """Pages nobody has touched for a long time, most-cited first."""
    cfg = ctx.settings("E27")
    field_name = str(cfg.get("field", "updated"))
    days = int(cfg.get("days", 365))
    top = int(cfg.get("top", 20))
    inbound: Counter = Counter()
    for node, targets in ctx.vault.outbound().items():
        for target in targets:
            inbound[target] += 1
    stale: list[tuple[int, str, str]] = []
    for page in ctx.vault.pages:
        updated = parse_date(page.field_text(field_name))
        if updated is None:
            continue
        age = (ctx.today - updated).days
        if age < days:
            continue
        stale.append((inbound.get(page.rel, 0), page.rel, f"{field_name} {updated.isoformat()}，{age} 天没动"))
    stale.sort(reverse=True)
    return [
        ctx.finding(
            "E27", GROUP, "过时页", rel, 0, str(cited),
            f"{message}（被引 {cited} 次）", "", "安排一次复查，或者标一个复查日期（本命令只报不改）",
        )
        for cited, rel, message in stale[:top]
    ]


def check_e28(ctx: CheckContext) -> list[Finding]:
    """Secret-shaped strings. Page, line and kind only — never the value."""
    cfg = ctx.settings("E28")
    patterns = plus_config.compile_patterns(cfg.get("patterns") or {})
    if not patterns:
        return []
    out: list[Finding] = []
    for page in ctx.vault.pages:
        for number, text in page.body_numbered():
            for name, pattern in sorted(patterns.items()):
                if not pattern.search(text):
                    continue
                out.append(
                    ctx.finding(
                        "E28", GROUP, "敏感信息", page.rel, number, name,
                        f"疑似敏感信息（类型：{name}），本报告不显示命中的值", "",
                        "把这行删掉或换成占位符；如果它不是密钥，把这条规则从 checks.E28.patterns 里去掉",
                    )
                )
    return out


def check_e29(ctx: CheckContext) -> list[Finding]:
    """Dead external URLs, cross-checked against the snapshots we already have."""
    cfg = ctx.settings("E29")
    if not cfg.get("enabled"):
        return []
    timeout = int(cfg.get("timeout", 5))
    limit = int(cfg.get("maxUrls", 50))
    found: list[tuple[str, str, int, str]] = []
    for page in ctx.vault.pages:
        for number, text in page.body_numbered():
            for url in _HTTP_RE.findall(text):
                found.append((url.rstrip(".,;、"), page.rel, number, text))
    if not found:
        return []
    unique = list(dict.fromkeys(item[0] for item in found))[:limit]
    status = urls.check_many(unique, timeout)
    snapshot_of: dict[str, str] = {}
    for row in ctx.rows:
        if row.link and ctx.snapshots.resolve(row.snapshot):
            snapshot_of.setdefault(row.link.strip(), row.snapshot)
    out: list[Finding] = []
    for url, rel, number, text in found:
        if url not in status or status[url] is not False:
            continue
        snapshot = snapshot_of.get(url)
        message = f"网址打不开了：{url}"
        fix = "换成新的网址，或者删掉这条引用"
        if snapshot:
            message += "（原页已失效，快照可用：%s）" % snapshot
            fix = "把引用改成快照路径并写明「原页已失效，快照可用」"
        out.append(ctx.finding("E29", GROUP, "外部网址死链", rel, number, url, message, text, fix))
    return out


def check_e30(ctx: CheckContext) -> list[Finding]:
    """Human verification records: missing or past their re-check window."""
    cfg = ctx.settings("E30")
    field_name = str(cfg.get("field", "最后核验"))
    days = int(cfg.get("days", 180))
    out: list[Finding] = []
    for page in ctx.vault.pages:
        raw = page.field_text(field_name)
        verified = parse_date(raw)
        if verified is None:
            out.append(
                ctx.finding(
                    "E30", GROUP, "核验记录", page.rel, 1, field_name,
                    f"页顶没有「{field_name}」日期（没有人核验过的记录）", raw,
                    f"核验后写一行 {field_name}: " + ctx.today.isoformat(),
                )
            )
            continue
        age = (ctx.today - verified).days
        if age <= days:
            continue
        out.append(
            ctx.finding(
                "E30", GROUP, "核验记录", page.rel, 1, field_name,
                f"上次核验 {verified.isoformat()}，已经 {age} 天（超过 {days} 天）", raw,
                "重新核一遍，再更新这个日期",
            )
        )
    return out


CHECKS: list[tuple[str, str, str, Any]] = [
    ("E23", GROUP, "规则文件互通（fileClass / JSON Schema）", check_e23),
    ("E24", GROUP, "规则还是空的（可跑 infer-schema）", check_e24),
    ("E25", GROUP, "页顶字段走样", check_e25),
    ("E26", GROUP, "双向关系只写了一边", check_e26),
    ("E27", GROUP, "过时页", check_e27),
    ("E28", GROUP, "敏感信息", check_e28),
    ("E29", GROUP, "外部网址死链", check_e29),
    ("E30", GROUP, "核验记录", check_e30),
]