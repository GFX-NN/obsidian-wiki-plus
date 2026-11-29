"""甲组 A1–A6: one passing vault and one failing vault per check."""

from __future__ import annotations

from helpers import findings, make_vault


def test_a1_required_field_uses_the_vault_own_names(tmp_path) -> None:
    """`title` is satisfied by this vault's `summary`, and reported when absent."""
    config = {"checks": {"A1": {"required": ["title"], "map": {"title": "summary"}}}}
    good = make_vault(tmp_path, {"p.md": "---\nsummary: 一句话\n---\n\n正文\n"}, name="good")
    assert findings(good, "A1", config) == []
    bad = make_vault(tmp_path, {"p.md": "---\ntype: 平台\n---\n\n正文\n"}, name="bad")
    assert [item.message for item in findings(bad, "A1", config)] == ["缺字段：title（映射为 summary）"]


def test_a2_ambiguous_links(tmp_path) -> None:
    """A bare link that matches two same-named pages is ambiguous."""
    config = {"checks": {"A2": {"enabled": True}}}
    good = make_vault(tmp_path, {"a/目录.md": "x\n", "home.md": "[[目录]]\n"}, name="good")
    assert findings(good, "A2", config) == []
    bad = make_vault(
        tmp_path,
        {"a/目录.md": "x\n", "b/目录.md": "y\n", "home.md": "见 [[目录]]\n"},
        name="bad",
    )
    assert len(findings(bad, "A2", config)) == 1


def test_a3_empty_sections(tmp_path) -> None:
    """A heading with nothing under it before the next heading."""
    good = make_vault(tmp_path, {"p.md": "## 结算\n这一行有内容\n"}, name="good")
    assert findings(good, "A3") == []
    bad = make_vault(tmp_path, {"p.md": "## 结算\n\n## 下一段\n有内容\n"}, name="bad")
    assert len(findings(bad, "A3")) == 1


def test_a4_stale_index_page(tmp_path) -> None:
    """The index lists a page that is gone, and misses a page that exists."""
    config = {"checks": {"A4": {"pages": ["目录.md"], "scope": ["**/*.md"]}}}
    good = make_vault(tmp_path, {"目录.md": "- [[a]]\n", "a.md": "x\n"}, name="good")
    assert findings(good, "A4", config) == []
    bad = make_vault(tmp_path, {"目录.md": "- [[ghost]]\n", "a.md": "x\n"}, name="bad")
    messages = [item.message for item in findings(bad, "A4", config)]
    assert "目录列了不存在的页：ghost" in messages
    assert any("漏了存在的页：a.md" in message for message in messages)


def test_a5_heading_and_block_anchors(tmp_path) -> None:
    """`[[page#heading]]` and `[[page#^block]]` must exist on the target."""
    config = {"checks": {"A5": {"enabled": True}}}
    good = make_vault(
        tmp_path,
        {"t.md": "## 结算\n有内容\n一行末尾 ^blk1\n", "from.md": "[[t#结算]] [[t#^blk1]]\n"},
        name="good",
    )
    assert findings(good, "A5", config) == []
    bad = make_vault(tmp_path, {"t.md": "## 结算\n有内容\n", "from.md": "[[t#白结]]\n"}, name="bad")
    assert len(findings(bad, "A5", config)) == 1


def test_a6_exclude_glob_that_matches_nothing(tmp_path) -> None:
    """A typo'd exclude glob is invisible unless it is reported."""
    good = make_vault(tmp_path, {"模板/t.md": "x\n", "a.md": "y\n"}, name="good")
    assert findings(good, "A6", {"exclude": ["模板/**"]}) == []
    bad = make_vault(tmp_path, {"a.md": "y\n"}, name="bad")
    assert len(findings(bad, "A6", {"exclude": ["没有这个/**"]})) == 1


def test_a4_attachment_and_excluded_page_are_not_stale_entries(tmp_path) -> None:
    """A `.base` file and an excluded page exist; only a truly absent name is stale.

    Exclude tells a run which pages to lint, not which pages exist, so a link to
    a template skipped on purpose is not a broken entry.
    """
    config = {"exclude": ["模板/**"], "checks": {"A4": {"pages": ["目录.md"], "scope": ["**/*.md"]}}}
    files = {
        "目录.md": "- [[看板.base]]\n- [[模板/知识库页面模板]]\n- [[a]]\n",
        "看板.base": "{}\n",
        "模板/知识库页面模板.md": "模板正文\n",
        "a.md": "x\n",
    }
    good = make_vault(tmp_path, files, name="good")
    assert findings(good, "A4", config) == []
    # Red: the same entry is stale once the file behind it is really gone.
    bad = make_vault(tmp_path, {"目录.md": "- [[模板/知识库页面模板]]\n- [[a]]\n", "a.md": "x\n"}, name="bad")
    assert any("不存在的页：模板/知识库页面模板" in item.message for item in findings(bad, "A4", config))