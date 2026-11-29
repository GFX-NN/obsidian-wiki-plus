"""The `lint-plus` config file: defaults, loading, merging, validation.

One YAML file drives every check. Nothing about a particular vault is baked
into the code: field names, quote limits, banned words, required sections,
allowed values, symlinked relation fields, sensitive-data patterns and the
ledger's column names are all config. That is what lets the same release serve
this project's Chinese business-research vault and someone else's English PKM
vault (see `presets/`).

Load order, lowest priority first: `DEFAULTS` here, the preset named on the
command line, the config file, then command-line flags (`--exclude`, `--only`,
`--skip`, `--check-urls`, `--today`).
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path
from typing import Any, Iterable

from obsidian_wiki.plus import yamlmini

#: Default config file name, looked up at the vault root.
DEFAULT_CONFIG_NAME = ".obsidian-wiki-plus.yaml"

#: Every check id, in the order they are reported. Group ids match the groups in
#: README_PLUS.md: 甲 (upstream enhancements), 乙 (source ledger), 丙 (per-type
#: page rules), 丁 (graph), 戊 (community practice).
CHECK_IDS: tuple[str, ...] = (
    "A1", "A2", "A3", "A4", "A5", "A6",
    "B7", "B8", "B9", "B10", "B11", "B12", "B13",
    "C14", "C15", "C16", "C17",
    "D18", "D19", "D20", "D21", "D22",
    "E23", "E24", "E25", "E26", "E27", "E28", "E29", "E30",
)

#: Per-check defaults. A config only overrides what it names; lists replace.
DEFAULTS: dict[str, Any] = {
    "version": 1,
    "exclude": [],
    "allowlist": [],
    "tables": {
        # Ledger files, vault-relative globs. Empty = B7/B8 have nothing to read.
        "globs": [],
        # Extra folders a snapshot path may be relative to. The vault root and
        # this config file's folder are always tried first.
        "roots": [],
        # Column names in the ledger CSV. A value may be a list of candidate
        # names — real ledgers wrote `快照里的原文摘句` and `快照原文摘句` for the
        # same column, and one config has to cover both.
        "columns": {
            "page": "页名",
            "line": "行号",
            "content": "写的内容",
            "link": "链接",
            "fetchedAt": "抓取日期",
            "snapshot": "快照文件",
            "quote": ["原文摘句", "快照里的原文摘句", "快照原文摘句", "摘句"],
        },
    },
    "checks": {
        # ── 甲组: what upstream's lint misses ────────────────────────────
        "A1": {"enabled": True, "required": [], "map": {}},
        "A2": {"enabled": True},
        "A3": {"enabled": True},
        "A4": {"enabled": True, "pages": [], "scope": []},
        "A5": {"enabled": True},
        "A6": {"enabled": True},
        # ── 乙组: the source ledger ─────────────────────────────────────
        "B7": {"enabled": True, "maxQuoteChars": 300, "headTailWindow": 200, "separator": " … "},
        "B8": {"enabled": True, "excludePrefixes": [], "skipSections": ["出处"], "skipPages": []},
        "B9": {"enabled": True, "globs": []},
        "B10": {
            "enabled": True,
            "words": ["最", "适合", "关键", "建议", "推荐", "应该", "最好"],
            "marker": "推断",
        },
        "B11": {"enabled": True, "patterns": ["D:\\", "C:\\", "/Users/"]},
        "B12": {
            "enabled": True,
            "heading": "出处",
            "levels": ["官方", "一手", "二手", "社区"],
        },
        "B13": {
            "enabled": True,
            "keywords": ["佣金", "分成", "提现", "结算", "美元", "$", "%"],
            "labels": ["已核实", "官方说法", "二手说法", "社区说法"],
        },
        # ── 丙组: per page type ─────────────────────────────────────────
        "C14": {"enabled": True, "typeField": "type", "sections": {}},
        "C15": {"enabled": True, "enums": {}, "conditionals": {}},
        "C16": {"enabled": True, "fields": []},
        "C17": {"enabled": True, "fields": []},
        # ── 丁组: graph ─────────────────────────────────────────────────
        "D18": {"enabled": True, "minOutbound": 2},
        "D19": {"enabled": True, "minSize": 2},
        "D20": {"enabled": True, "minSide": 2},
        "D21": {"enabled": True, "minMentions": 3},
        "D22": {"enabled": True, "top": 10},
        # ── 戊组: community practice ────────────────────────────────────
        "E23": {"enabled": True, "fileclass": []},
        "E24": {"enabled": True, "minPages": 1},
        "E25": {"enabled": True, "aliases": {}},
        "E26": {"enabled": True, "fields": []},
        "E27": {"enabled": True, "days": 365, "field": "updated", "top": 20},
        "E28": {
            "enabled": True,
            "patterns": {
                "api_key": "sk-[A-Za-z0-9]{16,}",
                "aws_key": "AKIA[0-9A-Z]{16}",
                "password": "(?i)password\\s*[:=]\\s*\\S{6,}",
                "card": "\\b\\d{16}\\b",
                "national_id": "\\b\\d{17}[\\dXx]\\b",
                "private_key": "BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY",
            },
        },
        "E29": {"enabled": False, "maxUrls": 50, "timeout": 5},
        "E30": {"enabled": True, "field": "最后核验", "days": 180},
    },
}


def default_config() -> dict[str, Any]:
    """A fresh copy of the defaults, so a caller can mutate it safely."""
    import copy

    return copy.deepcopy(DEFAULTS)


def load_file(path: Path) -> dict[str, Any]:
    """Read one YAML config file. Raises ValueError with the file name on junk."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"cannot read config {path}: {exc}") from exc
    try:
        data = yamlmini.load(text)
    except ValueError as exc:
        raise ValueError(f"cannot parse config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"config {path} must be a mapping at the top level")
    return data


def find_config(vault: Path) -> Path | None:
    """The default config file at the vault root, if there is one."""
    candidate = vault / DEFAULT_CONFIG_NAME
    return candidate if candidate.is_file() else None


def merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge `override` into `base`; lists and scalars replace wholesale.

    Lists replace rather than append: a config that says `words: [最好]` means
    one word, not the defaults plus one.
    """
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = value
    return out


def absolutise(base: Path, config: dict[str, Any]) -> dict[str, Any]:
    """Resolve the config's own relative paths against the config file's folder.

    `allowlist` may be a path to a file (or a list of entries); E23's fileClass
    files are resolved the same way, so a vault can keep its config, its
    allowlist and its rule files in one subfolder. Ledger globs stay
    vault-relative: a ledger path describes the vault, not the config.
    """
    out = dict(config)
    for key in ("allowlist",):
        value = out.get(key)
        if isinstance(value, str) and value:
            candidate = base / value
            if candidate.is_file():
                out[key] = candidate.read_text(encoding="utf-8-sig").splitlines()
            else:
                out[key] = [value]
    fileclass = out.get("checks", {}).get("E23", {}).get("fileclass")
    if isinstance(fileclass, list):
        out["checks"]["E23"]["fileclass"] = [str(base / item) for item in fileclass]
    tables = out.get("tables", {})
    if isinstance(tables.get("globs"), list):
        out["tables"]["globs"] = [str(item) for item in tables["globs"]]
    return out


def validate(config: dict[str, Any]) -> None:
    """Reject a config that would silently change behaviour. Raises ValueError."""
    checks = config.get("checks", {})
    if checks and not isinstance(checks, dict):
        raise ValueError("config: 'checks' must be a mapping of check id to settings")
    unknown = sorted(set(checks) - set(CHECK_IDS))
    if unknown:
        raise ValueError(f"config: unknown check id(s): {', '.join(unknown)}")
    for check_id, settings in checks.items():
        if not isinstance(settings, dict):
            raise ValueError(f"config: checks.{check_id} must be a mapping")
        if "enabled" in settings and not isinstance(settings["enabled"], bool):
            raise ValueError(f"config: checks.{check_id}.enabled must be true or false")
    for key in ("exclude", "allowlist"):
        value = config.get(key, [])
        if isinstance(value, str):
            continue
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ValueError(f"config: '{key}' must be a list of strings or a file path")


def settings(config: dict[str, Any], check_id: str) -> dict[str, Any]:
    """Effective settings for one check: defaults, then the config's overrides."""
    merged = merge(DEFAULTS["checks"][check_id], config.get("checks", {}).get(check_id, {}))
    return merged


def enabled(config: dict[str, Any], check_id: str) -> bool:
    """Whether this check runs, taking `--only` / `--skip` flags into account."""
    only = config.get("_only") or []
    skip = config.get("_skip") or []
    if only and check_id not in only:
        return False
    if check_id in skip:
        return False
    return bool(settings(config, check_id).get("enabled", True))


def glob_match(rel: str, patterns: Iterable[str]) -> bool:
    """True if vault-relative POSIX `rel` matches any glob (case-insensitive).

    `**/` may stand for zero folders — `**/*.md` has to match a vault-root
    `a.md`, or a config written the obvious way silently checks nothing — and
    `folder/**` also matches `folder` itself.
    """
    target = rel.lower()
    for pattern in patterns:
        pat = str(pattern).lower().replace("\\", "/")
        candidates = [pat]
        if pat.startswith("**/"):
            candidates.append(pat[3:])
        if any(fnmatch.fnmatchcase(target, candidate) for candidate in candidates):
            return True
        if pat.endswith("/**") and target.startswith(pat[:-3]):
            return True
    return False


def as_list(value: Any) -> list:
    """Normalise a scalar-or-list config value to a list."""
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


def allowlist_entries(config: dict[str, Any]) -> list[tuple[str, str, int | None]]:
    """Parsed allowlist: `(check_id, page_glob, line or None)`.

    Accepted forms, one per line or list item: `A2`, `A2:目录.md`, and
    `A2:目录.md:12`. A blank or `#`-prefixed line is a comment.
    """
    out: list[tuple[str, str, int | None]] = []
    for raw in as_list(config.get("allowlist")):
        entry = str(raw).strip()
        if not entry or entry.startswith("#"):
            continue
        parts = entry.split(":")
        check_id = parts[0].strip().upper()
        if check_id not in CHECK_IDS:
            raise ValueError(f"config: allowlist entry '{entry}' does not start with a check id")
        page = parts[1].strip() if len(parts) > 1 else "*"
        line = None
        if len(parts) > 2 and parts[2].strip():
            if not parts[2].strip().isdigit():
                raise ValueError(f"config: allowlist entry '{entry}' has a non-numeric line")
            line = int(parts[2].strip())
        out.append((check_id, page, line))
    return out


def allowed(finding, entries: list[tuple[str, str, int | None]]) -> bool:
    """True if this finding is on the allowlist (reported as a count only)."""
    for check_id, page, line in entries:
        if check_id != finding.check:
            continue
        if page not in ("*", "") and not fnmatch.fnmatchcase(finding.page.lower(), page.lower()):
            continue
        if line is not None and finding.line != line:
            continue
        return True
    return False


def compile_patterns(patterns: dict[str, str]) -> dict[str, re.Pattern]:
    """Compile E28's name -> regex mapping, naming the bad pattern on failure."""
    out: dict[str, re.Pattern] = {}
    for name, pattern in patterns.items():
        try:
            out[name] = re.compile(str(pattern))
        except re.error as exc:
            raise ValueError(f"config: checks.E28.patterns.{name} is not a valid regex: {exc}") from exc
    return out