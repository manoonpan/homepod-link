import sys
import uuid

import pytest

from homepod_link import autostart

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows registry only")


@pytest.fixture
def value_name():
    """A throwaway Run-key value, so the real setting is never touched."""
    name = f"HomePodLinkTest-{uuid.uuid4().hex}"
    yield name
    autostart.set_enabled(False, name=name)


def test_enable_then_disable(value_name):
    assert not autostart.is_enabled(value_name)

    autostart.set_enabled(True, name=value_name, command='"C:\\fake\\pythonw.exe" -m homepod_link.tray')
    assert autostart.is_enabled(value_name)

    autostart.set_enabled(False, name=value_name)
    assert not autostart.is_enabled(value_name)


def test_disable_when_not_enabled_is_harmless(value_name):
    autostart.set_enabled(False, name=value_name)

    assert not autostart.is_enabled(value_name)


@pytest.fixture
def missing_run_key(monkeypatch):
    """Point the module at a Run key that does not exist yet, like a brand-new Windows profile."""
    import winreg

    subkey = rf"Software\HomePodLinkTest-{uuid.uuid4().hex}\Run"
    monkeypatch.setattr(autostart, "RUN_KEY", subkey)
    yield subkey
    for path in (subkey, subkey.rsplit("\\", 1)[0]):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            pass


def test_works_on_a_fresh_profile_without_a_run_key(missing_run_key):
    autostart.set_enabled(False)  # nothing to turn off, must not raise
    assert not autostart.is_enabled()

    autostart.set_enabled(True, command='"C:\\fake\\HomePodLink.exe"')  # creates the key
    assert autostart.is_enabled()

    autostart.set_enabled(False)
    assert not autostart.is_enabled()


def test_launch_command_runs_the_tray_module_without_a_console():
    command = autostart.launch_command()

    assert command.endswith(" -m homepod_link.tray")
    assert command.startswith('"') and "python" in command.lower()


def test_launch_command_in_installed_build_runs_the_exe_itself(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Apps\HomePod Link\HomePodLink.exe")

    assert autostart.launch_command() == r'"C:\Apps\HomePod Link\HomePodLink.exe"'
