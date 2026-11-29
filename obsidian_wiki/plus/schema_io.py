"""Rule interchange: fileClass definitions in, JSON Schema in and out.

Two ecosystems already describe "what fields may a page of this type carry":

- Metadata Menu / fileclass notes (`_fileclass/*.md`, or a JSON export) list a
  class's fields with their option lists.
- JSON Schema (2020-12) as used by mdvs and remark-lint-frontmatter-schema.

`lint-plus` reads neither at runtime by accident — E23's `fileclass` config lists
the files, and `--schema-import` / `--schema-export` convert in both directions.
The point is that someone who already wrote their rules for another tool does
not have to retype them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus import yamlmini

#: Option lists shorter than this are treated as "some values seen", not a
#: closed vocabulary, by `infer-schema`; importing never applies the limit.
SCHEMA_URI = "https://json-schema.org/draft/2020-12/schema"


def load_fileclass(paths: list[str]) -> tuple[dict[str, dict[str, list[str]]], list[str]]:
    """(class name -> field -> allowed options, error messages) from fileClass files."""
    classes: dict[str, dict[str, list[str]]] = {}
    errors: list[str] = []
    for raw in paths:
        path = Path(raw)
        try:
            if not path.is_file():
                errors.append(f"{raw}: 文件不存在")
                continue
            text = path.read_text(encoding="utf-8-sig")
            if path.suffix.lower() in (".json",):
                data = json.loads(text)
            elif path.suffix.lower() in (".yaml", ".yml"):
                data = yamlmini.load(text)
            else:
                data = _markdown_frontmatter(text)
            for name, fields in _normalise_classes(data):
                merged = classes.setdefault(name, {})
                for field_name, options in fields.items():
                    merged.setdefault(field_name, options)
        except Exception as exc:  # a broken rule file must not abort the whole run
            errors.append(f"{raw}: 读不了（{exc}）")
    return classes, errors


def _markdown_frontmatter(text: str) -> Any:
    lowered = text.lstrip()
    if not lowered.startswith("---"):
        raise ValueError("没有 YAML 头")
    body = lowered[3:]
    end = body.find("\n---")
    if end < 0:
        raise ValueError("YAML 头没有结束的 ---")
    return yamlmini.load(body[:end])


def _normalise_classes(data: Any) -> list[tuple[str, dict[str, list[str]]]]:
    """Accept the few shapes a fileClass export actually takes."""
    if isinstance(data, dict) and "fileclass" in data:
        data = data["fileclass"]
    items = data if isinstance(data, list) else [data]
    out: list[tuple[str, dict[str, list[str]]]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("fileClass") or item.get("class") or "").strip()
        if not name:
            continue
        fields = item.get("fields") or {}
        mapping: dict[str, list[str]] = {}
        if isinstance(fields, dict):
            for field_name, spec in fields.items():
                mapping[str(field_name)] = _options_of(spec)
        elif isinstance(fields, list):
            for spec in fields:
                if isinstance(spec, dict) and spec.get("name"):
                    mapping[str(spec["name"])] = _options_of(spec)
        out.append((name, mapping))
    return out


def _options_of(spec: Any) -> list[str]:
    if isinstance(spec, dict):
        options = spec.get("options") or spec.get("values") or []
    else:
        options = spec if isinstance(spec, list) else []
    if isinstance(options, str):
        return [part.strip() for part in options.split(",") if part.strip()]
    return [str(item) for item in options if str(item).strip()]


def export_json_schema(config: dict[str, Any], title: str = "obsidian-wiki-plus rules") -> dict[str, Any]:
    """A JSON Schema 2020-12 document describing the config's field rules."""
    c14 = plus_config.settings(config, "C14")
    c15 = plus_config.settings(config, "C15")
    c16 = plus_config.settings(config, "C16")
    c17 = plus_config.settings(config, "C17")
    a1 = plus_config.settings(config, "A1")
    required = [str(item) for item in plus_config.as_list(a1.get("required"))]
    enums = {str(key): [str(item) for item in plus_config.as_list(value)] for key, value in (c15.get("enums") or {}).items()}
    relation_fields = [str(item) for item in plus_config.as_list(c16.get("fields"))]
    due_fields = [str(item) for item in plus_config.as_list(c17.get("fields"))]
    sections = {str(key): [str(item) for item in plus_config.as_list(value)] for key, value in (c14.get("sections") or {}).items()}

    properties: dict[str, Any] = {}
    for name in required:
        properties[name] = {"type": "string"}
    for name, values in enums.items():
        properties[name] = {"type": "string", "enum": values}
    for name in relation_fields:
        properties[name] = {"type": "string", "pattern": r"^\[\[[^\]]+\]\]$"}
    for name in due_fields:
        properties[name] = {"type": "string", "format": "date"}
    definitions: dict[str, Any] = {}
    for page_type, titles in sections.items():
        definitions[page_type] = {
            "type": "object",
            "properties": dict(properties),
            "required": required,
            "x-obsidian-wiki-plus-sections": titles,
        }
    if not definitions:
        definitions["page"] = {"type": "object", "properties": dict(properties), "required": required}
    return {
        "$schema": SCHEMA_URI,
        "title": title,
        "description": "Field rules exported from an obsidian-wiki-plus config.",
        "type": "object",
        "properties": properties,
        "required": required,
        "$defs": definitions,
    }


def import_json_schema(path: Path) -> dict[str, Any]:
    """A partial config (`checks.C15.enums` + `checks.A1.required`) from a JSON Schema."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON Schema {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"JSON Schema {path} must be an object")
    enums: dict[str, list[str]] = {}
    required: list[str] = []
    for source in [data, *[value for value in (data.get("$defs") or {}).values() if isinstance(value, dict)]]:
        properties = source.get("properties") or {}
        if not isinstance(properties, dict):
            continue
        for name, spec in properties.items():
            if not isinstance(spec, dict):
                continue
            values = spec.get("enum")
            if isinstance(values, list) and values:
                enums.setdefault(str(name), [str(item) for item in values])
        for name in plus_config.as_list(source.get("required")):
            if str(name) not in required:
                required.append(str(name))
    return {
        "checks": {
            "A1": {"required": required},
            "C15": {"enums": enums},
        }
    }