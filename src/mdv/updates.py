"""Tell people about new releases, and install one when asked.

Showing a document never waits for the network: it reads what an earlier background check found.
"""

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from mdv import __version__
from mdv.safety import clean

_REPOSITORY = "https://github.com/j-raghavan/mdv"
_LATEST_RELEASE = "https://api.github.com/repos/j-raghavan/mdv/releases/latest"
_SECONDS_BETWEEN_CHECKS = 24 * 60 * 60
_TIMEOUT = 10
# The version comes from the network, and ends up in a command and on the screen. Accept nothing but numbers.
_VERSION = re.compile(r"v?(\d{1,6}\.\d{1,6}\.\d{1,6})", re.ASCII)
# What can go wrong between asking GitHub and having a version. ValueError includes an answer that makes no sense.
_FETCH_ERRORS = (OSError, ValueError, RecursionError, http.client.HTTPException)


def notice() -> str | None:
    """Return a line about a newer release, if the last check found one."""
    if _is_off():
        return None
    try:
        latest = _version(_cache().read_text())
    except (OSError, ValueError):
        return None
    if not _is_newer(latest):
        return None
    return f"mdv {latest} is available, and you have {__version__}. To install it, run: mdv --update"


def check_in_background() -> None:
    """Look for a new release without making anyone wait, at most once a day."""
    if _is_off():
        return
    try:
        cache = _cache()
        if cache.exists() and abs(time.time() - cache.stat().st_mtime) < _SECONDS_BETWEEN_CHECKS:
            return
        # Claim today's check first. Offline, or with a cache that cannot be written, it would otherwise run every time.
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.touch()
        subprocess.Popen(
            # -I, or Python would run a file called mdv that happens to be in the current folder.
            [sys.executable, "-I", "-m", "mdv.updates"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        pass  # reading a document matters more than knowing about a release


def update() -> int:
    """Install the latest release and return the exit code."""
    try:
        latest = _fetch_latest()
    except _FETCH_ERRORS as error:
        return _fail(f"cannot find the latest release: {error}")
    if not _is_newer(latest):
        print(f"mdv {__version__} is up to date.")
        return 0
    source = f"git+{_REPOSITORY}@v{latest}"
    uv = shutil.which("uv")
    if not uv or not Path(sys.prefix, "uv-receipt.toml").exists():
        return _fail(
            f"{latest} is available, but uv did not install this copy. Update it the way you installed it, from {source}"
        )
    print(f"Updating mdv from {__version__} to {latest}.", flush=True)
    return subprocess.run([uv, "tool", "install", "--force", source]).returncode


def save_latest() -> None:
    """Remember the latest release for the next run. This is what the background process does."""
    try:
        _cache().write_text(_fetch_latest())
    except _FETCH_ERRORS:
        pass  # offline, or nothing released yet: try again tomorrow


def _is_off() -> bool:
    return bool(os.environ.get("MDV_NO_UPDATE_CHECK"))


def _cache() -> Path:
    folder = Path(os.environ.get("XDG_CACHE_HOME", ""))
    if not folder.is_absolute():  # the XDG specification says to ignore those
        try:
            folder = Path.home() / ".cache"
        except RuntimeError as error:  # a user without a home, as in some containers
            raise OSError(*error.args) from error
    return folder / "mdv" / "latest-version"


def _fetch_latest() -> str:
    request = urllib.request.Request(_LATEST_RELEASE, headers={"User-Agent": "mdv"})
    with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
        release = json.loads(response.read(1_000_000))
    return _version(release["tag_name"] if isinstance(release, dict) and "tag_name" in release else "")


def _version(text: str) -> str:
    match = _VERSION.fullmatch(str(text).strip())
    if not match:
        raise ValueError("the answer does not contain a version")
    return match[1]


def _is_newer(version: str) -> bool:
    return _order(version) > _order(__version__)


def _order(version: str) -> tuple[list[int], bool]:
    """A key to compare versions by. A pre-release, such as 1.2.0rc1, comes before 1.2.0."""
    numbers = re.match(r"[\d.]*\d", version)
    return [int(number) for number in numbers[0].split(".")] if numbers else [], bool(_VERSION.fullmatch(version))


def _fail(message: str) -> int:
    print(f"mdv: {clean(message)}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    save_latest()
