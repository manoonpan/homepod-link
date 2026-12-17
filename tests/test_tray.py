import pytest

pytest.importorskip("pystray")

from conftest import make_speaker
from homepod_link.controller import CONNECTING, STREAMING, State
from homepod_link.menu import build_menu
from homepod_link.settings import Settings
from homepod_link.tray import make_icon, to_pystray_menu, with_panel_default

LIVING = make_speaker(name="Living Room", identifier="L1")


def make_menu(state, chosen):
    return to_pystray_menu(build_menu(state, Settings(), autostart=False), chosen.append)


def by_text(menu, start):
    return next(item for item in menu.items if str(item.text).startswith(start))


def test_model_becomes_a_real_menu_with_the_same_rows():
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=40)
    model = build_menu(state, Settings(), autostart=False)

    menu = make_menu(state, [])

    assert len(menu.items) == len(model)
    speaker = by_text(menu, "Living Room")
    assert speaker.checked is True and speaker.default and speaker.enabled
    assert not menu.items[0].enabled
    volume = by_text(menu, "ระดับเสียง")
    assert [item.text for item in volume.submenu.items if item.checked] == ["40%"]
    assert str(volume.submenu.items[0].text).startswith("แถบเลื่อน")
    assert all(item.radio for item in volume.submenu.items[2:])


def test_clicking_rows_reports_their_actions():
    chosen = []
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", volume=40)
    menu = make_menu(state, chosen)

    by_text(menu, "Living Room")(None)
    by_text(by_text(menu, "ระดับเสียง").submenu, "แถบเลื่อน")(None)
    by_text(by_text(menu, "ระดับเสียง").submenu, "70%")(None)
    by_text(menu, "ตัวเลือก").submenu.items[0](None)
    by_text(menu, "ออก")(None)

    assert chosen == [("toggle", "L1"), ("volume_slider",), ("volume", 70), ("mute_pc", False), ("quit",)]


def test_icon_colour_changes_with_the_phase():
    def colour(phase):
        # Status badge sits at bottom-right (200, 200) on 256 -> (50, 50) on 64.
        return make_icon(phase, light_taskbar=False).getpixel((50, 50))

    assert make_icon(STREAMING).size == (64, 64)
    assert len({colour("disconnected"), colour(CONNECTING), colour(STREAMING)}) == 3
    # Dark vs light taskbar flips the AirPlay glyph colour.
    dark_px = make_icon(STREAMING, light_taskbar=False).getpixel((32, 46))
    light_px = make_icon(STREAMING, light_taskbar=True).getpixel((32, 46))
    assert dark_px != light_px


def test_panel_default_becomes_the_only_left_click_target():
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=40)
    chosen = []
    menu = to_pystray_menu(with_panel_default(build_menu(state, Settings(), autostart=False)), chosen.append)

    defaults = [item for item in menu.items if item.default]
    assert len(defaults) == 1
    assert str(defaults[0].text).startswith("เปิดแผงควบคุม")

    defaults[0](None)
    by_text(menu, "Living Room")(None)
    assert chosen == [("open_panel",), ("toggle", "L1")]
