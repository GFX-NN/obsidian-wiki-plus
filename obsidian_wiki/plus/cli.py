"""The `lint-plus` and `infer-schema` subcommands.

Upstream's `cli.py` gets two lines: import `register_plus_commands` and call it
with the subparser collection. Everything else — flags, defaults, output,
exit codes — lives here, so merging a new upstream release touches one place.

Exit codes, as documented in README_PLUS.md: 0 = nothing to fix, 1 = findings,
2 = the run itself failed. D22's link suggestions never make the exit code
non-zero, because the config calls them suggestions and not errors.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus import infer, render, schema_io
from obsidian_wiki.plus.registry import run

#: ``--report`` inside the vault is refused: a lint run never writes to the vault.
_REPORT_REFUSED = "拒绝写：--report 指向库里面（{path}）。报告要写到库外面。"


def register_plus_commands(subparsers: Any) -> None:
    """Add `lint-plus` and `infer-schema` to an existing argparse subparser set."""
    lint = subparsers.add_parser(
        "lint-plus",
        help="configurable lint: field mapping, source-ledger checks, per-type rules, graph",
        description=(
            "Run the obsidian-wiki-plus checks described by a YAML config "
            "(.obsidian-wiki-plus.yaml at the vault root, or --config). "
            "Read-only: it never writes into the vault."
        ),
        epilog="""
examples:
  obsidian-wiki lint-plus D:\\vault
  obsidian-wiki lint-plus --config .obsidian-wiki-plus.yaml --report out/todo.md
  obsidian-wiki lint-plus --preset business-research.zh --exclude '模板/**' --exclude '归档/**'
  obsidian-wiki lint-plus --json --only B7,B8
  obsidian-wiki lint-plus infer-schema --out my-config.yaml""",
    )
    lint.add_argument("vault", nargs="?", help="vault path (default: $OBSIDIAN_VAULT_PATH)")
    lint.add_argument("--config", help="config file (default: <vault>/.obsidian-wiki-plus.yaml)")
    lint.add_argument("--preset", help="preset name or path, merged under the config (see presets/)")
    lint.add_argument("--exclude", action="append", metavar="GLOB", help="skip pages matching this glob (repeatable)")
    lint.add_argument("--only", help="comma-separated check ids to run (default: all enabled)")
    lint.add_argument("--skip", help="comma-separated check ids to skip")
    lint.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    lint.add_argument("--pretty", action="store_true", help="pretty-print JSON")
    lint.add_argument("--report", metavar="PATH", help="also write a Markdown 待修清单 to PATH (outside the vault)")
    lint.add_argument("--detail-limit", type=int, default=10, help="detail lines per check on the terminal (default 10)")
    lint.add_argument("--check-urls", action="store_true", help="turn on E29: probe cited URLs over the network")
    lint.add_argument("--today", help="pretend today is YYYY-MM-DD (for reproducible runs)")
    lint.add_argument("--fileclass", action="append", metavar="PATH", help="fileClass/Metadata Menu rule file for E23 (repeatable)")
    lint.add_argument("--schema-import", metavar="PATH", help="seed C15 enums / A1 required from a JSON Schema")
    lint.add_argument("--schema-export", metavar="PATH", help="write this run's field rules as JSON Schema, then exit 0")
    lint.set_defaults(func=cmd_lint_plus)

    infer_parser = subparsers.add_parser(
        "infer-schema",
        help="draft a first config from the pages that already exist (prints, never writes the vault)",
        description="Read the vault, work out what most pages of each type already do, print a starter config.",
    )
    infer_parser.add_argument("vault", nargs="?", help="vault path (default: $OBSIDIAN_VAULT_PATH)")
    infer_parser.add_argument("--type-field", default="type", help="frontmatter field holding the page type (default: type)")
    infer_parser.add_argument("--exclude", action="append", metavar="GLOB", help="skip pages matching this glob (repeatable)")
    infer_parser.add_argument("--out", metavar="PATH", help="write the config here (outside the vault)")
    infer_parser.add_argument("--json", action="store_true", help="emit JSON instead of YAML")
    infer_parser.set_defaults(func=cmd_infer_schema)


# ── lint-plus ──────────────────────────────────────────────────────────────


def cmd_lint_plus(args: argparse.Namespace) -> int:
    """Run the checks, print the table, write the report. Returns the exit code."""
    try:
        vault = resolve_vault(args.vault)
        config, config_dir = build_config(args, vault)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.schema_export:
        target = Path(args.schema_export)
        guard_path(vault, target, "schema-export")
        try:
            payload = schema_io.export_json_schema(config, title=f"obsidian-wiki-plus rules: {vault.name}")
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"schema exported: {target}")
        return 0
    today = _today(args.today)
    if today is None:
        print(f"error: --today must be YYYY-MM-DD, got {args.today!r}", file=sys.stderr)
        return 2
    try:
        result = run(vault, config, today=today, config_dir=config_dir)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.report:
        target = Path(args.report)
        guard = guard_path(vault, target, "--report")
        if guard:
            print(f"error: {guard}", file=sys.stderr)
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render.markdown(result), encoding="utf-8")
    if args.json:
        print(json.dumps(render.json_payload(result), ensure_ascii=False, indent=2 if args.pretty else None))
    else:
        print(render.terminal(result, detail_limit=args.detail_limit))
        if args.report:
            print(f"\n待修清单已写入：{args.report}")
    return 1 if any(item.check != "D22" for item in result.findings) else 0


def build_config(args: argparse.Namespace, vault: Path) -> tuple[dict[str, Any], Path]:
    """Defaults < preset < config file < command-line flags."""
    config: dict[str, Any] = plus_config.default_config()
    config_dir = vault
    if getattr(args, "preset", None):
        preset_path = resolve_preset(args.preset)
        config = plus_config.merge(config, plus_config.load_file(preset_path))
    config_path = Path(args.config) if getattr(args, "config", None) else plus_config.find_config(vault)
    if config_path is not None:
        if not config_path.is_file():
            raise ValueError(f"config not found: {config_path}")
        config = plus_config.merge(config, plus_config.load_file(config_path))
        config_dir = config_path.parent
        config = plus_config.absolutise(config_dir, config)
    plus_config.validate(config)
    if getattr(args, "exclude", None):
        config["exclude"] = list(plus_config.as_list(config.get("exclude"))) + list(args.exclude)
    only = _split(args.only)
    skip = _split(args.skip)
    if only:
        unknown = [item for item in only if item not in plus_config.CHECK_IDS]
        if unknown:
            raise ValueError(f"--only has unknown check id(s): {', '.join(unknown)}")
        config["_only"] = only
    if skip:
        config["_skip"] = skip
    if getattr(args, "check_urls", False):
        config = plus_config.merge(config, {"checks": {"E29": {"enabled": True}}})
    fileclass = list(plus_config.as_list(getattr(args, "fileclass", None)))
    if fileclass:
        resolved = [str(Path(item) if Path(item).is_absolute() else config_dir / item) for item in fileclass]
        config = plus_config.merge(config, {"checks": {"E23": {"fileclass": resolved}}})
    if getattr(args, "schema_import", None):
        imported = schema_io.import_json_schema(Path(args.schema_import))
        config = plus_config.merge(config, imported)
    return config, config_dir


def resolve_vault(raw: str | None) -> Path:
    """The vault to lint: the argument, else $OBSIDIAN_VAULT_PATH."""
    candidate = raw or os.environ.get("OBSIDIAN_VAULT_PATH", "")
    if not candidate:
        raise ValueError("no vault given: pass a path or set OBSIDIAN_VAULT_PATH")
    path = Path(candidate).expanduser()
    if not path.is_dir():
        raise ValueError(f"vault is not a directory: {path}")
    return path.resolve()


def resolve_preset(name: str) -> Path:
    """A preset by path or by name, looked for in the repo's presets/ folder."""
    direct = Path(name)
    if direct.is_file():
        return direct
    for stem in (name, f"{name}.yaml", f"{name}.yml"):
        for folder in _preset_folders():
            candidate = folder / stem
            if candidate.is_file():
                return candidate
    raise ValueError(f"preset not found: {name}（找过 {', '.join(str(item) for item in _preset_folders())}）")


