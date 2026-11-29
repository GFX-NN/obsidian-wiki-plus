# examples/plus — the smallest vault that shows every group working

Three pages, one config, one ledger, one snapshot, and **one deliberately missing
section** so the run has something to report.

```bash
# from the repository root
obsidian-wiki lint-plus examples/plus/vault --report /tmp/example-todo.md
```

Expected: `合计：1 条` — `C14` says the project page has no 风险表 section. Add

```markdown
## 风险表

| 风险 | 影响 |
|---|---|
| 模板被抄 | 收入下降 |
```

to `vault/项目/示例项目.md` and the run exits 0.

What is here:

| Path | What it is |
|---|---|
| `vault/` | the mini vault: a 目录 page, one 平台 page, one 项目 page |
| `vault/.obsidian-wiki-plus.yaml` | the config, commented line by line; graph checks and date checks are off because three pages cannot exercise them |
| `vault/逐条.csv` | the source ledger: one row per fact-bearing line of the pages |
| `vault/原页快照/example.com/demo.json` | the snapshot those rows quote from (invented content) |

The ledger's line numbers point at real lines in the pages, so editing a page
means editing the ledger — which is exactly what B8 catches when you forget.