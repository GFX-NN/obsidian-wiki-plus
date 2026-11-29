"""乙组 B7–B13: the source-ledger rules, one passing and one failing vault each."""

from __future__ import annotations

from helpers import FILLER, findings, ledger_config, make_vault, snapshot, write_ledger

SNAPSHOT_REL = "原页快照/example.com/a.json"
SNAPSHOT_TEXT = FILLER + " Standard commission options are available: Up to 25% commissions. " + FILLER


def _ledger_vault(tmp_path, rows, name="vault"):
    root = make_vault(tmp_path, {"p.md": "---\ntype: 平台\n---\n\n正文\n"}, name=name)
    snapshot(root, SNAPSHOT_REL, text=SNAPSHOT_TEXT)
    write_ledger(root, rows)
    return root


def test_b7_ledger_row_checks(tmp_path) -> None:
    """A good row passes; each broken rule gets its own finding."""
    config = ledger_config()
    good = _ledger_vault(
        tmp_path,
        [["p", 5, "佣金最高 25%", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "Up to 25% commissions"]],
        name="good",
    )
    assert findings(good, "B7", config) == []
    bad = _ledger_vault(
        tmp_path,
        [
            ["p", 5, "佣金 25%", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "这一句快照里没有"],
            ["p", 6, "提现 100 美元", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "Up to 25% commissions"],
            ["p", 7, "佣金 25%", "D:\\资料\\x.md", "2026-11-29", SNAPSHOT_REL, "Up to 25% commissions"],
            ["p", 8, "佣金 25%", "https://example.com/a", "2026-11-29", "原页快照/example.com/gone.json", "Up to 25%"],
            ["p", 9, "佣金 25%", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "导航导航导航导航导航导航导航导航导航导航" * 12],
        ],
        name="bad",
    )
    messages = [item.message for item in findings(bad, "B7", config)]
    assert any("原文没有这段" in message for message in messages)
    assert any("句中数字不在摘句：100" in message for message in messages)
    assert any("没出处" in message for message in messages)
    assert any("快照文件不存在" in message for message in messages)
    assert any("页首或页尾" in message for message in messages)


def test_b8_fact_lines_need_a_ledger_row(tmp_path) -> None:
    """A fact-bearing line with no ledger row is a 漏列."""
    config = ledger_config()
    page = "---\ntype: 平台\n---\n\n## 结算\n\n佣金是 25%。\n\n- 一行条目\n"
    rows = [
        ["p", 6, "佣金是 25%。", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "Up to 25% commissions"],
        ["p", 8, "- 一行条目", "https://example.com/a", "2026-11-29", SNAPSHOT_REL, "Up to 25% commissions"],
    ]
    good = make_vault(tmp_path, {"p.md": page}, name="good")
    snapshot(good, SNAPSHOT_REL, text=SNAPSHOT_TEXT)
    write_ledger(good, rows)
    assert findings(good, "B8", config) == []
    bad = make_vault(tmp_path, {"p.md": page}, name="bad")
    snapshot(bad, SNAPSHOT_REL, text=SNAPSHOT_TEXT)
    write_ledger(bad, rows[:1])
    assert len(findings(bad, "B8", config)) == 1


def test_b9_snapshot_header_facts(tmp_path) -> None:
    """Every snapshot states URL, fetch date and publish date."""
    config = {"checks": {"B9": {"globs": ["原页快照/**/*.json"]}}}
    good = make_vault(tmp_path, {}, name="good")
    snapshot(good, SNAPSHOT_REL, text="x")
    assert findings(good, "B9", config) == []
    bad = make_vault(tmp_path, {}, name="bad")
    snapshot(bad, SNAPSHOT_REL, text="x", published_at="")
    messages = [item.message for item in findings(bad, "B9", config)]
    assert messages and "发布日期" in messages[0]


def test_b10_judgement_words(tmp_path) -> None:
    """A judgement word in plain prose, without the 推断 marker."""
    good = make_vault(tmp_path, {"p.md": "这一行是事实。\n\n这是最好的做法，但标了（推断）。\n"}, name="good")
    assert findings(good, "B10") == []
    bad = make_vault(tmp_path, {"p.md": "这是最好的做法。\n"}, name="bad")
    assert len(findings(bad, "B10")) == 1


def test_b11_local_path_as_source(tmp_path) -> None:
    """A citation pointing at this machine's disk."""
    good = make_vault(tmp_path, {"p.md": "出处：https://example.com/a 2026-11-29 官方\n"}, name="good")
    assert findings(good, "B11") == []
    bad = make_vault(tmp_path, {"p.md": "出处：D:\\资料\\x.md\n"}, name="bad")
    assert len(findings(bad, "B11")) == 1


def test_b12_source_line_needs_url_date_level(tmp_path) -> None:
    """Each source-block line carries URL, fetch date and a source level."""
    good = make_vault(tmp_path, {"p.md": "## 出处\n\n- https://example.com/a 2026-11-29 官方\n"}, name="good")
    assert findings(good, "B12") == []
    bad = make_vault(tmp_path, {"p.md": "## 出处\n\n- https://example.com/a 官方\n"}, name="bad")
    messages = [item.message for item in findings(bad, "B12")]
    assert messages and "抓取日期" in messages[0]


def test_b13_money_sentence_needs_a_label(tmp_path) -> None:
    """A sentence about money carries a confidence label."""
    good = make_vault(tmp_path, {"p.md": "佣金最高 25%（官方说法）。\n"}, name="good")
    assert findings(good, "B13") == []
    bad = make_vault(tmp_path, {"p.md": "佣金最高 25%。\n"}, name="bad")
    assert len(findings(bad, "B13")) == 1