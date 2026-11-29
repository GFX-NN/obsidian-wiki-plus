"""The check registry and the one run loop every entry point uses.

`cli.py` (the `lint-plus` subcommand), the tests and `infer-schema` all come
through `run()`, so "what lint-plus reports" is defined in exactly one place:
each enabled check in id order, then the allowlist filter, then the counts.
"""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from obsidian_wiki.plus import checks_extra, checks_graph, checks_meta, checks_provenance, checks_structure
from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus.context import CheckContext
from obsidian_wiki.plus.model import Finding, Vault

#: (check id, group name, title, function) in reporting order.
ALL_CHECKS: list[tuple[str, str, str, Callable[[CheckContext], list[Finding]]]] = [
    *checks_meta.CHECKS,
    *checks_provenance.CHECKS,
    *checks_structure.CHECKS,
    *checks_graph.CHECKS,
    *checks_extra.CHECKS,
]

TITLES: dict[str, tuple[str, str]] = {check_id: (group, title) for check_id, group, title, _ in ALL_CHECKS}

assert tuple(check_id for check_id, *_ in ALL_CHECKS) == plus_config.CHECK_IDS, "registry and config disagree on check ids"


@dataclass
class Result:
    """What one run produced."""

    vault: str
    generated: str
    findings: list[Finding] = field(default_factory=list)
    allowed: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    checks_run: list[str] = field(default_factory=list)
    checks_skipped: list[str] = field(default_factory=list)
    pages: int = 0
    seconds: float = 0.0

    def count_of(self, check_id: str) -> int:
        return self.counts.get(check_id, 0)

    def as_dict(self) -> dict[str, Any]:
        return {
            "vault": self.vault,
            "generated": self.generated,
            "pages": self.pages,
            "seconds": round(self.seconds, 3),
            "checks_run": self.checks_run,
            "checks_skipped": self.checks_skipped,
            "counts": {check_id: self.counts.get(check_id, 0) for check_id in plus_config.CHECK_IDS},
            "allowed_counts": _count_by_check(self.allowed),
            "total": len(self.findings),
            "findings": [item.as_dict() for item in self.findings],
        }


def run(
    vault_root: Path,
    config: dict[str, Any],
    *,
    today: dt.date | None = None,
    config_dir: Path | None = None,
) -> Result:
    """Build the vault, run every enabled check, drop allowlisted findings."""
    started = time.monotonic()
    vault = Vault(vault_root, exclude=plus_config.as_list(config.get("exclude")))
    ctx = CheckContext(vault, config, today=today, config_dir=config_dir)
    allowlist = plus_config.allowlist_entries(config)
    result = Result(
        vault=str(vault_root),
        generated=dt.datetime.now().replace(microsecond=0).isoformat(sep=" "),
        pages=len(vault.pages),
    )
    for check_id, _, _, function in ALL_CHECKS:
        if not ctx.enabled(check_id):
            result.checks_skipped.append(check_id)
            continue
        result.checks_run.append(check_id)
        for finding in function(ctx):
            if plus_config.allowed(finding, allowlist):
                result.allowed.append(finding)
                continue
            result.findings.append(finding)
            result.counts[check_id] = result.counts.get(check_id, 0) + 1
    # An enabled check with no findings still reports 0 explicitly.
    for check_id in result.checks_run:
        result.counts.setdefault(check_id, 0)
    result.seconds = time.monotonic() - started
    return result


def _count_by_check(findings: list[Finding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.check] = counts.get(finding.check, 0) + 1
    return counts