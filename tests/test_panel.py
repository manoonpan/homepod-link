import threading
import time

import pytest

from conftest import make_speaker
from homepod_link.controller import STREAMING, State
from homepod_link.panel import ControlPanel
from homepod_link.panel_model import build_panel_model
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1", model="HomePodMini")


def wait_for(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def panel():
    pytest.importorskip("tkinter")
    actions = []
    volumes = []
    window = ControlPanel(on_action=actions.append, on_volume=volumes.append, version="0.1.0")
    window.actions = actions
    window.volumes = volumes
    yield window
    window.stop()


def test_panel_shows_toggles_and_hides(panel):
    model = build_panel_model(State(speakers=(LIVING,)), Settings(), autostart=False)

    panel.toggle(model)
    assert wait_for(panel.visible.is_set), "panel did not open"

    panel.toggle(model)
    assert wait_for(lambda: not panel.visible.is_set()), "second toggle should hide panel"


def test_panel_shows_streaming_volume_and_handles_slide_and_mute(panel):
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=60)
    model = build_panel_model(state, Settings(), autostart=True)

    panel.show(model)
    assert wait_for(panel.visible.is_set)
    assert wait_for(lambda: panel.volume == 60)

    panel.simulate_slide(75)
    assert wait_for(lambda: panel.volumes == [75])
    assert panel.volume == 75

    panel.simulate_mute_toggle()
    assert wait_for(lambda: panel.volumes == [75, 0])
    assert panel.volume == 0

    panel.simulate_mute_toggle()
    assert wait_for(lambda: panel.volumes == [75, 0, 75])
    assert panel.volume == 75


def test_panel_switches_between_main_and_settings_views(panel):
    model = build_panel_model(State(speakers=(LIVING,)), Settings(), autostart=False)

    panel.show(model)
    assert wait_for(panel.visible.is_set)
    assert panel.view == "main"
    assert panel.theme == "glass"

    panel.set_view("settings")
    assert wait_for(lambda: panel.view == "settings")

    dark_model = build_panel_model(State(speakers=(LIVING,)), Settings(theme="dark"), autostart=False)
    panel.update(dark_model)
    assert wait_for(lambda: panel.theme == "dark")

    panel.hide()
    assert wait_for(lambda: not panel.visible.is_set())
    assert panel.view == "main"


def test_panel_updates_live_and_stops_thread_cleanly(panel):
    idle = build_panel_model(State(speakers=(LIVING,)), Settings(), autostart=False)
    streaming = build_panel_model(
        State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=45),
        Settings(),
        autostart=False,
    )

    panel.show(idle)
    assert wait_for(panel.visible.is_set)
    assert panel.volume is None

    panel.update(streaming)
    assert wait_for(lambda: panel.volume == 45)

    panel.stop()
    assert not any(thread.name == "control-panel" and thread.is_alive() for thread in threading.enumerate())


def test_panel_stop_from_own_thread_does_not_raise():
    pytest.importorskip("tkinter")
    errors = []
    window = ControlPanel(on_action=lambda _a: None, on_volume=lambda _v: None)
    model = build_panel_model(State(speakers=(LIVING,)), Settings(), autostart=False)
    window.show(model)
    assert wait_for(window.visible.is_set)

    # Calling stop() from the Tk thread itself must not raise RuntimeError("cannot join current thread").
    orig_on_vol = window._on_volume

    def stop_on_slide(_v):
        try:
            window.stop()
        except Exception as exc:
            errors.append(exc)

    window._on_volume = stop_on_slide
    window.simulate_slide(55)
    assert wait_for(
        lambda: not any(thread.name == "control-panel" and thread.is_alive() for thread in threading.enumerate())
    )
    assert errors == []
    window._on_volume = orig_on_vol
