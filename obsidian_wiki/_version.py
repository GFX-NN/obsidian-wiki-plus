"""The one place the version number is written down.

`pyproject.toml` reads it (`[tool.hatch.version] path`), so a wheel built from a
git checkout carries it, and `__init__.py` falls back to it, so running from the
source tree reports the release instead of `0.0.0+dev`.

Bumping a release = bump this line plus the tag; `tests/test_version.py` holds
the two together.
"""

__version__ = "2026.11.9"
