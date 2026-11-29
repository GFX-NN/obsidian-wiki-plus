# obsidian-wiki-plus

**A configurable linter for a vault whose own rules your project decided.**
`obsidian-wiki-plus` is a community enhancement of
[obsidian-wiki](https://github.com/Ar9av/obsidian-wiki) (MIT). Upstream's `lint`
answers *"is this vault shaped like the llm-wiki framework?"* with a fixed schema.
`lint-plus` answers *"does this vault follow the rules **we** wrote down?"*, and
the rules live in one YAML file.

```bash
obsidian-wiki lint-plus ~/vaults/research
```

## Why a separate command

Upstream `lint` hardcodes `title`/`category`/`tags`/`sources`/`created`/`updated`
and the framework's lifecycle values. A vault that names its fields `type` and
`summary`, or that keeps a per-line citation ledger and page snapshots, gets a
page of "missing field" findings that say nothing about its real problems.

`lint-plus` keeps upstream's link and orphan checks where they still apply and
adds five groups of checks that a research vault actually needs:

| Group | What it is | Checks |
|---|---|---|
| 甲 A | Upstream gaps: field mapping, ambiguous links, empty sections, stale index, anchor resolution, exclude/allowlist | A1–A6 |
| 乙 B | Source ledger: every claim has a snapshot, a verbatim quote, and its numbers | B7–B13 |
| 丙 C | Per page type: required sections, closed vocabularies, relation links, due reviews | C14–C17 |
| 丁 D | Graph health: too few links, islands, bridges, missing pages, "should link" suggestions | D18–D22 |
| 戊 E | Community practice: fileClass/JSON Schema interop, schema inference, frontmatter drift, symmetric relations, stale pages, secrets, dead URLs, verification records | E23–E30 |

Every check can be switched off and every threshold changed in the config. There
is no check that cannot be configured away.

## Install

The wheel is **not on PyPI**: `pip install obsidian-wiki-plus` fails with
`ERROR: Could not find a version that satisfies the requirement obsidian-wiki-plus (from versions: none)`.
It is installed from git.

### Windows, step by step

0. Python 3.9+ (tick **Add python.exe to PATH** in the installer) and [Git for Windows](https://git-scm.com/download/win).
   Check both in a fresh PowerShell: `python --version` and `git --version` each print a version.
1. Give it its own environment, so nothing global is touched:

   ```powershell
   python -m venv "$env:USERPROFILE\obsidian-wiki-plus"
   ```

   Success looks like returning to the prompt with no red text.
2. Install it **into that environment**:

   ```powershell
   & "$env:USERPROFILE\obsidian-wiki-plus\Scripts\python.exe" -m pip install "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"
   ```

   Success looks like:

   ```
   Successfully built obsidian-wiki-plus
   Successfully installed obsidian-wiki-plus-2026.11.9
   ```
3. Verify:

   ```powershell
   & "$env:USERPROFILE\obsidian-wiki-plus\Scripts\obsidian-wiki.exe" --version
   ```

   Success looks like `obsidian-wiki 2026.11.9`. The version comes from
   `obsidian_wiki/_version.py`, not from git tags, so a git install reports the release
   it was built from instead of `0.0.0+dev`.

**uv instead of pip**, same result (`+ obsidian-wiki-plus==2026.11.9`):

```powershell
uv venv "$env:USERPROFILE\obsidian-wiki-plus"
uv pip install --python "$env:USERPROFILE\obsidian-wiki-plus\Scripts\python.exe" "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"
```

**From a checkout** (for working on the code): `git clone https://github.com/GFX-NN/obsidian-wiki-plus && cd obsidian-wiki-plus && uv venv && uv pip install -e .`.

The console script is still `obsidian-wiki` (same as upstream) — the new commands are
subcommands of it. The core wheel has **no runtime dependencies**: PyYAML is used when it
happens to be installed, otherwise a built-in loader reads the same config file.

```bash
obsidian-wiki lint-plus --help
obsidian-wiki infer-schema --help
```

## Updates

```powershell
& "$env:USERPROFILE\obsidian-wiki-plus\Scripts\python.exe" -m pip install -U "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"
```

At most once a day the CLI prints one line if `GFX-NN/obsidian-wiki-plus` has published a
newer release, and that line only ever suggests the command above. It used to ask PyPI
about upstream's `obsidian-wiki` and suggest `pipx upgrade obsidian-wiki`, which installs
*the original package over this one* — the plus build would silently disappear. A dev
build (`0.0.0+dev`, `0.1.dev449+g63750db`) gets no notice at all, because there is no
release to compare it against. `OBSIDIAN_WIKI_NO_UPDATE_CHECK=1` switches the check off.

## Quick start

1. Put a config at the vault root as `.obsidian-wiki-plus.yaml` (or pass `--config`).
2. Run `obsidian-wiki lint-plus <vault>`.
3. To get a file you can work through, add `--report todo.md` (**outside** the vault — a
   report path inside the vault is refused).

Want a starting config instead of a blank page?

```bash
obsidian-wiki infer-schema <vault> --out my-config.yaml
```

It reads the pages that already exist and proposes the fields most of each type
carries, the value sets that look closed, and the sections most pages have. It
only prints (or writes outside the vault); it never edits your pages.

## Reading the result

The terminal prints counts and then the details; nothing is summarised away.

```
obsidian-wiki-plus lint-plus  库：D:\my-vault
页数：3　跑：22 项　跳过：8 项　用时：0.02s

项  组  检查项                                  条数
----------------------------------------------------------
A1  甲  必须字段（字段名可映射）                0
...
C14 丙  按页面类型必须有的段落                  1
----------------------------------------------------------
合计：1 条

--- 明细（每项最多 10 条，全量用 --report 出 Markdown）---
C14 项目/示例项目.md:1  type: 项目 的页缺「风险表」这一段
```

* A count of `0` means "checked, nothing found". The `跳过` line names the checks that did not run at all (`--only`, `--skip`, `enabled: false`, or E29 without `--check-urls`).
* Every detail line names the file, the line number, what is wrong, and what to change.
* `--report <path>` writes the same thing as a Markdown table (page, line, check, the offending text, how to fix) for you to work through.

Which findings are work and which are advice:

| Group | In plain words | Treat as |
|---|---|---|
| 甲 A1–A6 | missing frontmatter, ambiguous links, empty sections, a stale index page, anchors that do not exist | **fix** |
| 乙 B7–B13 | every fact-bearing line has a ledger row, every row has a snapshot and a verbatim quote, the numbers in the sentence appear in the quote, judgement words are marked | **fix** — this is the provenance ledger |
| 丙 C14–C17 | the sections each page type must have, closed value sets, relation fields that are real links, review dates that have come due | **fix** |
| 丁 D18–D22 | graph health: too few outbound links, islands, single-link bridges, names that should be pages | **fix**, except D22 |
| 戊 E23–E30 | fileClass/JSON Schema agreement, frontmatter drift, one-sided relations, stale pages, secrets, dead URLs, verification records | **fix**; E29 stays off by default |

Two exceptions worth memorising:

* **D22 "should link" is a suggestion, not an error.** It never makes the exit code non-zero.
* **E29 (dead external URLs) is off by default** because it needs the network; a timeout is reported as *unknown*, never as a dead link.

For a program, add `--json` (`--pretty` to indent). The fields that matter: `total`, `counts` (per check), `allowed_counts`, `findings[]` with `check` / `group` / `title` / `page` / `line` / `target` / `message` / `snippet` / `fix`, plus `checks_run` and `checks_skipped`.

## Config

```yaml
version: 1

# Vault-relative globs to skip everywhere (templates, archives).
exclude: ["模板/**", "归档/**"]

# Known, accepted findings. Counted but not listed. `A2`, `A2:目录.md`, `A2:目录.md:12`.
allowlist: ".obsidian-wiki-plus-allowlist.txt"

checks:
  A1:                      # required frontmatter, under your own field names
    required: [type, summary]
    map: {title: summary, category: type}

  A4:                      # the index page must list exactly what exists
    pages: [目录.md]
    scope: ["平台/**", "项目/**"]

  B10:                     # judgement words in plain prose
    words: [最, 适合, 关键, 建议, 推荐, 应该, 最好]
    marker: 推断

  C14:                     # per-type required sections
    typeField: type
    sections:
      平台: [结算, 注册要求, 门槛分级, 社区评价]
  C15:                     # per-type closed vocabularies
    enums:
      状态: [在拆, 在验证, 在做, 放弃]
    conditionals:
      放弃: {sections: [放弃条件]}

  C16:                     # relation fields must be links that resolve
    fields: [项目, 流量, 同类, 带动, 依赖]

  D18: {minOutbound: 2}    # graph thresholds
  E27: {days: 365, field: updated}

tables:                    # the source ledger (乙组 needs this)
  globs: ["逐条.csv"]
  roots: ["../原页快照"]    # where snapshot paths may be relative to
  columns:                 # rename to match your ledger's header
    page: 页名
    line: 行号
    content: 写的内容
    link: 链接
    fetchedAt: 抓取日期
    snapshot: 快照文件
    quote: 原文摘句
```

Merge order, lowest first: built-in defaults → `--preset` → the config file →
command-line flags. Lists replace, they do not append.

## The checks

### 甲 A — what upstream's lint misses

| id | Flags | Config |
|---|---|---|
| A1 | A required frontmatter field is missing, looked up under your vault's own name (`required` + `map`) | `required`, `map` |
| A2 | `[[name]]` matches more than one page (same file name in two folders) | — |
| A3 | A section with no content before the next sibling heading | — |
| A4 | An index page lists a page that is gone, or misses a page that exists | `pages`, `scope` |
| A5 | `[[page#heading]]` / `[[page#^block]]` whose anchor does not exist | — |
| A6 | An `exclude` glob that matches no page (so it silently does nothing) | `exclude` |

### 乙 B — the source ledger (the reason this fork exists)

A ledger row is one claim: *page, line, the sentence, the source URL, the fetch
date, the snapshot file, and the quote from that snapshot*. B7 checks the row
itself; B8 checks the other direction — every fact-bearing line in the pages must
have a row.

| id | Flags | Config |
|---|---|---|
| B7 | Snapshot missing/unreadable; quote not found verbatim in the snapshot (split on ` … `); a segment longer than `maxQuoteChars`; a number in the sentence that the quote does not contain; a link that is not a URL; a quote that sits in the first/last `headTailWindow` characters (navigation) | `tables.*`, `maxQuoteChars` (300), `headTailWindow` (200), `separator` |
| B8 | A line that states something (table body row, list item, paragraph) with no ledger row for it — matched by page name + line number, or by the whole sentence | `skipSections` (`出处`), `skipPages`, `excludePrefixes` |
| B9 | A snapshot whose header lacks URL, fetch date or publish date (`.json`: `url` / `fetched_at` / `published_at`) | `globs` |
| B10 | A judgement word in ordinary prose with no `推断` marker (blockquotes and callouts are quoted material, not prose) | `words`, `marker` |
| B11 | A citation that points at a local path (`D:\`, `C:\`, `/Users/`) instead of a page | `patterns` |
| B12 | A source-block line without URL, fetch date and level | `heading`, `levels` |
| B13 | A sentence about money with no confidence label on the line or in its paragraph | `keywords`, `labels` |

Number handling worth knowing: dates and four-digit years are ignored, a number
glued to an ASCII letter (`fc2`, `RevShare2`) is treated as an identifier rather
than a figure, and `万`/`亿`/`M`/`K` suffixes are applied so `1.2万` matches
`12000` in the quote.

### 丙 C — per page type

| id | Flags | Config |
|---|---|---|
| C14 | A page of type X is missing a required section | `typeField`, `sections` |
| C15 | A frontmatter value outside its closed set; a value that demands a section (e.g. `放弃` needs 放弃条件) | `enums`, `conditionals` |
| C16 | A relation field that is not `[[a link]]`, or points at a page that does not exist | `fields` |
| C17 | A review date in the past (reported only, never changed) | `fields` |

### 丁 D — graph

| id | Flags | Config |
|---|---|---|
| D18 | Fewer than N outgoing links to existing pages | `minOutbound` (2) |
| D19 | A group of pages with no link at all to the main body | `minSize` (2) |
| D20 | Two groups held together by a single link | `minSide` (2) |
| D21 | A name several pages link to, with no page behind it | `minMentions` (3) |
| D22 | Pairs with many shared neighbours that are not linked — **a suggestion, and it never makes the exit code non-zero** | `top` (10) |

D22 scores with co-citation counts and Adamic-Adar weights, following the
[Graph Analysis](https://github.com/SkepticMystic/graph-analysis) plugin.

### 戊 E — community practice

| id | Flags | Follows |
|---|---|---|
| E23 | A fileClass / Metadata Menu rule file that cannot be read, or disagrees with the config's value sets | [fileclass](https://github.com/mdelobelle/fileclass) |
| E24 | Type rules are empty on a vault that has pages (run `infer-schema`) | [mdvs](https://github.com/edochi/mdvs) |
| E25 | Lookalike keys, one value spelled two ways, mixed date formats | vault-health-report |
| E26 | A symmetric relation written on one side only | — |
| E27 | Pages not touched for N days, most-cited first | [patina](https://github.com/search?q=obsidian+patina) |
| E28 | Secret-shaped strings — **page, line and kind only, never the value** | noteshield |
| E29 | Dead external URLs (`--check-urls` only), cross-checked against your snapshots | [lychee](https://github.com/lycheeverse/lychee) |
| E30 | No human verification date, or one past its re-check window | [market-map-builder](https://github.com/DanielIbraev/market-map-builder) |

## Base presets

`presets/` ships a starting rule set for business research, in English and in
Chinese:

```bash
obsidian-wiki lint-plus <vault> --preset business-research        # English page names
obsidian-wiki lint-plus <vault> --preset business-research.zh     # 中文页名
```

Both encode the same requirements (project pages: one-liner, business-model nine
blocks, revenue formula, the most dangerous assumption as a falsifiable sentence,
success criteria, minimum experiment, abandon criteria, risk table; platform
pages: settlement, signup requirements, bar to entry, community verdict;
competitor pages: who runs it, site network, traffic, how it makes money,
technology, risks, sources) and each file says at its top which project each
requirement was taken from. Your own config overrides a preset — the preset is
the floor, not the ceiling.

## Rule interchange

```bash
obsidian-wiki lint-plus <vault> --fileclass _fileclass/book.md   # read fileClass rules
obsidian-wiki lint-plus <vault> --schema-import rules.json       # seed enums/required from JSON Schema
obsidian-wiki lint-plus <vault> --schema-export out/schema.json  # write the effective rules as JSON Schema 2020-12
```

`--schema-export` writes and exits 0 without running the checks, so it is safe in
a `pre-commit` hook that regenerates the schema.

## Output

* **Terminal**: a Chinese table of counts per check, then up to `--detail-limit`
  detail lines per check.
* `--json`: the same data as machine-readable JSON (`--pretty` to indent).
* `--report <path>`: a Markdown 待修清单 — page, line, which check, the offending
  text, and what to change.

Exit codes: **0** nothing to fix, **1** findings, **2** the run failed (bad
config, missing vault, report path inside the vault). D22 suggestions never make
it 1.

`lint-plus` never writes inside the vault. It refuses a `--report` or
`--schema-export` path that resolves inside the vault, because a linter that
mutates the thing it measures cannot be trusted as a measurement.

## Examples

[`examples/plus/`](examples/plus/) is a three-page vault with a config, a ledger
and a snapshot, and one deliberately missing section:

```bash
obsidian-wiki lint-plus examples/plus/vault --report /tmp/todo.md
```

## Common errors

The messages below are the real ones; each line says what to do.

**`ERROR: Could not find a version that satisfies the requirement obsidian-wiki-plus (from versions: none)`** — you asked PyPI for a package that was never published there. Install from git: `pip install "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"`.

**`obsidian-wiki 2026.11.9 is installed but setup has never been run.`** — a fresh install says this once, because upstream's `setup` has not run. `lint-plus` does not need `setup`; ignore it.

**`error: config: unknown check id(s): B14`** — a rule names a check that does not exist. The ids are exactly A1–A6, B7–B13, C14–C17, D18–D22, E23–E30.

**`error: config: allowlist entry 'X' does not start with a check id`** — an allowlist line must be `A2`, `A2:目录.md` or `A2:目录.md:12`.

**`error: 拒绝写：--report 指向库里面`** — the report path resolved inside the vault. Point it outside.

**`error: config not found: …`** — `--config` names a file that is not there; either fix the path or drop the flag and put `.obsidian-wiki-plus.yaml` at the vault root.

**`逐条表缺列：原文摘句`** — the ledger's header does not carry the column the rules expect. Rename the mapping under `tables.columns`.

**`快照文件不存在：…`** — a snapshot path is not found relative to the vault root or `tables.roots`.

**`原文没有这段：摘句在快照正文里找不到`** — the quote must be one unbroken run of the snapshot, character for character (whitespace is the only thing normalised). A typo you fixed in the quote is reported on purpose.

**B10 reports judgement words everywhere** — mark those lines `推断`, delete the words from `checks.B10.words`, or switch B10 off with `enabled: false`.

**B8 reports lines that need no source** — add nav/index pages to `checks.B8.skipPages`, line prefixes to `checks.B8.excludePrefixes`, section titles to `checks.B8.skipSections`.

**No findings at all, did it run?** — read the header line `跑：N 项　跳过：M 项`; `--only` and `enabled: false` shrink the run. Add one deliberate mistake and re-run to prove the check is alive.

**Chinese output is mojibake** — run `chcp 65001` first, or turn on Windows' "Beta: Use Unicode UTF-8 for worldwide language support". The files are read and written as UTF-8.

## Known limits

* **The ledger's quote check is literal.** Whitespace is normalised, nothing
  else: a quote that fixes a typo in the source is reported as "not in the
  snapshot", which is the point.
* **B8 guesses what a "fact-bearing line" is.** Headings, blank lines, code
  fences, callout headers and the source block are excluded; a list of pure links
  on a navigation page is not, which is what `skipPages` is for.
* **A3 is a structural rule.** A heading followed by nothing until the next
  sibling heading is reported even when a subsection below it has content.
* **E29 needs the network** and is off by default. A timeout or DNS failure is
  reported as *unknown*, never as a dead link, so being offline cannot fail your
  lint run.
* **E25's date-format check compares formats, not semantics.** `2026-11-01` and
  `2026/11/01` are the same day; the check only says the vault should pick one.
* **Graph checks are O(n²)-ish for D22** and skip themselves above 3000 pages.
* Nothing here does semantic analysis. Two pages that contradict each other are
  not detected — that is still a human (or an agent) reading the pages.
* **`server.json`'s PyPI entry names this fork's distribution.** The registry test
  (`tests/test_deploy_templates.py::test_registry_packages_point_at_what_we_publish`)
  requires the manifest to name what `pyproject.toml` builds, so the PyPI entry is
  `obsidian-wiki-plus`. The server name and the container image stay upstream's
  (`io.github.Ar9av/obsidian-wiki`, `ghcr.io/ar9av/obsidian-wiki`): those are registry
  identities you claim by publishing, not by editing a file. Until the fork is on
  PyPI, `uvx obsidian-wiki-plus` does not resolve — install from git
  (`pip install "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"`).

## Credits and licence

MIT, same as upstream: see [LICENSE](LICENSE). This fork edits four upstream files,
each in one small place, so `git merge upstream/main` stays boring:
`obsidian_wiki/cli.py` (the `lint-plus`/`infer-schema` registration block),
`pyproject.toml` (package name, version source), `obsidian_wiki/__init__.py` (the
metadata lookup asked for upstream's distribution name, which made every git install
print `0.0.0+dev`) and `obsidian_wiki/update_check.py` (it announced upstream's PyPI
release and told a plus install to run `pipx upgrade obsidian-wiki`). Everything else
is new code under `obsidian_wiki/plus/`. Ideas adapted from other MIT projects are named in
[THIRD_PARTY.md](THIRD_PARTY.md) and at the top of each check module.

Thanks to Ar9av for obsidian-wiki, and to the projects listed above for showing
what a vault check is worth doing.