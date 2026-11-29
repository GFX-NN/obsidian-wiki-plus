# examples/plus — the smallest vault that shows every group working

Three pages, one config, one ledger, one snapshot, and **one deliberately missing
section** so the run has something to report.

```bash
# from the repository root
obsidian-wiki lint-plus examples/plus/vault --report /tmp/example-todo.md
```

Expected: `合计：1 条` — `C14` says the project page has no 风险表 section.

Fixing it takes two edits, because a table body row is a claim: the moment you
write it, `B8` wants a ledger row for it. Add

```markdown
## 风险表

| 风险 | 影响 |
|---|---|
| 模板被抄 | 收入下降 |
```

to `vault/项目/示例项目.md`, and add this row to `vault/逐条.csv`:

```csv
示例项目,16,模板被抄会让收入下降。,https://example.com/demo,2026-11-29,原页快照/example.com/demo.json,A report template shop for indie developers.
```

`16` is the line this row lands on in the shipped page, in the same numbering
the existing rows use. Re-run: `合计：0 条`, exit 0. Add only the section and
skip the ledger row, and `B8` names line 16 — that pair is the whole point.

What is here:

| Path | What it is |
|---|---|
| `vault/` | the mini vault: a 目录 page, one 平台 page, one 项目 page |
| `vault/.obsidian-wiki-plus.yaml` | the config, commented line by line; graph checks and date checks are off because three pages cannot exercise them |
| `vault/逐条.csv` | the source ledger: one row per fact-bearing line of the pages |
| `vault/原页快照/example.com/demo.json` | the snapshot those rows quote from (invented content) |
| `vault/关联页面.base` | an attachment, not a page: `[[关联页面.base]]` links to a real file, so A4 does not call it missing |
| `vault/模板/知识库页面模板.md` | a page the config excludes: it is skipped, not absent, so linking it is not a dead link |

The ledger's line numbers point at real lines in the pages, so editing a page
means editing the ledger — which is exactly what B8 catches when you forget.