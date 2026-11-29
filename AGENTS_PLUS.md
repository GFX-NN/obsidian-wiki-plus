# obsidian-wiki-plus — agent context for the fork

This repository is [obsidian-wiki](https://github.com/Ar9av/obsidian-wiki) (MIT) plus a
configurable linter. Read this file before running anything here; `AGENTS.md` is upstream's
agent context and still describes the framework's skills — this file is the delta.

- **What the fork adds.** `obsidian-wiki lint-plus` and `obsidian-wiki infer-schema`, in
  `obsidian_wiki/plus/`. Rules live in one YAML file (`<vault>/.obsidian-wiki-plus.yaml`,
  or `--config`), so a vault that renames its frontmatter, keeps a per-line citation
  ledger, and has its own page types can be checked against *its* rules instead of
  upstream's fixed schema.
- **It never writes the vault.** `--report` and `--out` are refused inside the vault; the
  checks only read. Keep that invariant — a linter that edits what it measures cannot be
  trusted as a measurement.
- **The full operating manual is the skill:** `skills/obsidian-wiki-plus/SKILL.md`. It
  carries the 30-check table with "who fixes it", the exact `--json` field list, and the
  rules an agent must not break. Read it before running a lint you intend to act on.
- **Human-facing docs:** `README_PLUS_zh.md` (Chinese, step-by-step for a non-programmer)
  and `README_PLUS.md` (English reference).

## Run it

```bash
obsidian-wiki lint-plus <vault>                        # counts table + details
obsidian-wiki lint-plus <vault> --json --pretty        # machine-readable
obsidian-wiki lint-plus <vault> --report D:\out\todo.md  # Markdown 待修清单, outside the vault
obsidian-wiki lint-plus <vault> --only B7,B8 --today 2026-11-30
obsidian-wiki infer-schema <vault> --out D:\out\draft.yaml
```

Precedence: built-in defaults → `--preset` → config file → command-line flags. Lists
replace, they do not append. Exit codes: `0` nothing to fix, `1` findings, `2` the run
failed. **D22 ("可能该连") alone never makes it 1** — it is a suggestion.

## Read the result before you act

1. `checks_skipped` first. `total: 0` with checks switched off is not a clean vault.
2. `total`, then `counts` — act on the ids with numbers, in group order 乙 → 甲 → 丙 → 丁 → 戊
   (provenance before structure: broken citations make every other reading suspect).
3. `findings[]` gives `check` / `page` / `line` / `target` / `message` / `snippet` / `fix`.
   Use them verbatim when reporting; do not paraphrase a run.
4. `allowed_counts` is accepted debt — say so instead of dropping it silently.

## What you may and may not fix

- **自动可改** (mechanical, no new information needed): A4 (regenerate the index from what
  exists), A6 (an `exclude` glob that matches nothing), E24 (run `infer-schema` to get a
  draft), B10 only as "mark the line 推断".
- **必须交人** (everything else): a fix that asserts a fact or picks between sources —
  出处/快照/摘句 (B7–B9), missing ledger rows (B8), money labels (B13), required sections
  (C14), review dates (C17), graph relations and "should link" (D18–D22), secrets (E28),
  verification records (E30). Report them; the owner decides.
- Never switch a check off, add an allowlist entry, or lower a threshold to make a run look
  clean. That is the owner's rule, not the agent's.

## Working on the code

- Tests: `uv run pytest tests/ -q` (or `pytest tests/` with the project installed). The
  plus suite alone: `pytest tests/plus -q`.
- New checks go in `obsidian_wiki/plus/checks_*.py`, must be listed in that module's
  `CHECKS` tuple, and must keep `tests/plus` green; `registry.py` asserts the registry and
  `config.CHECK_IDS` agree.
- The version is written in `obsidian_wiki/_version.py` (read by
  `[tool.hatch.version] path`) and pinned to the newest tag by `tests/test_version.py`:
  a release bumps both.
- `skills/` is force-included into the wheel and mirrored by committed symlinks in
  `.agents/`, `.claude/`, `.cursor/`, `.kiro/`, `.pi/`, `.windsurf/` — a new skill needs
  those entries or `tests/test_skill_mirrors.py` fails.
