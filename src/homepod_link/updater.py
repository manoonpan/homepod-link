"""Check GitHub Releases for newer versions and download the Windows installer."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from typing import Any

GITHUB_REPO = "manoonpan/homepod-link"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    tag: str
    release_url: str
    installer_url: str | None = None
    installer_name: str | None = None


def parse_version(text: str) -> tuple[int, ...]:
    """Extract numeric version tuple from strings like 'v0.2.0' or '0.10.1'."""
    cleaned = text.strip().lstrip("vV")
    parts = re.findall(r"\d+", cleaned)
    return tuple(int(p) for p in parts) if parts else (0,)


def is_newer(latest: str, current: str) -> bool:
    """True when ``latest`` represents a strictly newer version than ``current``."""
    a, b = parse_version(latest), parse_version(current)
    width = max(len(a), len(b))
    a += (0,) * (width - len(a))
    b += (0,) * (width - len(b))
    return a > b


def parse_release(payload: dict[str, Any], current_version: str) -> UpdateInfo | None:
    """Parse a GitHub /releases/latest JSON dict; return UpdateInfo if newer."""
    if not isinstance(payload, dict):
        return None
    if payload.get("draft") or payload.get("prerelease"):
        return None
    tag = str(payload.get("tag_name") or "").strip()
    if not tag or not is_newer(tag, current_version):
        return None

    release_url = str(payload.get("html_url") or RELEASES_PAGE_URL)
    installer_url: str | None = None
    installer_name: str | None = None
    assets = payload.get("assets") or []
    if isinstance(assets, list):
        # Prefer HomePodLink-Setup-*.exe, fallback to any .exe asset.
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name") or "")
            dl = str(asset.get("browser_download_url") or "")
            if name.lower().endswith(".exe") and dl:
                if "setup" in name.lower():
                    installer_url, installer_name = dl, name
                    break
                if installer_url is None:
                    installer_url, installer_name = dl, name

    return UpdateInfo(
        version=tag.lstrip("vV"),
        tag=tag,
        release_url=release_url,
        installer_url=installer_url,
        installer_name=installer_name,
    )


def check_for_update(
    current_version: str,
    url: str = LATEST_RELEASE_URL,
    timeout: float = 5.0,
) -> UpdateInfo | None:
    """Query GitHub Releases API and return UpdateInfo if a newer version exists."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"homepod-link/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise
    return parse_release(data, current_version)


def download_installer(
    info: UpdateInfo,
    dest_dir: Path | None = None,
    timeout: float = 60.0,
) -> Path:
    """Download the setup.exe asset to a temporary directory and return its path."""
    if not info.installer_url:
        raise ValueError("release has no installer asset")
    folder = Path(dest_dir) if dest_dir is not None else Path(tempfile.gettempdir()) / "homepod-link-update"
    folder.mkdir(parents=True, exist_ok=True)
    filename = info.installer_name or f"HomePodLink-Setup-{info.version}.exe"
    target = folder / filename
    part = folder / f"{filename}.part"

    req = urllib.request.Request(
        info.installer_url,
        headers={"User-Agent": f"homepod-link/{info.version}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp, part.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
    part.replace(target)
    return target


def launch_installer(installer_path: Path) -> None:
    """Start the downloaded Windows installer detached from this process."""
    subprocess.Popen([str(installer_path)], close_fds=True)
