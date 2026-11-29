"""`infer-schema`: draft a first config from the pages that already exist.

A new user's vault has structure in it — every 项目 page carries 状态, most carry
五个 sections — but nobody wants to type that into a YAML file by hand. This
reads the pages, works out what most of each type already does, and prints a
config. It only prints: nothing is written into the vault, and the output is a
starting point a human edits, not a verdict.

The thresholds are deliberate: a field on 80% of a type's pages becomes
`required` (below that it is ordinary variation), and a field with at most 12
distinct values becomes a closed vocabulary candidate.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from obsidian_wiki.plus.model import Vault

#: A field present on this share of a type's pages is proposed as required.
REQUIRED_SHARE = 0.8
#: A field with at most this many distinct values is proposed as an enum.
MAX_ENUM_VALUES = 12


def infer_config(vault: Vault, type_field: str = "type") -> dict[str, Any]:
    """A partial `lint-plus` config: required fields, enums, required sections."""
    by_type: dict[str, list] = {}
    for page in vault.pages:
        page_type = page.field_text(type_field).strip()
        if page_type:
            by_type.setdefault(page_type, []).append(page)

    sections: dict[str, list[str]] = {}
    enums: dict[str, list[str]] = {}
    required: list[str] = []
    field_counts: Counter = Counter()
    value_sets: dict[str, set[str]] = {}
    for page_type, pages in sorted(by_type.items()):
        total = len(pages)
        counts: Counter = Counter()
        for page in pages:
            for key in page.frontmatter:
                counts[key] += 1
                field_counts[key] += 1
                value_sets.setdefault(key, set()).add(page.field_text(key).strip())
        for field_name, count in counts.items():
            if count / total >= REQUIRED_SHARE and field_name not in required:
                required.append(field_name)
            values = {value for value in value_sets[field_name] if value}
            if 2 <= len(values) <= MAX_ENUM_VALUES and count / total >= REQUIRED_SHARE:
                enums.setdefault(field_name, [])
                for value in pages:
                    text = value.field_text(field_name).strip()
                    if text and text not in enums[field_name]:
                        enums[field_name].append(text)
        heading_counts: Counter = Counter()
        for page in pages:
            # Level 1 is the page title, not a section a page type owes.
            seen = {heading.text.strip() for heading in page.headings if heading.level >= 2}
            for title in seen:
                heading_counts[title] += 1
        guessed = [title for title, count in heading_counts.most_common() if count / total >= REQUIRED_SHARE]
        if guessed:
            sections[page_type] = sorted(set(guessed), key=guessed.index)
    return {
        "checks": {
            "A1": {"required": sorted(required), "map": {}},
            "C14": {"typeField": type_field, "sections": sections},
            "C15": {"enums": enums},
        }
    }


def dump_yaml(value: Any, indent: int = 0) -> str:
    """A small YAML emitter for the config shape `infer_config` produces."""
    pad = " " * indent
    if isinstance(value, dict):
        if not value:
            return pad + "{}\n"
        out = ""
        for key, item in value.items():
            if isinstance(item, (dict, list)) and item:
                out += f"{pad}{_key(key)}:\n{dump_yaml(item, indent + 2)}"
            else:
                out += f"{pad}{_key(key)}: {_inline(item)}\n"
        return out
    if isinstance(value, list):
        if not value:
            return pad + "[]\n"
        out = ""
        for item in value:
            if isinstance(item, (dict, list)) and item:
                out += f"{pad}-\n{dump_yaml(item, indent + 2)}"
            else:
                out += f"{pad}- {_inline(item)}\n"
        return out
    return pad + _inline(value) + "\n"


def _key(key: Any) -> str:
    text = str(key)
    return text if text and all(char.isalnum() or char in "_-." for char in text) else _quote(text)


def _inline(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        return "{}"
    if isinstance(value, list):
        return "[]" if not value else "[" + ", ".join(_inline(item) for item in value) + "]"
    return _quote(str(value))


def _quote(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'