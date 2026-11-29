"""戊组 E23–E30: community-practice checks, one passing and one failing vault each."""

from __future__ import annotations

import json

from helpers import findings, make_vault

from obsidian_wiki.plus import urls as plus_urls


def test_e23_fileclass_rules_agree_with_the_config(tmp_path) -> None:
    """A fileClass file that allows a value the config forbids is a conflict."""
    rule_file = tmp_path / "book.json"
    rule_file.write_text(
        json.dumps({"name": "Book", "fields": {"状态": {"options": ["在拆", "放弃"]}}}, ensure_ascii=False),
        encoding="utf-8",
    )
    config = {
        "checks": {
            "E23": {"fileclass": [str(rule_file)]},
            "C15": {"enums": {"状态": ["在拆", "放弃"]}},
        }
    }
    good = make_vault(tmp_path, {"p.md": "正文\n"}, name="good")
    assert findings(good, "E23", config) == []
    rule_file.write_text(
        json.dumps({"name": "Book", "fields": {"状态": {"options": ["在拆", "已废弃"]}}}, ensure_ascii=False),
        encoding="utf-8",
    )
    bad = make_vault(tmp_path, {"p.md": "正文\n"}, name="bad")
    messages = [item.message for item in findings(bad, "E23", config)]
    assert messages and "已废弃" in messages[0]


def test_e24_points_at_infer_schema_when_rules_are_empty(tmp_path) -> None:
    """No type rules at all on a vault with pages is worth one finding."""
    good = make_vault(tmp_path, {"p.md": "正文\n"}, name="good")
    assert findings(good, "E24", {"checks": {"C14": {"sections": {"平台": ["结算"]}}}}) == []
    bad = make_vault(tmp_path, {"p.md": "正文\n"}, name="bad")
    hits = findings(bad, "E24")
    assert len(hits) == 1 and "infer-schema" in hits[0].fix


def test_e25_frontmatter_drift(tmp_path) -> None:
    """Lookalike keys, two spellings of one value, two date formats."""
    good = make_vault(
        tmp_path,
        {"a.md": "---\n门槛: 结算、提现\nupdated: 2026-11-01\n---\n\nx\n",
         "b.md": "---\n门槛: 结算、提现\nupdated: 2026-11-02\n---\n\nx\n"},
        name="good",
    )
    assert findings(good, "E25") == []
    lookalike = make_vault(tmp_path, {"p.md": "---\ntags: a\nTags: b\n---\n\nx\n"}, name="lookalike")
    assert any("相似键名" in item.message for item in findings(lookalike, "E25"))
    spelling = make_vault(
        tmp_path,
        {"a.md": "---\n门槛: 结算、提现\n---\n\nx\n", "b.md": "---\n门槛: 结算，提现\n---\n\nx\n"},
        name="spelling",
    )
    assert any("同一个值有两种写法" in item.message for item in findings(spelling, "E25"))
    dates = make_vault(
        tmp_path,
        {"a.md": "---\nupdated: 2026-11-01\n---\n\nx\n",
         "b.md": "---\nupdated: 2026-11-02\n---\n\nx\n",
         "c.md": "---\nupdated: 2026/11/03\n---\n\nx\n"},
        name="dates",
    )
    assert any("日期格式不统一" in item.message for item in findings(dates, "E25"))


def test_e25_alias_fields_that_mean_the_same_thing(tmp_path) -> None:
    """状态 and status on one page is drift only the config can recognise."""
    config = {"checks": {"E25": {"aliases": {"status": ["状态"]}}}}
    good = make_vault(tmp_path, {"a.md": "---\nstatus: 已核实\n---\n\nx\n"}, name="good")
    assert findings(good, "E25", config) == []
    bad = make_vault(tmp_path, {"a.md": "---\nstatus: 已核实\n状态: 在拆\n---\n\nx\n"}, name="bad")
    messages = [item.message for item in findings(bad, "E25", config)]
    assert messages and "同一个意思写了两个字段" in messages[0]


def test_e26_symmetric_relations_need_both_sides(tmp_path) -> None:
    """If `同类` is symmetric, A→B without B→A is a finding."""
    config = {"checks": {"E26": {"fields": ["同类"]}}}
    good = make_vault(
        tmp_path,
        {"a.md": "---\n同类: \"[[b]]\"\n---\n\nx\n", "b.md": "---\n同类: \"[[a]]\"\n---\n\nx\n"},
        name="good",
    )
    assert findings(good, "E26", config) == []
    bad = make_vault(
        tmp_path,
        {"a.md": "---\n同类: \"[[b]]\"\n---\n\nx\n", "b.md": "---\n同类: 无\n---\n\nx\n"},
        name="bad",
    )
    messages = [item.message for item in findings(bad, "E26", config)]
    assert messages and "那页没写回" in messages[0]


def test_e27_stale_pages(tmp_path) -> None:
    """Old pages are listed, most-cited first."""
    config = {"checks": {"E27": {"days": 30, "field": "updated"}}}
    good = make_vault(tmp_path, {"p.md": "---\nupdated: 2026-11-20\n---\n\nx\n"}, name="good")
    assert findings(good, "E27", config) == []
    bad = make_vault(tmp_path, {"p.md": "---\nupdated: 2026-01-05\n---\n\nx\n"}, name="bad")
    messages = [item.message for item in findings(bad, "E27", config)]
    assert messages and "天没动" in messages[0]


def test_e28_secrets_are_reported_without_the_value(tmp_path) -> None:
    """Sensitive patterns are named, never printed."""
    good = make_vault(tmp_path, {"p.md": "普通一行。\n"}, name="good")
    assert findings(good, "E28") == []
    secret = "sk-ABCDEFGH12345678"
    bad = make_vault(tmp_path, {"p.md": f"token: {secret}\n"}, name="bad")
    hits = findings(bad, "E28")
    assert len(hits) == 1
    assert secret not in hits[0].message and secret not in hits[0].snippet
    assert "api_key" in hits[0].message


def test_e29_dead_urls_only_when_asked(tmp_path, monkeypatch) -> None:
    """E29 stays off by default and reports only a real 'gone' answer."""
    vault = make_vault(tmp_path, {"p.md": "见 https://example.com/dead\n"}, name="vault")
    assert findings(vault, "E29") == []
    config = {"checks": {"E29": {"enabled": True}}}
    monkeypatch.setattr(plus_urls, "check_many", lambda urls, timeout: {urls[0]: False})
    messages = [item.message for item in findings(vault, "E29", config)]
    assert messages and "网址打不开了" in messages[0]
    monkeypatch.setattr(plus_urls, "check_many", lambda urls, timeout: {urls[0]: True})
    assert findings(vault, "E29", config) == []


def test_e30_verification_record(tmp_path) -> None:
    """A page records when a human last verified it."""
    config = {"checks": {"E30": {"field": "最后核验", "days": 180}}}
    good = make_vault(tmp_path, {"p.md": "---\n最后核验: 2026-11-01\n---\n\nx\n"}, name="good")
    assert findings(good, "E30", config) == []
    missing = make_vault(tmp_path, {"p.md": "---\ntype: 平台\n---\n\nx\n"}, name="missing")
    assert len(findings(missing, "E30", config)) == 1
    old = make_vault(tmp_path, {"p.md": "---\n最后核验: 2025-01-01\n---\n\nx\n"}, name="old")
    messages = [item.message for item in findings(old, "E30", config)]
    assert messages and "超过 180 天" in messages[0]