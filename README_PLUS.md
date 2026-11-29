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

```bash
pip install obsidian-wiki-plus            # or: uv pip install obsidian-wiki-plus
# from a checkout:
git clone https://github.com/<you>/obsidian-wiki-plus && cd obsidian-wiki-plus
uv venv && uv pip install -e .
```

The console script is still `obsidian-wiki` (same as upstream) — the new commands
are subcommands of it. The core wheel has **no runtime dependencies**: PyYAML is
used when it happens to be installed, otherwise a built-in loader reads the same
config file.

```bash
obsidian-wiki lint-plus --help
obsidian-wiki infer-schema --help
```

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
* **`server.json` (the MCP registry manifest) still names upstream's PyPI package.**
  A fork that renames its distribution cannot satisfy
  `tests/test_deploy_templates.py::test_registry_packages_point_at_what_we_publish`
  without editing that manifest. This fork leaves it alone on purpose: the
  manifest carries upstream's registry name (`io.github.Ar9av/obsidian-wiki`) and
  image, so pointing its PyPI entry at an unpublished `obsidian-wiki-plus` would be
  a false claim in a deployment manifest. Whoever publishes this fork changes it
  in the same commit that publishes, and that one test goes green.

## Credits and licence

MIT, same as upstream: see [LICENSE](LICENSE). This fork keeps upstream's code
untouched apart from `obsidian_wiki/cli.py` (one registration block) and
`pyproject.toml` (name and description), so `git merge upstream/main` stays
boring. Ideas adapted from other MIT projects are named in
[THIRD_PARTY.md](THIRD_PARTY.md) and at the top of each check module.

Thanks to Ar9av for obsidian-wiki, and to the projects listed above for showing
what a vault check is worth doing.