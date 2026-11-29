"""obsidian-wiki: a markdown vault your agents can use as memory.

Three faces onto the same vault:

* the agent skills under ``skills/`` (the original product, bundled as data)
* the ``obsidian-wiki`` CLI — see ``cli.py``
* :class:`~obsidian_wiki.client.Memory`, for using a vault from Python::

      from obsidian_wiki import Memory

      memory = Memory("~/brain", user_id="alice")
      memory.remember("stack", "Python, FastAPI", confidence=0.9)
      memory.add("Postgres was chosen over MySQL for partial indexes.")
      memory.search("database choice")
      memory.recap()
"""

from importlib.metadata import PackageNotFoundError, version


def _installed_version() -> str:
    """The version of the install this module belongs to.

    The fork ships as ``obsidian-wiki-plus``; a checkout installed under
    upstream's name is still this code. Asking importlib.metadata only for
    ``obsidian-wiki`` is what made every git install report ``0.0.0+dev``.
    """
    for name in ("obsidian-wiki-plus", "obsidian-wiki"):
        try:
            return version(name)
        except PackageNotFoundError:
            continue
    from obsidian_wiki._version import __version__ as source_version

    return source_version


__version__ = _installed_version()

def __getattr__(name: str):
    # Imported lazily so `obsidian_wiki.__version__` stays cheap and the CLI
    # does not pay for the client on every invocation.
    if name in ("Memory", "MemoryError_", "resolve_vault"):
        from obsidian_wiki import client

        return getattr(client, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["__version__", "Memory", "MemoryError_", "resolve_vault"]
