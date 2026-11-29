---
name: obsidian-wiki-plus
description: >
  Run and read this fork's configurable vault checks — lint-plus (30 checks driven by the vault's own YAML rules) and infer-schema (draft those rules from existing pages). Use before handing a vault or a batch of pages to a human, after writing pages, or when asked whether a vault is in shape. Read-only; it never writes the vault.
---

# obsidian-wiki-plus — the vault checked against your own rules

Upstream `obsidian-wiki lint` asks "is this vault shaped like the llm-wiki
framework?". `lint-plus` asks "does this vault follow the rules **we** wrote down?".
The difference matters the moment a vault renames its fields (`summary` instead of
`title`), keeps a per-line citation ledger, or has its own page types: upstream's
fixed schema reports hundreds of findings that say nothing about the real problems.

Two commands, both in the `obsidian-wiki` CLI:

| Command | What it does |
|---|---|
| `lint-plus` | runs the 30 checks the config enables, prints counts + details, exits 0/1/2 |
| `infer-schema` | reads the pages that exist and drafts a config (fields most pages carry, value sets that look closed, sections most pages have) |

**It never writes the vault.** A `--report` or `--out` path inside the vault is
refused on purpose. Keep it that way: a linter that edits what it measures is not a
measurement.

## When to run it

Run `lint-plus` when:

- you just wrote or rewrote pages, and before you tell a human the work is done;
- the vault's provenance question is "does every claim still have its source?";
- a page's frontmatter, sections or links were changed by more than one agent;
- the user asks whether the vault is in shape.

Skip it when the question is semantic ("do these two pages contradict each other?") —
no check reads meaning, that is still a human or an agent reading pages.

## Commands

```bash
obsidian-wiki lint-plus <vault>                       # all enabled checks, Chinese counts table
obsidian-wiki lint-plus <vault> --json --pretty       # same data, machine-readable
obsidian-wiki lint-plus <vault> --report D:\out\todo.md   # Markdown 待修清单, outside the vault
obsidian-wiki lint-plus <vault> --only B7,B8          # just these checks
obsidian-wiki lint-plus <vault> --skip E29            # everything but these
obsidian-wiki lint-plus <vault> --exclude '模板/**'    # repeatable
obsidian-wiki lint-plus <vault> --config my.yaml      # default: <vault>/.obsidian-wiki-plus.yaml
obsidian-wiki lint-plus <vault> --preset business-research.zh
obsidian-wiki lint-plus <vault> --check-urls          # turns E29 on (network)
obsidian-wiki lint-plus <vault> --today 2026-11-30    # reproducible date for C17/E27/E30
obsidian-wiki infer-schema <vault> --out D:\out\draft.yaml
```

Precedence, lowest first: built-in defaults → `--preset` → the config file → command
line flags. **Lists replace, they do not append.**

Exit codes: `0` nothing to fix, `1` findings, `2` the run itself failed (bad config,
missing vault, report path inside the vault). **D22 alone never makes it 1.**

## Reading the JSON

`--json` prints `Result.as_dict()`; `--pretty` only indents it. Fields, in the order
you should read them:

| Field | Meaning | How to use it |
|---|---|---|
| `checks_skipped` | checks that did not run (config off, `--only`/`--skip`, E29 without `--check-urls`) | **read this first.** `total: 0` with half the checks skipped is not a clean vault |
| `checks_run` | checks that did run | the denominator for "is it clean" |
| `pages` | pages the vault model saw | a sudden drop means a bad `exclude` glob |
| `total` | findings not on the allowlist | the number a human cares about |
| `counts` | `{check id: findings}` for every check that ran, 0 included | where to look: pick the ids with numbers |
| `allowed_counts` | findings an allowlist entry suppressed | accepted debt; mention it, do not silently drop it |
| `findings[]` | one object per problem | the work list |
| `vault`, `generated`, `seconds` | run metadata | quote `generated` when reporting |

Each `findings[]` object:

| Key | Meaning |
|---|---|
| `check` | the check id (`C14`) |
| `group` | 甲/乙/丙/丁/戊 |
| `title` | the check's Chinese title, same as the terminal table |
| `page` | vault-relative page path |
| `line` | 1-based line number, `0` when the finding is page-level |
| `target` | what the finding is about (a link target, a field name, a URL) |
| `message` | what is wrong |
| `snippet` | the offending text, as written |
| `fix` | the concrete change |

Triage order that matches how the groups are built: 乙 (provenance) first — a vault
whose citations are broken makes every other reading suspect — then 甲 (structure),
丙 (page-type rules), 丁 (graph) and 戊 (housekeeping).

## The 30 checks

Groups are upstream-gap (甲), source ledger (乙), per page type (丙), graph (丁),
community practice (戊). "Who fixes it" is the honest split: only a mechanical edit an
agent can make without new information counts as 自动可改; everything else needs the
owner's decision, because the fix either asserts a fact or chooses between sources.

