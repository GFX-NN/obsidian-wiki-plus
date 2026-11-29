"""丁组: graph checks — no AI, just the link graph the vault already has.

Upstream reports dead links and orphans one page at a time. These five look at
the shape instead: pages nobody can reach from, islands, bridges that are the
only path between two groups, names everyone links to that have no page, and
pairs that share so many neighbours they probably should be linked.

Co-citation / Adamic-Adar follow the Graph Analysis plugin
(https://github.com/SkepticMystic/graph-analysis, MIT): co-citation counts
shared neighbours, Adamic-Adar weights each shared neighbour by 1/log(degree)
so a hub counts for less than a niche page.
"""

from __future__ import annotations

import math
from itertools import combinations
from typing import Any, Iterable

from obsidian_wiki.plus.context import CheckContext
from obsidian_wiki.plus.model import Finding

GROUP = "丁"

#: Above this many pages the pair-scoring pass is skipped rather than run for
#: minutes; the other four graph checks still run.
MAX_PAGES_FOR_SUGGESTIONS = 3000

#: Stop measuring bridge sides past this many bridges — a vault with thousands
#: of cut edges has a structural problem the count already reports.
MAX_MEASURED_BRIDGES = 200


def _adjacency(ctx: CheckContext) -> dict[str, set[str]]:
    graph = ctx.vault.outbound()
    for node, targets in graph.items():
        for target in targets:
            graph.setdefault(target, set()).add(node)
    return graph


def check_d18(ctx: CheckContext) -> list[Finding]:
    """Pages with too few outgoing links to be part of the vault."""
    cfg = ctx.settings("D18")
    minimum = int(cfg.get("minOutbound", 2))
    out: list[Finding] = []
    for page in ctx.vault.pages:
        targets = {link.target for link in page.links if link.target}
        valid = {item.rel for link in page.links for item in ctx.vault.resolve(link.target, page) if item.rel != page.rel}
        if len(valid) >= minimum:
            continue
        out.append(
            ctx.finding(
                "D18", GROUP, "出链太少", page.rel, 0, str(len(valid)),
                f"出去的链接只有 {len(valid)} 个（少于 {minimum}）", "、".join(sorted(targets))[:120],
                "把这页和相关的页互相连起来",
            )
        )
    return out


def _components(adjacency: dict[str, set[str]]) -> list[set[str]]:
    seen: set[str] = set()
    out: list[set[str]] = []
    for node in adjacency:
        if node in seen:
            continue
        stack = [node]
        group: set[str] = set()
        seen.add(node)
        while stack:
            current = stack.pop()
            group.add(current)
            for neighbour in adjacency.get(current, ()):
                if neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        out.append(group)
    return out


def check_d19(ctx: CheckContext) -> list[Finding]:
    """A group of pages with no link at all to the rest of the vault."""
    cfg = ctx.settings("D19")
    minimum = int(cfg.get("minSize", 2))
    adjacency = _adjacency(ctx)
    groups = _components(adjacency)
    if len(groups) < 2:
        return []
    groups.sort(key=len, reverse=True)
    main = groups[0]
    out: list[Finding] = []
    for group in groups[1:]:
        if len(group) < minimum:
            continue
        for node in sorted(group):
            out.append(
                ctx.finding(
                    "D19", GROUP, "孤岛", node, 0, str(len(group)),
                    f"这 {len(group)} 页和主库（{len(main)} 页）零连接", "、".join(sorted(group)[:5]),
                    "至少从其中一页连一个链接到主库的页",
                )
            )
    return out


def _bridges(adjacency: dict[str, set[str]]) -> list[tuple[str, str]]:
    """Cut edges, found with Tarjan's low-link written as an explicit stack."""
    discovery: dict[str, int] = {}
    low: dict[str, int] = {}
    parent: dict[str, str] = {}
    bridges: list[tuple[str, str]] = []
    counter = 0
    for root in adjacency:
        if root in discovery:
            continue
        discovery[root] = low[root] = counter
        counter += 1
        stack: list[tuple[str, Iterable[str]]] = [(root, iter(sorted(adjacency[root])))]
        while stack:
            node, children = stack[-1]
            advanced = False
            for child in children:
                if child == parent.get(node):
                    continue
                if child in discovery:
                    low[node] = min(low[node], discovery[child])
                    continue
                parent[child] = node
                discovery[child] = low[child] = counter
                counter += 1
                stack.append((child, iter(sorted(adjacency.get(child, ())))))
                advanced = True
                break
            if advanced:
                continue
            stack.pop()
            if stack:
                upper = stack[-1][0]
                low[upper] = min(low[upper], low[node])
                if low[node] > discovery[upper]:
                    bridges.append((upper, node))
    return bridges


