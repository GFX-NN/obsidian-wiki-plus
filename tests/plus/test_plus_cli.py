"""The `lint-plus` / `infer-schema` command line: flags, guards, exit codes, output.

These go through the real parser (`obsidian_wiki.cli.build_parser`), so they also
prove the two-line registration in upstream's `cli.py` works.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from helpers import findings, ledger_config, make_vault, snapshot, write_ledger

from obsidian_wiki.cli import build_parser
from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.plus import infer, schema_io, yamlmini

REPO = Path(__file__).resolve().parents[2]


def run_cli(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


def test_example_vault_reports_one_gap_and_writes_the_markdown(tmp_path, capsys) -> None:
    report = tmp_path / "todo.md"
    code = run_cli(["lint-plus", str(REPO / "examples" / "plus" / "vault"), "--report", str(report)])
    out = capsys.readouterr().out
    assert code == 1
    assert "合计：1 条" in out
    text = report.read_text(encoding="utf-8")
    assert "| 页名 | 行号 | 哪一项 | 原文 | 怎么改 |" in text
    assert "风险表" in text


def test_report_inside_the_vault_is_refused(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"p.md": "正文\n"})
    code = run_cli(["lint-plus", str(vault), "--report", str(vault / "todo.md")])
    captured = capsys.readouterr()
    assert code == 2
    assert "拒绝写" in captured.err
    assert not (vault / "todo.md").exists()


def test_clean_vault_exits_zero(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"p.md": "---\ntype: x\nsummary: y\n---\n\n正文\n"})
    config = tmp_path / "cfg.yaml"
    config.write_text("checks:\n  A1:\n    required: [type, summary]\n", encoding="utf-8")
    code = run_cli(["lint-plus", str(vault), "--config", str(config), "--only", "A1"])
    capsys.readouterr()
    assert code == 0


def test_json_output_shape(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"p.md": "正文\n"})
    code = run_cli(["lint-plus", str(vault), "--only", "A3", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["total"] == 0
    assert set(payload["counts"]) == set(plus_config.CHECK_IDS)


def test_unknown_only_id_and_bad_today_fail_loudly(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"p.md": "正文\n"})
    assert run_cli(["lint-plus", str(vault), "--only", "B14"]) == 2
    capsys.readouterr()
    assert run_cli(["lint-plus", str(vault), "--today", "2026/12/01"]) == 2
    capsys.readouterr()


def test_config_file_at_the_vault_root_is_picked_up(tmp_path, capsys) -> None:
    vault = make_vault(
        tmp_path,
        {"p.md": "正文\n", ".obsidian-wiki-plus.yaml": "checks:\n  A1:\n    required: [type]\n"},
    )
    code = run_cli(["lint-plus", str(vault), "--only", "A1"])
    out = capsys.readouterr().out
    assert code == 1
    assert "缺字段：type" in out


def test_allowlisted_findings_are_counted_not_listed(tmp_path, capsys) -> None:
    vault = make_vault(
        tmp_path,
        {"p.md": "正文\n", ".obsidian-wiki-plus.yaml": "allowlist: [A1]\nchecks:\n  A1:\n    required: [type]\n"},
    )
    code = run_cli(["lint-plus", str(vault), "--only", "A1"])
    capsys.readouterr()
    assert code == 0


def test_preset_by_name(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"项目/p.md": "---\ntype: 项目\nsummary: x\n---\n\n正文\n"})
    code = run_cli(["lint-plus", str(vault), "--preset", "business-research.zh", "--only", "C14"])
    out = capsys.readouterr().out
    assert code == 1
    assert "缺「一句话」这一段" in out


def test_d22_suggestions_never_fail_the_run(tmp_path, capsys) -> None:
    vault = make_vault(
        tmp_path,
        {"a.md": "[[c]] [[d]]\n", "b.md": "[[c]] [[d]]\n", "c.md": "内容\n", "d.md": "内容\n"},
    )
    code = run_cli(["lint-plus", str(vault), "--only", "D22"])
    out = capsys.readouterr().out
    assert code == 0
    assert "该连没连" in out


def test_infer_schema_prints_a_loadable_config(tmp_path, capsys) -> None:
    vault = make_vault(
        tmp_path,
        {"a.md": "---\ntype: 平台\n状态: 在拆\n---\n\n## 结算\nx\n",
         "b.md": "---\ntype: 平台\n状态: 放弃\n---\n\n## 结算\nx\n"},
    )
    code = run_cli(["infer-schema", str(vault)])
    printed = capsys.readouterr().out
    assert code == 0
    parsed = yamlmini.loads_builtin(printed)
    assert parsed["checks"]["C14"]["sections"]["平台"] == ["结算"]
    assert sorted(parsed["checks"]["C15"]["enums"]["状态"]) == ["在拆", "放弃"]


def test_infer_schema_refuses_to_write_inside_the_vault(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"a.md": "---\ntype: 平台\n---\n\nx\n"})
    code = run_cli(["infer-schema", str(vault), "--out", str(vault / "cfg.yaml")])
    assert code == 2
    assert "拒绝写" in capsys.readouterr().err


def test_schema_export_then_import_round_trip(tmp_path, capsys) -> None:
    vault = make_vault(tmp_path, {"p.md": "正文\n"})
    config = tmp_path / "cfg.yaml"
    config.write_text(
        "checks:\n"
        "  A1:\n    required: [type]\n"
        "  C15:\n    enums:\n      状态: [在拆, 放弃]\n",
        encoding="utf-8",
    )
    exported = tmp_path / "schema.json"
    assert run_cli(["lint-plus", str(vault), "--config", str(config), "--schema-export", str(exported)]) == 0
    capsys.readouterr()
    payload = json.loads(exported.read_text(encoding="utf-8"))
    assert payload["$schema"].endswith("2020-12/schema")
    assert payload["properties"]["状态"]["enum"] == ["在拆", "放弃"]
    imported = schema_io.import_json_schema(exported)
    assert imported["checks"]["C15"]["enums"]["状态"] == ["在拆", "放弃"]
    assert imported["checks"]["A1"]["required"] == ["type"]


def test_registry_matches_the_config_contract() -> None:
    from obsidian_wiki.plus.registry import ALL_CHECKS, TITLES

    ids = [check_id for check_id, *_ in ALL_CHECKS]
    assert ids == list(plus_config.CHECK_IDS)
    assert len(ids) == 30
    assert set(TITLES) == set(ids)


def test_both_yaml_loaders_agree_on_every_preset() -> None:
    pytest.importorskip("yaml")
    files = sorted((REPO / "presets").glob("*.yaml")) + [REPO / "examples" / "plus" / "vault" / ".obsidian-wiki-plus.yaml"]
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert yamlmini.load(text) == yamlmini.loads_builtin(text), path.name


def test_ledger_column_renaming(tmp_path) -> None:
    """A ledger whose header uses different names works once they are mapped."""
    vault = make_vault(tmp_path, {"p.md": "正文\n"})
    snapshot(vault, "snap/a.json", text="导航" * 150 + " Quote here. " + "导航" * 150)
    write_ledger(vault, [["p", 1, "正文", "https://example.com", "2026-11-29", "snap/a.json", "Quote here."]],
                 columns=["page", "line", "claim", "url", "when", "snap", "text"])
    # The shipped default already accepts two spellings of the quote column.
    config = {
        "tables": {
            "globs": ["逐条.csv"],
            "columns": {"page": "page", "line": "line", "content": "claim", "link": "url",
                        "fetchedAt": "when", "snapshot": "snap", "quote": "text"},
        }
    }
    assert findings(vault, "B7", config) == []