"""Start the tray app when the user signs in to Windows (per-user Run key)."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "HomePodLink"


def launch_command() -> str:
    """Command that starts the tray app without a console window."""
    if getattr(sys, "frozen", False):  # installed build: the exe is the tray app
        return f'"{sys.executable}"'
    python = Path(sys.executable)
    windowless = python.with_name("pythonw.exe")
    return f'"{windowless if windowless.exists() else python}" -m homepod_link.tray'


def is_enabled(name: str = VALUE_NAME) -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, name)
        return True
    except FileNotFoundError:
        return False


def set_enabled(enabled: bool, name: str = VALUE_NAME, command: str | None = None) -> None:
    import winreg

    if not enabled:
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
        except FileNotFoundError:
            return  # no Run key at all (fresh profile): nothing to turn off
        with key:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
        return

    # CreateKeyEx opens the key, or creates it on a fresh Windows profile that has none yet.
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command or launch_command())