def _preset_folders() -> list[Path]:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "presets",  # repo checkout: obsidian_wiki/plus/cli.py -> repo/presets
        here.parents[1] / "_data" / "presets",
        Path.cwd() / "presets",
    ]
    return [folder for folder in candidates if folder.is_dir()]


def guard_path(vault: Path, target: Path, flag: str) -> str | None:
    """Refuse a write target inside the vault. Returns the error message, or None."""
    try:
        resolved = target.resolve()
    except OSError:
        resolved = target
    try:
        resolved.relative_to(vault)
    except ValueError:
        return None
    return _REPORT_REFUSED.format(path=resolved)


def _split(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip().upper() for item in raw.split(",") if item.strip()]


def _today(raw: str | None) -> dt.date | None:
    if not raw:
        return dt.date.today()
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        return None


# ── infer-schema ───────────────────────────────────────────────────────────


def cmd_infer_schema(args: argparse.Namespace) -> int:
    """Print (or write outside the vault) a starter config inferred from the pages."""
    try:
        vault_root = resolve_vault(args.vault)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    from obsidian_wiki.plus.model import Vault

    vault = Vault(vault_root, exclude=args.exclude or [])
    if not vault.pages:
        print(f"error: no pages found under {vault_root}", file=sys.stderr)
        return 2
    config = infer.infer_config(vault, type_field=args.type_field)
    text = json.dumps(config, ensure_ascii=False, indent=2) if args.json else infer.dump_yaml(config)
    if args.out:
        target = Path(args.out)
        guard = guard_path(vault_root, target, "--out")
        if guard:
            print(f"error: {guard}", file=sys.stderr)
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"config written: {target}")
        return 0
    print(text, end="" if text.endswith("\n") else "\n")
    return 0