"""E29 support: are the cited URLs still alive? Off unless `--check-urls`.

Network access is the one thing `lint-plus` does not do by default — a lint run
that hangs on a slow host is worse than one that ignores the internet. When it
is turned on: use `lychee` if it is on PATH (https://github.com/lycheeverse/lychee,
Apache-2.0), else fall back to one HEAD/GET per URL through the standard library.

Only a real answer counts. A connection error, a timeout or a DNS failure is
`None` (unknown), not "dead": this machine being offline must never be reported
as the source's problem.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

_USER_AGENT = "obsidian-wiki-plus/1.0 (+https://github.com/Ar9av/obsidian-wiki)"


def lychee_path() -> str | None:
    """`lychee` on PATH, or None."""
    return shutil.which("lychee")


def probe(url: str, timeout: int = 5) -> bool | None:
    """True = reachable, False = the server said the page is gone, None = unknown."""
    for method in ("HEAD", "GET"):
        request = urllib.request.Request(url, method=method, headers={"User-Agent": _USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return 200 <= int(response.status) < 400
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in (403, 405, 501):
                continue  # some hosts only answer GET
            return int(exc.code) < 400
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            if method == "GET":
                return None
            continue
    return None


def check_many(urls: list[str], timeout: int = 5) -> dict[str, bool | None]:
    """Probe each URL once; `lychee` first when installed."""
    unique = list(dict.fromkeys(urls))
    result = _run_lychee(unique, timeout)
    if result is not None:
        return result
    return {url: probe(url, timeout) for url in unique}


def _run_lychee(urls: list[str], timeout: int) -> dict[str, bool | None] | None:
    """`{url: status}` from lychee's JSON output, or None to use the fallback."""
    binary = lychee_path()
    if not binary or not urls:
        return None
    with tempfile.TemporaryDirectory(prefix="owp-lychee-") as folder:
        listing = Path(folder) / "urls.txt"
        listing.write_text("\n".join(urls), encoding="utf-8")
        try:
            completed = subprocess.run(
                [binary, "--no-progress", "--format", "json", "--timeout", str(max(1, timeout)), str(listing)],
                capture_output=True,
                text=True,
                timeout=max(30, timeout * len(urls)),
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
    try:
        payload = json.loads(completed.stdout or "[]")
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict):
        payload = payload.get("fail_map") or payload.get("responses") or []
    if not isinstance(payload, list):
        return None
    out: dict[str, bool | None] = {url: True for url in urls}
    for item in payload:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or item.get("uri") or "")
        if not url:
            continue
        status = item.get("status")
        if isinstance(status, dict):
            status = status.get("text") or status.get("code")
        ok = item.get("success")
        if ok is None:
            ok = str(status).lower() in ("ok", "200")
        out[url] = bool(ok)
    return out