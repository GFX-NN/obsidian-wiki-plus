"""The version a user sees comes from the install, and the release tag agrees with it.

Two defects from the 2026-11-30 install test are pinned here:

* `obsidian-wiki --version` printed ``0.0.0+dev`` on a git install, because
  ``__init__`` asked importlib.metadata for the ``obsidian-wiki`` distribution
  while this fork ships as ``obsidian-wiki-plus``.
* A wheel built from GFX-NN/obsidian-wiki-plus guessed its version from commit
  distance, because that repo carries no tags for hatch-vcs to read; the version
  now lives in ``obsidian_wiki/_version.py`` and is checked against the newest
  tag, so a release still cannot drift from its version string.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

import obsidian_wiki
from obsidian_wiki import _version as version_file

ROOT = Path(__file__).resolve().parents[1]


def test_installed_version_asks_for_the_plus_distribution(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake(name: str) -> str:
        seen.append(name)
        if name == "obsidian-wiki-plus":
            return "2026.11.9"
        raise obsidian_wiki.PackageNotFoundError(name)

    monkeypatch.setattr(obsidian_wiki, "version", fake)

    assert obsidian_wiki._installed_version() == "2026.11.9"
    assert seen[0] == "obsidian-wiki-plus"  # the name the wheel is actually built under


def test_installed_version_still_accepts_the_upstream_name(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(name: str) -> str:
        if name == "obsidian-wiki":
            return "2026.11.3"
        raise obsidian_wiki.PackageNotFoundError(name)

    monkeypatch.setattr(obsidian_wiki, "version", fake)

    assert obsidian_wiki._installed_version() == "2026.11.3"


def test_source_tree_reports_the_release_not_a_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(name: str) -> str:
        raise obsidian_wiki.PackageNotFoundError(name)

    monkeypatch.setattr(obsidian_wiki, "version", fake)

    assert obsidian_wiki._installed_version() == version_file.__version__
    assert obsidian_wiki._installed_version() != "0.0.0+dev"


def test_pyproject_takes_the_version_from_that_file() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert 'path = "obsidian_wiki/_version.py"' in text
    assert 'path = "obsidian_wiki/_version.py"' in text
    # hatch-vcs cannot read a tagless origin, which is what produced 0.1.dev449+…
    assert 'requires = ["hatchling"]' in text
    assert 'source = "vcs"' not in text


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="needs a git checkout")
def test_version_file_matches_the_newest_tag() -> None:
    tag = subprocess.run(
        ["git", "describe", "--tags", "--abbrev=0"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    assert version_file.__version__ == tag.lstrip("vV")


def test_cli_version_never_prints_the_placeholder(capsys: pytest.CaptureFixture[str]) -> None:
    from obsidian_wiki.cli import main

    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    out = capsys.readouterr().out
    assert f"obsidian-wiki {obsidian_wiki.__version__}" in out
    assert "0.0.0+dev" not in out
