"""丙组 C14–C17: per-page-type rules, one passing and one failing vault each."""

from __future__ import annotations

from helpers import findings, make_vault


def test_c14_required_sections_per_type(tmp_path) -> None:
    """A page of a known type owes the sections the config lists."""
    config = {"checks": {"C14": {"sections": {"平台": ["结算"]}}}}
    good = make_vault(tmp_path, {"p.md": "---\ntype: 平台\n---\n\n## 结算\n有内容\n"}, name="good")
    assert findings(good, "C14", config) == []
    bad = make_vault(tmp_path, {"p.md": "---\ntype: 平台\n---\n\n## 注册\n有内容\n"}, name="bad")
    messages = [item.message for item in findings(bad, "C14", config)]
    assert messages == ["type: 平台 的页缺「结算」这一段"]


def test_c15_closed_values_and_their_conditions(tmp_path) -> None:
    """A field only takes listed values, and some values demand a section."""
    config = {
        "checks": {
            "C15": {
                "enums": {"状态": ["在拆", "放弃"]},
                "conditionals": {"放弃": {"sections": ["原因"]}},
            }
        }
    }
    good = make_vault(tmp_path, {"p.md": "---\n状态: 在拆\n---\n\n正文\n"}, name="good")
    assert findings(good, "C15", config) == []
    bad = make_vault(tmp_path, {"p.md": "---\n状态: 乱写\n---\n\n正文\n"}, name="bad")
    assert len(findings(bad, "C15", config)) == 1
    conditional = make_vault(tmp_path, {"p.md": "---\n状态: 放弃\n---\n\n正文\n"}, name="conditional")
    messages = [item.message for item in findings(conditional, "C15", config)]
    assert messages and "必须有「原因」" in messages[0]


def test_c16_relation_fields_are_resolving_links(tmp_path) -> None:
    """`项目:` must be `[[a link]]` to a page that exists."""
    config = {"checks": {"C16": {"fields": ["项目"]}}}
    good = make_vault(tmp_path, {"p.md": "---\n项目: \"[[a]]\"\n---\n\n正文\n", "a.md": "x\n"}, name="good")
    assert findings(good, "C16", config) == []
    missing = make_vault(tmp_path, {"p.md": "---\n项目: \"[[ghost]]\"\n---\n\n正文\n"}, name="missing")
    assert len(findings(missing, "C16", config)) == 1
    plain = make_vault(tmp_path, {"p.md": "---\n项目: a\n---\n\n正文\n"}, name="plain")
    messages = [item.message for item in findings(plain, "C16", config)]
    assert messages and "不是 [[链接]]" in messages[0]


def test_c17_due_review_dates(tmp_path) -> None:
    """A review date in the past is listed, not changed."""
    config = {"checks": {"C17": {"fields": ["复查"]}}}
    good = make_vault(tmp_path, {"p.md": "---\n复查: 2027-01-01\n---\n\n正文\n"}, name="good")
    assert findings(good, "C17", config) == []
    bad = make_vault(tmp_path, {"p.md": "---\n复查: 2026-01-01\n---\n\n正文\n"}, name="bad")
    messages = [item.message for item in findings(bad, "C17", config)]
    assert messages and "到期了" in messages[0]