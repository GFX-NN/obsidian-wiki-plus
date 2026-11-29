"""`lint-plus` — the configurable checks obsidian-wiki-plus adds on top of upstream.

Everything in this package is new code. Upstream files this fork edits are
`obsidian_wiki/cli.py` (the subcommand entry), `pyproject.toml` (package name and
version source), `obsidian_wiki/__init__.py` (the version lookup asked
importlib.metadata for upstream's distribution name, so every git install printed
`0.0.0+dev`) and `obsidian_wiki/update_check.py` (it announced upstream's PyPI
release and told a plus install to run `pipx upgrade obsidian-wiki`). Each edit is
small and local, so `git merge upstream/main` still stays boring.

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
