# Third-party credits

obsidian-wiki-plus is MIT (see [LICENSE](LICENSE)) and is a fork of
[Ar9av/obsidian-wiki](https://github.com/Ar9av/obsidian-wiki) (MIT), which is the
copyright holder of everything under this repository except `obsidian_wiki/plus/`,
`presets/`, `examples/plus/`, `tests/plus/`, `README_PLUS.md`, `README_PLUS_zh.md`
and this file.

The checks in `obsidian_wiki/plus/` are original code. Several of them exist
because another open-source project already does the same job well; what was
taken is the **definition of the check**, not its implementation. Each is named
at the top of the module that uses it.

| Project | Licence | What was taken |
|---|---|---|
| [claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) — `wiki-lint` skill and `lint_engine.py` | MIT | A1 field mapping, A2 ambiguous links, A3 empty sections, A4 stale index pages, A5 heading/block link resolution, A6 `--exclude` globs and allowlist |
| [Graph Analysis](https://github.com/SkepticMystic/graph-analysis) (Obsidian plugin) | MIT | D22's Co-Citations and Adamic-Adar scoring |
| [fileclass / Metadata Menu](https://github.com/mdelobelle/fileclass) | MIT | E23's fileClass rule-file format (a class's fields and their options) |
| [mdvs](https://github.com/edochi/mdvs) | MIT | E24 `infer-schema` (infer a schema from existing files) and JSON Schema export |
| [remark-lint-frontmatter-schema](https://github.com/JulianCataldo/remark-lint-frontmatter-schema) | ISC | The JSON Schema import path (`--schema-import`) |
| [lychee](https://github.com/lycheeverse/lychee) | Apache-2.0 / MIT | E29 calls the `lychee` binary when it is on `PATH`; no code is vendored |
| vault-health-report (Obsidian plugin) | — | E25's framing: lookalike keys, near-duplicate values, mixed types and date formats |
| noteshield (Obsidian plugin) | — | E28's sensitive-data categories |
| patina (Obsidian plugin) | — | E27's "staleness ranked by inbound links" |
| [market-map-builder](https://github.com/DanielIbraev/market-map-builder) | — | E30's `last_verified` field, and the `presets/` requirement that every figure cites a URL |
| [FounderOS](https://github.com/DoTheWorkNow/FounderOS) | MIT | `presets/business-research*.yaml`: separate facts / judgements / hypotheses, experiments with explicit success criteria |
| [vc-teardown](https://github.com/zszendro/vc-teardown) | MIT | The "cheapest test for the most dangerous assumption" and the risk table |
| [venture-studio-os](https://github.com/heliogil/venture-studio-os) | — | The "kill criteria" section in the presets |
| [lean-canvas-for-obsidian](https://github.com/YJPL/lean-canvas-for-obsidian), [business-model-canvas-for-obsidian](https://github.com/YJPL/business-model-canvas-for-obsidian) | MIT | The nine-block business-model section requirement |

Where a licence is listed as `—`, the project is referenced for the idea only and
no licence text was copied; if you are one of those authors and want a different
attribution line, open an issue.