def _side_size(adjacency: dict[str, set[str]], start: str, blocked: tuple[str, str]) -> int:
    seen = {start}
    stack = [start]
    while stack:
        node = stack.pop()
        for neighbour in adjacency.get(node, ()):
            if (node, neighbour) == blocked or (neighbour, node) == blocked:
                continue
            if neighbour not in seen:
                seen.add(neighbour)
                stack.append(neighbour)
    return len(seen)


def check_d20(ctx: CheckContext) -> list[Finding]:
    """Two groups of pages joined by a single link."""
    cfg = ctx.settings("D20")
    minimum_side = int(cfg.get("minSide", 2))
    adjacency = _adjacency(ctx)
    out: list[Finding] = []
    for left, right in _bridges(adjacency)[:MAX_MEASURED_BRIDGES]:
        left_size = _side_size(adjacency, left, (left, right))
        right_size = _side_size(adjacency, right, (left, right))
        if left_size < minimum_side or right_size < minimum_side:
            continue
        out.append(
            ctx.finding(
                "D20", GROUP, "脆桥", left, 0, right,
                f"{left_size} 页和 {right_size} 只靠这一条链接连着：{left} → {right}", "",
                "再加一条别的链接，别让两组页只靠这一条",
            )
        )
    return out


def check_d21(ctx: CheckContext) -> list[Finding]:
    """A name several pages link to, with no page of that name."""
    cfg = ctx.settings("D21")
    minimum = int(cfg.get("minMentions", 3))
    missing: dict[str, set[str]] = {}
    for page in ctx.vault.pages:
        for link in page.links:
            if not link.target:
                continue
            if ctx.vault.resolve(link.target, page):
                continue
            missing.setdefault(link.target.strip(), set()).add(page.rel)
    out: list[Finding] = []
    for name, pages in sorted(missing.items()):
        if len(pages) < minimum:
            continue
        out.append(
            ctx.finding(
                "D21", GROUP, "缺页", sorted(pages)[0], 0, name,
                f"「{name}」被 {len(pages)} 页提到，但没有这一页", "、".join(sorted(pages)[:5]),
                f"建一页 {name}，或者把这些链接改掉",
            )
        )
    return out


def check_d22(ctx: CheckContext) -> list[Finding]:
    """Suggestions only: pairs with many shared neighbours that are not linked."""
    cfg = ctx.settings("D22")
    top = int(cfg.get("top", 10))
    if top <= 0 or len(ctx.vault.pages) > MAX_PAGES_FOR_SUGGESTIONS:
        return []
    adjacency = _adjacency(ctx)
    shared: dict[tuple[str, str], int] = {}
    for node, neighbours in adjacency.items():
        ordered = sorted(name for name in neighbours if name != node)
        for left, right in combinations(ordered, 2):
            key = (left, right) if left < right else (right, left)
            shared[key] = shared.get(key, 0) + 1
    scored: list[tuple[float, int, str, str]] = []
    for (left, right), count in shared.items():
        if right in adjacency.get(left, set()):
            continue  # already linked
        weight = 0.0
        for middle in adjacency[left] & adjacency[right]:
            degree = len(adjacency.get(middle, ()))
            if degree > 1:
                weight += 1.0 / math.log(degree)
        scored.append((weight, count, left, right))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    out: list[Finding] = []
    for weight, count, left, right in scored[:top]:
        out.append(
            ctx.finding(
                "D22", GROUP, "该连没连（建议，不算错）", left, 0, right,
                f"建议互连：{left} 和 {right}，共同邻居 {count} 个，Adamic-Adar {weight:.2f}", "",
                "看过认为该连就在两页互相加一条链接（只是建议）",
            )
        )
    return out


CHECKS: list[tuple[str, str, str, Any]] = [
    ("D18", GROUP, "出链太少", check_d18),
    ("D19", GROUP, "孤岛", check_d19),
    ("D20", GROUP, "脆桥", check_d20),
    ("D21", GROUP, "缺页", check_d21),
    ("D22", GROUP, "该连没连（建议）", check_d22),
]