| id | What it finds | Who fixes it |
|---|---|---|
| A1 | a required frontmatter field is missing, looked up under the vault's own name (`required` + `map`) | 必须交人 when the value is not already on the page; 自动 only when it can be copied verbatim from the page |
| A2 | `[[name]]` matches more than one page | 必须交人 — which page was meant is a judgement |
| A3 | a section with no content before the next sibling heading | 必须交人 — filling it is writing |
| A4 | the index page lists a page that is gone, or misses one that exists | 自动可改 — the index is generated from what exists |
| A5 | `[[page#heading]]` / `[[page#^block]]` whose anchor does not exist | 必须交人 — pick the real anchor, do not invent a heading |
| A6 | an `exclude` glob that matches no page (it silently does nothing) | 自动可改 |
| B7 | snapshot missing/unreadable; quote not verbatim in the snapshot; quote longer than `maxQuoteChars` (300); a number in the sentence the quote does not contain; a link that is not a URL; a quote taken from the first/last `headTailWindow` (200) characters | 必须交人 — re-cutting a quote means re-reading the source; never patch the quote to fit |
| B8 | a fact-bearing line (table body row, list item, paragraph) with no ledger row | 必须交人 — a new row asserts a source you have to actually have |
| B9 | a snapshot whose header lacks URL, fetch date or publish date (`.json`: `url` / `fetched_at` / `published_at`) | 必须交人 — the fetch date is a record, not a guess |
| B10 | a judgement word in ordinary prose with no `推断` marker (blockquotes and callouts are quoted material, not prose) | 自动可改 only as "mark it 推断"; rewriting the sentence is 必须交人 |
| B11 | a citation pointing at a local path (`D:\`, `C:\`, `/Users/`) instead of a page or URL | 必须交人 |
| B12 | a source-block line without URL, fetch date and level | 必须交人 |
| B13 | a sentence about money with no confidence label on the line or in its paragraph | 必须交人 — the label is a claim |
| C14 | a page of type X missing a required section | 必须交人 — writing the section is the work |
| C15 | a frontmatter value outside its closed set; a value that demands a section (e.g. `放弃` needs 放弃条件) | 必须交人 — pick the true value, then add what it demands |
| C16 | a relation field that is not `[[a link]]`, or points at a page that does not exist | 必须交人 when the target is unknown; 自动 when the link clearly names an existing page |
| C17 | a review date in the past (reported only, never changed) | 必须交人 — re-checking is a human act |
| D18 | fewer than `minOutbound` (2) outgoing links to existing pages | 必须交人 — which relation is real |
| D19 | a group of pages with no link to the main body | 必须交人 |
| D20 | two groups held together by a single link | 必须交人 |
| D21 | a name several pages link to, with no page behind it | 必须交人 — creating the page is writing |
| D22 | pairs with many shared neighbours that are not linked — **a suggestion** | 必须交人; it must never change an exit code, and never add a meaningless link to silence it |
| E23 | a fileClass / Metadata Menu rule file that cannot be read, or disagrees with the config's value sets | 必须交人 — which side is authoritative is a rule decision |
| E24 | type rules are empty on a vault that has pages | 自动可改 — run `infer-schema`, then have the owner read the draft |
| E25 | lookalike keys, one value spelled two ways, mixed date formats | 必须交人 — which spelling wins |
| E26 | a symmetric relation written on one side only | 必须交人 when the other side's wording is unknown |
| E27 | pages not touched for N days, most-cited first | 必须交人 — still true, or stale? |
| E28 | secret-shaped strings — page, line and kind only, never the value | 必须交人, always: a credential means rotation, not editing |
| E29 | dead external URLs (`--check-urls` only), cross-checked against the snapshots | 必须交人 when the URL is really dead; an unreachable host is *unknown*, leave it |
| E30 | no human verification date, or one past its re-check window | 必须交人 — recording a verification you did not do is a forged record |

Number handling worth knowing before you "fix" a B7 number finding: dates and
four-digit years are ignored, a number glued to an ASCII letter (`fc2`, `RevShare2`) is
an identifier rather than a figure, and `万`/`亿`/`M`/`K` suffixes are applied, so
`1.2万` matches `12000` in the quote.

## Rules you must not break

1. **Never write into the vault.** No `--report`/`--out` inside it, no editing pages to
   make a count go down. The CLI refuses the path; do not look for a way around it.
2. **Never fabricate a 出处/快照/摘句** to clear B7/B8/B9. If you do not have the
   source, the finding stands and the owner decides.
3. **Never switch a check off** (`enabled: false`), add an allowlist line, or lower a
   threshold to make a run look clean. Report the state; the owner chooses the rule.
4. **D22 is advice.** Report it as "可能该连" and never as an error or a failure count.
5. **`total: 0` is only good news with `checks_skipped` empty** (or every skipped id
   accounted for).
6. **Quote what the tool said.** When reporting, cite `check`, `page`, `line` and
   `generated` rather than paraphrasing the run.

## Reporting back

Put the Markdown report outside the vault (for example `<task dir>\_tmp\lint-plus.md`)
and summarise: pages, checks run/skipped, `total`, the checks with the largest counts,
and — for each of those — whether the finding is 自动可改 or 必须交人 by the table above.
Never present a `must_fix` finding as fixed until the re-run shows it gone.
