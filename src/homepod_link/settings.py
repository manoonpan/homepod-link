"""Settings the tray app remembers between runs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def app_dir() -> Path:
    """Folder for this app's settings and log.

    Not %APPDATA%: Python from the Microsoft Store silently redirects writes
    there to a private folder, so the files would not be where a user looks.
    """
    return Path.home() / ".homepod-link"


@dataclass
class Settings:
    speaker_id: str | None = None
    speaker_name: str | None = None
    auto_connect: bool = False
    mute_pc: bool = True
    show_all_airplay: bool = False
    latency_mode: str = "standard"
    language: str = "th"
    theme: str = "glass"


def load_settings(path: Path) -> Settings:
    """Read settings; a missing or damaged file gives the defaults."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    defaults = Settings()
    values = {}
    for field in fields(Settings):
        default = getattr(defaults, field.name)
        value = raw.get(field.name, default)
        if isinstance(default, bool):
            expected = bool
        elif isinstance(default, str):
            expected = str
        else:
            expected = (str, type(None))
        values[field.name] = value if isinstance(value, expected) else default
    return Settings(**values)


def save_settings(settings: Settings, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8")
