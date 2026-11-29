"""A YAML subset loader, so `lint-plus` works on a bare Python install.

Upstream's core wheel has no runtime dependencies (`dependencies = []` in
pyproject.toml) and that is worth keeping: `pip install obsidian-wiki-plus`
must not drag a wheel set along just to read one config file. PyYAML is used
when it happens to be installed; otherwise this parser reads the same file.

The subset is exactly what a lint config needs — nested mappings, block lists,
lists of mappings, inline `[a, b]` lists, quoted and bare scalars, comments.
It deliberately rejects tab indentation and anything it does not understand
instead of guessing, because a silently mis-parsed rule would change what gets
reported.

`tests/plus/test_plus_yamlmini.py` asserts both loaders produce the same tree
for every preset shipped in the repo.
"""

from __future__ import annotations

import re
from typing import Any

_TRUE = frozenset({"true", "yes", "on"})
_FALSE = frozenset({"false", "no", "off"})
_NULL = frozenset({"null", "~", ""})
_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def load(text: str) -> Any:
    """Parse `text` with PyYAML when installed, else with the built-in subset."""
    try:
        import yaml
    except ImportError:
        return loads_builtin(text)
    loaded = yaml.safe_load(text)
    return {} if loaded is None else loaded


def loads_builtin(text: str) -> Any:
    """Parse the YAML subset without PyYAML. Raises ValueError on anything else."""
    lines = _significant_lines(text)
    if not lines:
        return {}
    value, index = _parse_block(lines, 0, lines[0][0])
    if index != len(lines):
        raise ValueError(f"line {lines[index][2]}: unexpected indentation")
    return value


# ── line handling ────────────────────────────────────────────────────────────


def _significant_lines(text: str) -> list[tuple[int, str, int]]:
    """(indent, content, 1-based line number) for every line that carries data."""
    out: list[tuple[int, str, int]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = _strip_comment(raw).rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        if stripped[: indent + 1].count("\t"):
            raise ValueError(f"line {number}: tab indentation is not supported")
        content = stripped[indent:]
        if content == "---" or content == "...":
            continue
        out.append((indent, content, number))
    return out


def _strip_comment(line: str) -> str:
    """Drop a trailing `#` comment, ignoring `#` inside quotes."""
    quote = ""
    for index, char in enumerate(line):
        if quote:
            if char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index]
    return line


def _is_item(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def _looks_like_mapping(content: str) -> bool:
    """`key: value` or `key:` — a bare `- foo: bar` list item is a mapping."""
    match = re.match(r"^[^:#][^:]*:(\s|$)", content)
    return bool(match)


# ── block parsing ────────────────────────────────────────────────────────────


def _parse_block(lines: list[tuple[int, str, int]], index: int, indent: int) -> tuple[Any, int]:
    if _is_item(lines[index][1]):
        return _parse_list(lines, index, indent)
    return _parse_mapping(lines, index, indent)


def _parse_mapping(lines: list[tuple[int, str, int]], index: int, indent: int) -> tuple[dict, int]:
    out: dict[str, Any] = {}
    while index < len(lines):
        line_indent, content, number = lines[index]
        if line_indent < indent:
            break
        if line_indent > indent:
            raise ValueError(f"line {number}: unexpected indentation")
        if _is_item(content):
            break
        if not _looks_like_mapping(content):
            raise ValueError(f"line {number}: expected 'key: value'")
        key, _, rest = content.partition(":")
        key = _unquote(key.strip())
        rest = rest.strip()
        index += 1
        if rest:
            out[key] = _scalar(rest)
        elif index < len(lines):
            next_indent, next_content, _ = lines[index]
            if next_indent > line_indent:
                out[key], index = _parse_block(lines, index, next_indent)
            elif next_indent == line_indent and _is_item(next_content):
                out[key], index = _parse_list(lines, index, next_indent)
            else:
                out[key] = None
        else:
            out[key] = None
    return out, index


def _parse_list(lines: list[tuple[int, str, int]], index: int, indent: int) -> tuple[list, int]:
    out: list[Any] = []
    while index < len(lines):
        line_indent, content, number = lines[index]
        if line_indent != indent or not _is_item(content):
            break
        item = content[1:].strip()
        index += 1
        if not item:
            if index < len(lines) and lines[index][0] > indent:
                value, index = _parse_block(lines, index, lines[index][0])
            else:
                value = None
            out.append(value)
            continue
        if _looks_like_mapping(item):
            block: list[tuple[int, str, int]] = []
            while index < len(lines) and lines[index][0] > indent:
                block.append(lines[index])
                index += 1
            # The item's own keys sit at the indent of the lines under it, not
            # at a guessed indent+2: `- name: x` followed by a deeper `type: y`
            # is one mapping whose keys are all at the deeper indent.
            item_indent = min((line[0] for line in block), default=indent + 2)
            block.insert(0, (item_indent, item, number))
            value, consumed = _parse_mapping(block, 0, item_indent)
            if consumed != len(block):
                raise ValueError(f"line {block[consumed][2]}: unexpected indentation")
            out.append(value)
            continue
        out.append(_scalar(item))
        # A plain scalar may carry a deeper nested block (`- name:` then indented
        # keys) only when the scalar was itself a key; anything else is an error.
        if index < len(lines) and lines[index][0] > indent:
            raise ValueError(f"line {lines[index][2]}: unexpected indentation under a list scalar")
    return out, index


# ── scalars ──────────────────────────────────────────────────────────────────


def _scalar(raw: str) -> Any:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [] if not inner else [_scalar(part) for part in _split_inline(inner)]
    if raw.startswith("{") and raw.endswith("}"):
        inner = raw[1:-1].strip()
        out: dict[str, Any] = {}
        for part in ([] if not inner else _split_inline(inner)):
            key, _, value = part.partition(":")
            out[_unquote(key.strip())] = _scalar(value)
        return out
    if raw.startswith(("'", '"')):
        return _unquote(raw)
    lowered = raw.lower()
    if lowered in _NULL:
        return None
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    if _INT_RE.match(raw):
        return int(raw)
    if _FLOAT_RE.match(raw):
        return float(raw)
    return raw


def _split_inline(inner: str) -> list[str]:
    parts: list[str] = []
    current = ""
    quote = ""
    for char in inner:
        if quote:
            current += char
            if char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
            current += char
        elif char == ",":
            parts.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def _unquote(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] == "'":
        return raw[1:-1].replace("''", "'")
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] == '"':
        body = raw[1:-1]
        return (
            body.replace("\\\\", "\0")
            .replace('\\"', '"')
            .replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace("\0", "\\")
        )
    return raw
