"""Tell the user when this fork has a newer release.

The notice used to ask PyPI for upstream's ``obsidian-wiki`` and then say
``pipx upgrade obsidian-wiki`` — which swaps the plus build for the original
package. This fork is installed from git, so the upgrade it can honour is a
reinstall from GitHub: the check reads the newest release tag of
GFX-NN/obsidian-wiki-plus, and a dev build (one with no release behind it) gets
no notice at all, because there is nothing to compare it against.

Checks at most once a day and caches the answer next to the global config. Every
failure is silent: no network, a slow GitHub or an unreadable cache only mean no
notice, never a broken command. Set ``OBSIDIAN_WIKI_NO_UPDATE_CHECK=1`` to
switch the check off; CI runs skip it too.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

RELEASES_URL = "https://api.github.com/repos/GFX-NN/obsidian-wiki-plus/releases/latest"
CHECK_INTERVAL = 24 * 60 * 60
TIMEOUT = 2.0
UPGRADE_HINT = (
    'pip install -U "git+https://github.com/GFX-NN/obsidian-wiki-plus.git"'
    '  (or: uv pip install -U "git+https://github.com/GFX-NN/obsidian-wiki-plus.git")'
)


def _key(version: str) -> tuple:
    """Order release versions; a dev/pre build sorts below its release.

    ``2026.11.4.dev4+gabc`` -> ((2026, 11, 4), 0), ``2026.11.4`` -> ((2026, 11, 4), 1).
    """
    m = re.match(r"(\d+(?:\.\d+)*)(.*)", version.strip())
    if not m:
        return ((), 0)
    release = tuple(int(p) for p in m.group(1).split("."))
    return (release, 0 if m.group(2).lstrip(".+") else 1)


def is_newer(latest: str, current: str) -> bool:
    return bool(latest) and _key(latest) > _key(current)


def is_dev_build(current: str) -> bool:
    """True for a build the repo cannot have released.

    ``0.0.0+dev`` (no metadata at all) and ``0.1.dev449+g63750db`` (a git build
    made before any tag existed) both land here: comparing them against a
    CalVer release would report an upgrade on every run, forever.
    """
    return bool(re.search(r"^0\.0\.0|\.dev", current or ""))


def _fetch_latest() -> str:
    """The newest release tag, or ``""`` when the repo has no release yet."""
    req = urllib.request.Request(
        RELEASES_URL,
        headers={"User-Agent": "obsidian-wiki-plus-update-check", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            tag = str(json.load(resp).get("tag_name", ""))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:  # no releases published: nothing to announce
            return ""
        raise
    return tag[1:] if tag[:1] in ("v", "V") else tag


def latest_version(cache_file: Path, now: float | None = None) -> str:
    """The newest release version, from a cache younger than a day or a fresh fetch."""
    now = time.time() if now is None else now
    cached: dict = {}
    try:
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if "checked_at" in cached and now - float(cached["checked_at"]) < CHECK_INTERVAL:
        return str(cached.get("latest", ""))
    try:
        latest = _fetch_latest()
    except Exception:
        latest = str(cached.get("latest", ""))
    # Record the attempt even when it failed, so an offline machine pays the
    # timeout once a day rather than on every command.
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"checked_at": now, "latest": latest}), encoding="utf-8")
    except OSError:
        pass
    return latest


def notice(current: str, cache_file: Path) -> str:
    """One line to print when an upgrade exists, else ``""``."""
    if os.environ.get("OBSIDIAN_WIKI_NO_UPDATE_CHECK", "").strip() not in ("", "0", "false") or os.environ.get("CI"):
        return ""
    if is_dev_build(current):
        return ""
    latest = latest_version(cache_file)
    if not is_newer(latest, current):
        return ""
    return f"⬆️  obsidian-wiki-plus {latest} is available (you have {current}). Upgrade: {UPGRADE_HINT}"
