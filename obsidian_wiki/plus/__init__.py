"""`lint-plus` — the configurable checks obsidian-wiki-plus adds on top of upstream.

Everything in this package is new code: upstream files are untouched apart from
one subcommand entry in `obsidian_wiki/cli.py` and the package name in
`pyproject.toml`, so `git merge upstream/main` stays boring.

Why a separate package: upstream's `lint` answers "is this vault shaped like the
llm-wiki framework?" — fixed frontmatter keys, framework lifecycle values. A
vault that uses its own keys (`type`/`summary`) or that carries a per-line
source ledger (`逐条.csv`) plus page snapshots gets a wall of findings that say
nothing about its real problems. `lint-plus` reads one YAML config file and
checks what the config says, so the same binary serves a Chinese business-research
vault, an English PKM vault, or anything else.

Attribution (MIT, see `THIRD_PARTY.md`):
- Field mapping, ambiguous links, empty sections, stale index pages, and
  heading/block link resolution follow claude-obsidian's `wiki-lint` skill and
  `lint_engine.py` (https://github.com/AgriciDaniel/claude-obsidian).
- Co-citation / Adamic-Adar link suggestions follow the Graph Analysis plugin
  (https://github.com/SkepticMystic/graph-analysis).
"""

from __future__ import annotations

__all__ = ["__version__"]

#: Kept separate from the distribution version (which stays upstream's CalVer).
__version__ = "1.0.0"
