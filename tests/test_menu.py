from conftest import make_speaker
from homepod_link.controller import CONNECTING, RECONNECTING, STREAMING, State
from homepod_link.menu import SEPARATOR, build_menu, status_text
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1")
KITCHEN = make_speaker(name="Kitchen", identifier="K1")


def find(items, label_start):
    return next(item for item in items if item.label.startswith(label_start))


def test_status_text_follows_the_phase():
    assert status_text(State()) == "ยังไม่ได้เชื่อมต่อ"
    assert status_text(State(scanning=True)) == "กำลังค้นหา HomePod..."
    assert "Living Room" in status_text(State(phase=CONNECTING, active_name="Living Room"))
    assert status_text(State(phase=STREAMING, active_name="Living Room")) == "กำลังส่งเสียงไปที่ Living Room"
    assert "ใหม่" in status_text(State(phase=RECONNECTING, active_name="Living Room"))


def test_first_line_is_the_status_and_is_not_clickable():
    items = build_menu(State(), Settings(), autostart=False)

    assert items[0].label == "ยังไม่ได้เชื่อมต่อ" and not items[0].enabled and items[0].action is None
    assert items[1] is SEPARATOR
    assert items[-1].action == ("quit",)


def test_speakers_are_listed_with_the_active_one_checked():
    state = State(speakers=(KITCHEN, LIVING), phase=STREAMING, active_id="L1", active_name="Living Room")

    items = build_menu(state, Settings(), autostart=False)

    assert find(items, "Living Room").checked is True
    assert find(items, "Living Room").action == ("toggle", "L1")
    assert find(items, "Kitchen").checked is False


def test_no_speakers_shows_a_hint_and_scan_stays_available():
    items = build_menu(State(), Settings(), autostart=False)

    assert not find(items, "ไม่พบ HomePod").enabled
    assert find(items, "ค้นหาอีกครั้ง").action == ("scan",)
    assert not find(build_menu(State(scanning=True), Settings(), False), "ค้นหาอีกครั้ง").enabled


def test_left_click_target_is_the_only_speaker():
    items = build_menu(State(speakers=(LIVING,)), Settings(), autostart=False)

    assert find(items, "Living Room").default


def test_left_click_target_is_the_remembered_speaker_among_several():
    state = State(speakers=(KITCHEN, LIVING))

    remembered = build_menu(state, Settings(speaker_id="K1"), autostart=False)
    unknown = build_menu(state, Settings(), autostart=False)

    assert find(remembered, "Kitchen").default and not find(remembered, "Living Room").default
    assert not any(item.default for item in unknown)


def test_left_click_target_is_the_active_speaker_so_it_disconnects():
    state = State(speakers=(KITCHEN, LIVING), phase=STREAMING, active_id="L1", active_name="Living Room")

    items = build_menu(state, Settings(speaker_id="K1"), autostart=False)

    assert find(items, "Living Room").default and not find(items, "Kitchen").default


def test_volume_menu_is_only_usable_while_streaming_and_marks_the_level():
    idle = find(build_menu(State(speakers=(LIVING,)), Settings(), False), "ระดับเสียง")
    streaming = find(
        build_menu(State(speakers=(LIVING,), phase=STREAMING, active_id="L1", volume=42), Settings(), False),
        "ระดับเสียง",
    )

    assert not idle.enabled and not any(child.checked for child in idle.children)
    assert streaming.enabled and streaming.label == "ระดับเสียง (42%)"
    assert [child.label for child in streaming.children if child.checked] == ["40%"]
    thirty = find(streaming.children, "30%")
    assert thirty.action == ("volume", 30) and thirty.radio


def test_volume_menu_offers_a_slider_above_the_percent_steps():
    volume = find(build_menu(State(phase=STREAMING, volume=42), Settings(), False), "ระดับเสียง")

    assert volume.children[0].action == ("volume_slider",) and volume.children[0].checked is None
    assert volume.children[1] is SEPARATOR
    assert [child.label for child in volume.children[2:]] == [f"{n}%" for n in range(10, 101, 10)]


def test_options_show_current_values_and_offer_the_opposite():
    options = find(build_menu(State(), Settings(mute_pc=True, auto_connect=False), autostart=True), "ตัวเลือก")
    mute, auto, start = options.children

    assert (mute.checked, mute.action) == (True, ("mute_pc", False))
    assert (auto.checked, auto.action) == (False, ("auto_connect", True))
    assert (start.checked, start.action) == (True, ("autostart", False))
