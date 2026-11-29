"""The vault model every plus check reads: pages, frontmatter, links, findings.

Upstream's `lint` builds its own page structure for its fixed schema. The plus
checks need a slightly wider one — the same page plus the raw body lines and
their absolute line numbers, because a finding has to point at a line the user
can open. Reusing `obsidian_wiki.vault` for the walk and the frontmatter split
keeps both commands agreeing on what a page is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator

from obsidian_wiki.plus import config as plus_config
from obsidian_wiki.vault import iter_md, split_frontmatter

_FIELD_RE = re.compile(r"^([^\s:#][^:]*):[ \t]*(.*)$")
_ITEM_RE = re.compile(r"^[ \t]+-[ \t]*(.*)$")
_WIKILINK_RE = re.compile(r"\[\[([^\[\]]+?)\]\]")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_INLINE_CODE_RE = re.compile(r"(`+)(?!`).+?(?<!`)\1(?!`)")
_BLOCK_ID_RE = re.compile(r"(?:^|\s)\^([\w-]+)[ \t]*$")
_CALLOUT_RE = re.compile(r"^[ \t]*>[ \t]*\[!")


def norm_space(text: str) -> str:
    """Collapse every whitespace run to one space, so a quote can be matched verbatim."""
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def norm_anchor(text: str) -> str:
    """Normalise a heading the way Obsidian resolves `[[page#heading]]`."""
    return re.sub(r"[^\w\u4e00-\u9fff]+", " ", text.lower()).strip()


@dataclass
class Link:
    """One `[[target#anchor|alias]]` occurrence in a page body."""

    raw: str
    target: str
    anchor: str | None
    anchor_kind: str | None  # "block" | "heading" | None
    line: int  # absolute 1-based line number in the file


@dataclass
class Heading:
    """One ATX heading, with the line range of the section under it."""

    level: int
    text: str
    line: int
    end_line: int


@dataclass
class Page:
    """One Markdown page: raw text, parsed frontmatter, body lines, links."""

    rel: str  # vault-relative POSIX path
    path: Path
    text: str
    frontmatter: dict[str, Any]
    body: str
    body_first_line: int  # absolute line number of body line 1
    body_lines: list[str] = field(default_factory=list)
    _links: list[Link] | None = None
    _headings: list[Heading] | None = None

    @property
    def name(self) -> str:
        """Basename without `.md` — the name a `[[wikilink]]` normally uses."""
        return Path(self.rel).stem

    def line(self, number: int) -> str:
        """Body line `number` (absolute), or "" past the end."""
        index = number - self.body_first_line
        if 0 <= index < len(self.body_lines):
            return self.body_lines[index]
        return ""

    def body_numbered(self) -> Iterator[tuple[int, str]]:
        """(absolute line number, text) for every body line."""
        for index, text in enumerate(self.body_lines):
            yield self.body_first_line + index, text

    @property
    def links(self) -> list[Link]:
        if self._links is None:
            self._links = list(_scan_links(self))
        return self._links

    @property
    def headings(self) -> list[Heading]:
        if self._headings is None:
            self._headings = list(_scan_headings(self))
        return self._headings

    def block_ids(self) -> set[str]:
        """Block ids (`^id`) this page defines."""
        out: set[str] = set()
        in_fence = False
        for text in self.body_lines:
            if _FENCE_RE.match(text):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            match = _BLOCK_ID_RE.search(text)
            if match:
                out.add(match.group(1).lower())
        return out

    def field(self, name: str) -> Any:
        """Frontmatter value for `name`, matched case-insensitively."""
        if name in self.frontmatter:
            return self.frontmatter[name]
        lowered = name.lower()
        for key, value in self.frontmatter.items():
            if key.lower() == lowered:
                return value
        return None

    def field_text(self, name: str) -> str:
        """Frontmatter value flattened to text (lists joined by spaces)."""
        value = self.field(name)
        if value is None:
            return ""
        if isinstance(value, list):
            return " ".join(str(item) for item in value)
        return str(value)

    def section_lines(self, title: str) -> list[str] | None:
        """Body lines of the `## title` section, or None when there is no such heading."""
        want = norm_anchor(title)
        for heading in self.headings:
            if norm_anchor(heading.text) == want:
                return self.body_lines[heading.line - self.body_first_line: heading.end_line - self.body_first_line + 1]
        return None

    def has_section(self, title: str) -> bool:
        return self.section_lines(title) is not None


@dataclass(frozen=True)
class Finding:
    """One problem, addressable: which check, which page, which line, how to fix."""

    check: str
    group: str
    title: str
    page: str
    line: int
    target: str
    message: str
    snippet: str
    fix: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "check": self.check,
            "group": self.group,
            "title": self.title,
            "page": self.page,
            "line": self.line,
            "target": self.target,
            "message": self.message,
            "snippet": self.snippet,
            "fix": self.fix,
        }


class Vault:
    """Every page in the vault, indexed for link resolution.

    `exclude` globs drop pages from every check (A6 / `--exclude`): a template
    folder full of placeholders is not a page anyone can fix.
    """

    def __init__(self, root: Path, exclude: Iterable[str] = ()) -> None:
        self.root = root
        self.exclude = [str(item) for item in exclude]
        self.pages: list[Page] = []
        #: Rels dropped by the exclude globs — A6 reports globs that match none.
        self.excluded: list[str] = []
        #: Every file in the vault (vault-relative): attachments and excluded
        #: pages included. Exclude means "do not lint this page", not "this page
        #: is absent", and `[[x.base]]` links to a real file.
        self._file_keys: set[str] = set()
        self._file_names: dict[str, list[str]] = {}
        self._by_key: dict[str, list[Page]] = {}
        self._by_name: dict[str, list[Page]] = {}
        self._load()

    def _load(self) -> None:
        self._index_files()
        for path in iter_md(self.root):
            rel = path.relative_to(self.root).as_posix()
            if plus_config.glob_match(rel, self.exclude):
                self.excluded.append(rel)
                continue
            try:
                text = path.read_text(encoding="utf-8-sig")
            except OSError:
                continue
            raw_frontmatter, body = split_frontmatter(text)
            page = Page(
                rel=rel,
                path=path,
                text=text,
                frontmatter=parse_frontmatter(raw_frontmatter),
                body=body,
                body_first_line=_body_first_line(text, raw_frontmatter),
                body_lines=body.replace("\r\n", "\n").split("\n"),
            )
            self.pages.append(page)
        for page in self.pages:
            key = page.rel[:-3].lower() if page.rel.lower().endswith(".md") else page.rel.lower()
            self._by_key.setdefault(key, []).append(page)
            self._by_name.setdefault(page.name.lower(), []).append(page)

    def resolve(self, target: str, from_page: Page | None = None) -> list[Page]:
        """Pages `[[target]]` could mean, the way Obsidian resolves it.

        A dotted or slashed target matches the vault-relative path. A bare name
        matches any page with that basename; a same-folder page is tried first
        but the caller still sees every candidate, which is what A2 needs.
        """
        raw = target.strip().strip("/")
        if not raw:
            return [from_page] if from_page else []
        lowered = raw.lower()
        if lowered.endswith(".md"):
            lowered = lowered[:-3]
        if "/" in lowered:
            direct = self._by_key.get(lowered, [])
            if direct:
                return list(direct)
            if from_page:
                joined = f"{from_page.rel.rsplit('/', 1)[0]}/{lowered}" if "/" in from_page.rel else lowered
                return list(self._by_key.get(joined.lower(), []))
            return []
        candidates = self._by_name.get(lowered, [])
        if from_page and "/" in from_page.rel:
            folder = from_page.rel.rsplit("/", 1)[0].lower()
            same = [item for item in candidates if item.rel.lower().startswith(folder + "/")]
            if same:
                return same + [item for item in candidates if item not in same]
        return list(candidates)

    def _index_files(self) -> None:
        """Every file under the root, whatever its extension."""
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.root).as_posix()
            if rel.split("/", 1)[0].startswith("."):
                continue  # .obsidian / .git / .trash are not vault content
            low = rel.lower()
            self._file_keys.add(low)
            name = low.rsplit("/", 1)[-1]
            if name.endswith(".md"):
                self._file_keys.add(low[:-3])
                name = name[:-3]
            self._file_names.setdefault(name, []).append(rel)

    def exists(self, target: str, from_page: Page | None = None) -> bool:
        """Does anything in the vault answer this link?

        `resolve` answers "which page", and an excluded page is not one of them,
        so a link to `模板/x` looked broken although the page is right there. A
        link is not dead because its target is excluded, and `[[x.base]]` is a
        link to a real file: existence is a question about the vault, not about
        the set of pages this run checks.
        """
        if self.resolve(target, from_page):
            return True
        raw = target.strip().strip("/").replace("\\", "/")
        if not raw:
            return False
        low = raw.lower()
        keys = [low, low[:-3]] if low.endswith(".md") else [low]
        folder = from_page.rel.rsplit("/", 1)[0].lower() if from_page and "/" in from_page.rel else ""
        for key in keys:
            if key in self._file_keys or (folder and f"{folder}/{key}" in self._file_keys):
                return True
            if key.rsplit("/", 1)[-1] in self._file_names:
                return True
        return False
    def outbound(self) -> dict[str, set[str]]:
        """page rel -> rels it links to (existing pages only, no self links)."""
        graph: dict[str, set[str]] = {page.rel: set() for page in self.pages}
        for page in self.pages:
            for link in page.links:
                for target in self.resolve(link.target, page):
                    if target.rel != page.rel:
                        graph[page.rel].add(target.rel)
        return graph


def _body_first_line(text: str, raw_frontmatter: str) -> int:
    """Absolute line number of the first body line."""
    if not raw_frontmatter:
        return 1
    return raw_frontmatter.count("\n") + 3


def parse_frontmatter(raw: str) -> dict[str, Any]:
    """Parse the flat frontmatter a lint config cares about.

    Values are strings, or lists of strings for `key:` followed by `- item`
    lines. Nested mappings are kept as their raw joined text: checks only look
    at top-level fields, and guessing deeper structure would be worse than
    handing the raw text back.
    """
    out: dict[str, Any] = {}
    lines = raw.replace("\r\n", "\n").split("\n") if raw else []
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _FIELD_RE.match(line)
        if not match:
            continue
        key = match.group(1).strip()
        value = _clean_scalar(match.group(2))
        collected: list[str] = []
        nested: list[str] = []
        while index < len(lines) and (lines[index].strip() == "" or lines[index][:1] in (" ", "\t")):
            item = _ITEM_RE.match(lines[index])
            if item:
                collected.append(_clean_scalar(item.group(1)))
            elif lines[index].strip():
                nested.append(lines[index].strip())
            index += 1
        if collected:
            out[key] = collected
        elif nested:
            out[key] = " ".join(nested)
        else:
            out[key] = value
    return out


def _clean_scalar(raw: str) -> str:
    value = raw.strip()
    if not value:
        return ""
    if value[0] in "'\"" and value[-1:] == value[0] and len(value) >= 2:
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        return value[1:-1]
    return value


def _scan_links(page: Page) -> Iterator[Link]:
    """Every wikilink in the body, skipping fenced blocks and inline code."""
    in_fence = False
    for number, text in page.body_numbered():
        if _FENCE_RE.match(text):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        scanned = _INLINE_CODE_RE.sub("", text)
        for match in _WIKILINK_RE.finditer(scanned):
            inner = match.group(1)
            target, _, rest = inner.partition("|")
            target = target.strip()
            anchor: str | None = None
            kind: str | None = None
            if "#" in target:
                target, _, anchor = target.partition("#")
                anchor = anchor.strip()
                kind = "block" if anchor.startswith("^") else "heading"
            yield Link(
                raw=match.group(0),
                target=target.strip(),
                anchor=anchor or None,
                anchor_kind=kind,
                line=number,
            )


def _scan_headings(page: Page) -> Iterator[Heading]:
    """ATX headings with the absolute line range of each section."""
    in_fence = False
    found: list[tuple[int, str, int]] = []
    for number, text in page.body_numbered():
        if _FENCE_RE.match(text):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(text)
        if match:
            found.append((len(match.group(1)), match.group(2).strip(), number))
    for index, (level, text, number) in enumerate(found):
        end = len(page.body_lines) + page.body_first_line - 1
        for next_level, _, next_number in found[index + 1:]:
            if next_level <= level:
                end = next_number - 1
                break
        yield Heading(level=level, text=text, line=number, end_line=end)


def is_callout_header(text: str) -> bool:
    """True for `> [!quote]` style callout headers (not a fact line)."""
    return bool(_CALLOUT_RE.match(text))