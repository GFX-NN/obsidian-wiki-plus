"""丁组 D18–D22: graph checks, one passing and one failing vault each."""

from __future__ import annotations

from helpers import findings, make_vault


def test_d18_too_few_outgoing_links(tmp_path) -> None:
    """Every page should point at least N other pages."""
    ring = {
        "a.md": "[[b]] [[c]]\n",
        "b.md": "[[a]] [[c]]\n",
        "c.md": "[[a]] [[b]]\n",
    }
    good = make_vault(tmp_path, ring, name="good")
    assert findings(good, "D18") == []
    bad = make_vault(tmp_path, {**ring, "d.md": "没有链接\n"}, name="bad")
    assert [item.page for item in findings(bad, "D18")] == ["d.md"]


def test_d19_island_group(tmp_path) -> None:
    """A group of pages with no link to the main body is an island."""
    good = make_vault(
        tmp_path,
        {"a.md": "[[b]]\n", "b.md": "[[a]] [[c]]\n", "c.md": "[[b]] [[d]]\n", "d.md": "[[c]]\n"},
        name="good",
    )
    assert findings(good, "D19") == []
    bad = make_vault(
        tmp_path,
        {"a.md": "[[b]]\n", "b.md": "[[a]]\n", "c.md": "[[d]]\n", "d.md": "[[c]]\n"},
        name="bad",
    )
    assert sorted(item.page for item in findings(bad, "D19")) == ["c.md", "d.md"]


def test_d20_bridge_between_two_groups(tmp_path) -> None:
    """One link holding two groups together is fragile."""
    bridged = {
        "a1.md": "[[a2]]\n",
        "a2.md": "[[a1]] [[b1]]\n",
        "b1.md": "[[b2]] [[a2]]\n",
        "b2.md": "[[b1]]\n",
    }
    bad = make_vault(tmp_path, bridged, name="bad")
    messages = [item.message for item in findings(bad, "D20")]
    assert len(messages) == 1 and "只靠这一条链接连着" in messages[0]
    doubled = dict(bridged)
    doubled["a1.md"] = "[[a2]] [[b1]]\n"
    good = make_vault(tmp_path, doubled, name="good")
    assert findings(good, "D20") == []


def test_d21_missing_page_mentioned_three_times(tmp_path) -> None:
    """A name several pages link to, with no page behind it."""
    pages = {"a.md": "[[Ghost]]\n", "b.md": "[[Ghost]]\n", "c.md": "[[Ghost]]\n"}
    bad = make_vault(tmp_path, pages, name="bad")
    messages = [item.message for item in findings(bad, "D21")]
    assert len(messages) == 1 and "被 3 页提到" in messages[0]
    good = make_vault(tmp_path, {**pages, "Ghost.md": "有这一页\n"}, name="good")
    assert findings(good, "D21") == []


def test_d22_should_be_linked_suggestions(tmp_path) -> None:
    """Pairs with shared neighbours are suggested, and only suggested."""
    bad = make_vault(
        tmp_path,
        {"a.md": "[[c]] [[d]]\n", "b.md": "[[c]] [[d]]\n", "c.md": "内容\n", "d.md": "内容\n"},
        name="bad",
    )
    suggestions = findings(bad, "D22")
    assert suggestions and all(item.check == "D22" for item in suggestions)
    good = make_vault(
        tmp_path,
        {"a.md": "[[c]]\n", "b.md": "[[d]]\n", "c.md": "内容\n", "d.md": "内容\n"},
        name="good",
    )
    assert findings(good, "D22") == []


def test_d21_link_to_attachment_or_excluded_page_is_not_missing(tmp_path) -> None:
    """`[[x.base]]` points at a real file, and an excluded page still exists."""
    pages = {"a.md": "[[看板.base]]\n", "b.md": "[[看板.base]]\n", "c.md": "[[看板.base]]\n"}
    config = {"exclude": ["模板/**"]}
    good = make_vault(tmp_path, {**pages, "看板.base": "{}\n", "模板/t.md": "模板\n"}, name="good")
    assert findings(good, "D21", config) == []
    # Red: with the file gone the same three links do report a missing page.
    gone = make_vault(tmp_path, pages, name="gone")
    assert any("看板.base" in item.message for item in findings(gone, "D21", config))